"""The same results for people, for coding agents, for programs and for pull requests."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from textwrap import dedent

from testbite.engine import Report
from testbite.model import OPERATORS, Mutant, Result, Status, Teeth, Witness

_LONGEST_DIFF = 4


@dataclass(frozen=True)
class Diff:
    removed: tuple[str, ...]
    added: tuple[str, ...]


def diff_of(mutant: Mutant, source: bytes) -> Diff:
    """The lines that a mutant changes, before and after, without their common indentation."""
    start = source.rfind(b"\n", 0, mutant.start) + 1
    end = source.find(b"\n", max(mutant.start, mutant.end - 1))
    end = len(source) if end < 0 else end
    shown = mutant.replacement if mutant.shown is None else mutant.shown
    before = source[start:end].decode("utf-8", "replace").replace("\r", "")
    after = (
        source[start : mutant.start].decode("utf-8", "replace")
        + shown
        + source[mutant.end : end].decode("utf-8", "replace").replace("\r", "")
    )
    lines = dedent(f"{before}\n{after}".expandtabs(4)).split("\n")
    split = before.count("\n") + 1
    return Diff(tuple(_shortened(lines[:split])), tuple(_shortened(lines[split:])))


def _shortened(lines: list[str]) -> list[str]:
    lines = [line.rstrip() for line in lines if line.strip()]
    if len(lines) <= _LONGEST_DIFF:
        return lines
    return [*lines[: _LONGEST_DIFF - 1], f"... {len(lines) - _LONGEST_DIFF + 1} more lines"]


def place(mutant: Mutant) -> str:
    return f"{mutant.path}:{mutant.line}"


def owner(mutant: Mutant) -> str:
    return f"{mutant.function}()" if mutant.function else "module level"


def gap(mutant: Mutant) -> str:
    return OPERATORS[mutant.operator].gap


def importance(result: Result) -> tuple:
    """Sort key: coarse changes first, and last what may be no change at all."""
    mutant = result.mutant
    return result.swallowed > 0, mutant.rank, mutant.path, mutant.start


def advice(result: Result) -> str:
    """What would catch this mutant: a call that was tried on both versions, or the rule for it."""
    if result.witness is not None:
        return explain(result.witness)
    if result.swallowed:
        return (
            f"For {result.swallowed} inputs this part came out differently and the result was "
            f"still the same, so the change may be equivalent. If it is not: {result.mutant.catch}"
        )
    return result.mutant.catch


def explain(witness: Witness) -> str:
    seen = f"{witness.call} {witness.original}, with the change it {witness.changed}."
    if witness.from_tests:
        who = test_names([witness.test]) + " already runs" if witness.test else "The tests run"
        return f"{who} this call, but nothing asserts the outcome: {seen}"
    return seen


def witnesses(result: Result) -> str:
    """The tests that had the chance to notice, in one sentence."""
    direct = len(result.reaching)
    if direct == 1:
        return f"1 test runs this and passes: {test_names(result.reaching)}"
    if direct:
        return f"{direct} tests run this and pass: {test_names(result.reaching)}"
    if result.ran:
        return f"{count(len(result.ran), 'test')} that load this file pass"
    return "The tests pass."


def test_names(tests: Iterable[str], limit: int = 3) -> str:
    """Short names of a few tests: `test_a, test_b and 4 more`."""
    names = [name.rpartition("::")[2] or name for name in tests]
    if len(names) <= limit:
        return ", ".join(names)
    return f"{', '.join(names[:limit])} and {len(names) - limit} more"


@dataclass(frozen=True)
class Unrun:
    """Neighbouring mutants of one function on lines that no test executes."""

    path: str
    function: str
    lines: tuple[int, ...]
    mutants: tuple[Mutant, ...]

    @property
    def place(self) -> str:
        first, last = self.lines[0], self.lines[-1]
        return f"{self.path}:{first}" + (f"-{last}" if last > first else "")


def unrun(report: Report) -> list[Unrun]:
    groups: dict[tuple[str, str], list[Mutant]] = {}
    for result in report.having(Status.UNREACHED):
        groups.setdefault((result.mutant.path, result.mutant.function), []).append(result.mutant)
    return [
        Unrun(path, function, tuple(sorted({m.line for m in mutants})), tuple(mutants))
        for (path, function), mutants in groups.items()
    ]


def passed_for(teeth: Teeth) -> str:
    """What is wrong with a test that never failed."""
    text = f"passed for all {teeth.reached} mutants it ran"
    return text if teeth.asserts else f"{text}, and has no assertion of its own"


def percent(share: float) -> str:
    """Rounded, but never up to 100% or down to 0% while something is missing."""
    if 0 < share < 1:
        return f"{min(99, max(1, round(share * 100)))}%"
    return f"{share:.0%}"


def count(number: int, noun: str) -> str:
    return f"{number} {noun}" + ("" if number == 1 else "s")
