"""The report for coding agents: few tokens, plain text, and the same order on every run."""

from __future__ import annotations

from testbite import report as shared
from testbite.engine import Report
from testbite.install import own_command
from testbite.model import Result, Status
from testbite.report import count, percent


def render(report: Report, *, limit: int = 10) -> str:
    survivors = report.having(Status.SURVIVED)
    groups = shared.unrun(report)
    toothless = [t for t in report.teeth if t.toothless]
    idle = [name for suite in report.suites for name in suite.idle_tests]
    blocks = [_summary(report)]
    # The most telling ones, but listed in source order so that two runs are easy to compare.
    chosen = sorted(survivors, key=shared.importance)[:limit]
    shown = [r for r in survivors if r in chosen]
    blocks += [_survivor(i, result, report) for i, result in enumerate(shown, 1)]
    if len(survivors) > len(shown):
        more = count(len(survivors) - len(shown), "more survivor")
        blocks.append(f"{more}: fix these first.")
    if groups:
        lines = [
            f"N{i} {g.place} in {g.function or 'module level'} ({count(len(g.mutants), 'mutant')})"
            for i, g in enumerate(groups[:limit], 1)
        ]
        if len(groups) > limit:
            lines.append(f"{len(groups) - limit} more")
        blocks.append("\n".join(["NOT RUN: no test executes these lines", *lines]))
    if toothless or idle:
        lines = [
            f"T{i} {t.test} {shared.passed_for(t)}"
            for i, t in enumerate(sorted(toothless, key=lambda t: t.test)[:limit], 1)
        ]
        lines += [f"{name} (runs no project code)" for name in sorted(idle)[:limit]]
        if len(toothless) > limit:
            lines.append(f"{len(toothless) - limit} more")
        blocks.append("\n".join([_NO_TEETH, *lines]))
    blocks.append(_next_step(report, shown, bool(groups or toothless or idle)))
    return "\n\n".join(blocks)


def _summary(report: Report) -> str:
    score = report.score
    if score is None:
        return f"testbite: nothing to break in {report.scope}"
    numbers = ", ".join(f"{len(report.having(status))} {name}" for status, name in _COUNTED)
    title = "repeated mutants" if report.repeats else f"bite score {percent(score)}"
    lines = [f"testbite: {title} ({numbers}) for {report.scope}"]
    if report.stopped:
        lines.append(f"incomplete: {report.stopped}")
    lines += [f"note: {notice}" for notice in report.notices]
    return "\n".join(lines)


_NO_TEETH = (
    "NO TEETH: these tests never failed. Let them check more, or leave them if they guard against "
    "something that none of the mutants does"
)
_COUNTED = (
    (Status.CAUGHT, "caught"),
    (Status.SURVIVED, "survived"),
    (Status.UNREACHED, "not run"),
    (Status.INVALID, "did not compile"),
    (Status.SKIPPED, "not tried"),
)


def _survivor(number: int, result: Result, report: Report) -> str:
    mutant = result.mutant
    diff = shared.diff_of(mutant, report.sources[mutant.path])
    where = f"in {mutant.function}" if mutant.function else "at module level"
    lines = [f"S{number} {shared.place(mutant)} {where}: {shared.gap(mutant)} [{mutant.id}]"]
    lines += [f"- {line}" for line in diff.removed]
    lines += [f"+ {line}" for line in diff.added]
    if result.reaching:
        lines.append(f"passed anyway: {', '.join(result.reaching[:3])}" + _more(result.reaching))
    lines.append(f"catch it: {shared.advice(result)}")
    return "\n".join(lines)


def _more(names: tuple[str, ...]) -> str:
    return f" and {len(names) - 3} more" if len(names) > 3 else ""


def _next_step(report: Report, shown: list[Result], others: bool) -> str:
    if report.score is None:
        return "next: name a file, or compare with an older commit using --base."
    if not shown and not others:
        return "next: nothing to do. Every mutant was caught."
    # Only survivors can be repeated on their own. The rest needs the whole picture.
    only = f"--only {','.join(r.mutant.id for r in shown)}" if not others else ""
    recheck = " ".join(filter(None, (own_command(), "--agent", only, report.arguments)))
    return (
        "next: strengthen the tests so that each item above fails, then check with "
        f"`{recheck}`.\n"
        "Change tests only. Do not edit the source to get rid of a mutant. Assert what the code "
        "should do, not what it happens to do: if the two differ you have found a bug, report it. "
        "If a change cannot affect behaviour, say so and leave it."
    )
