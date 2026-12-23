"""What the engine needs from a test runner, whatever the language."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from testbite.model import Mutant, Result, Status, TestInfo
from testbite.workspace import Box


def never() -> bool:
    return False


@dataclass
class Baseline:
    """One run of the whole suite on the unchanged code."""

    tests: dict[str, TestInfo] = field(default_factory=dict)
    """Tests that passed, in the order in which they ran."""
    failures: dict[str, str] = field(default_factory=dict)
    """Tests or files that failed, with the end of the message."""
    neutral: int = 0
    """Skipped tests and expected failures: they cannot judge anything."""
    seconds: float = 0.0
    memory: int = 0
    known: dict[str, set[int]] = field(default_factory=dict)
    """Per file, everything the coverage data can speak about: lines, or spots of another kind."""
    code: dict[str, dict[int, int]] = field(default_factory=dict)
    """Per file, the lines that hold code, each with what the coverage data calls it."""
    imported: dict[str, set[int]] = field(default_factory=dict)
    """Lines that ran while the tests were being loaded, outside of any single test."""
    loaded_by: dict[str, set[str]] = field(default_factory=dict)
    """Per file, the test files that load it. Empty when the runner cannot tell."""
    spots: dict[str, Callable[[Mutant], set[int]]] = field(default_factory=dict)
    """Per file, how to find a mutant in coverage data that does not count in lines."""
    note: str = ""
    """Something the user should know about how the tests were run."""
    problem: str = ""
    """Why there is no usable result at all, in one sentence."""
    output: str = ""


@dataclass(frozen=True)
class Selection:
    """The tests that get to judge one mutant."""

    reaching: tuple[str, ...]
    """Tests that execute the changed line."""
    confirming: tuple[str, ...] = ()
    """Tests that only load the changed file. They run last and only while the mutant survives,
    because a cached value can hide that a test depends on a line it did not execute itself."""
    unproven: frozenset[str] = frozenset()
    """Tests that still have to show that they can fail. They run even after another one has."""

    @property
    def everything(self) -> tuple[str, ...]:
        return self.reaching + self.confirming

    def without(self, tests: tuple[str, ...]) -> Selection:
        """What is left to run after some tests have had their turn."""
        return Selection(
            tuple(name for name in self.reaching if name not in tests),
            tuple(name for name in self.confirming if name not in tests),
            self.unproven.difference(tests),
        )


@dataclass(frozen=True)
class Verdict:
    status: Status
    ran: tuple[str, ...] = ()
    failed: tuple[str, ...] = ()
    detail: str = ""


class Runner(ABC):
    """Runs the tests of one package in one language."""

    languages: tuple[str, ...]
    per_test = True
    """Whether single tests can be told apart, in results and in coverage."""
    single_tests = False
    """Whether tests can be run one by one, rather than as whole files."""
    reorders = False
    """Whether the second baseline run can use the opposite order."""
    max_workers = 8
    only: frozenset[str] = frozenset()
    """When filled, the only test files that get to judge."""
    test_files: frozenset[str] = frozenset()
    """All tests of the project and what supports them, such as conftest.py."""
    probes = False
    """Whether `probe` will be asked, so that the baseline run can prepare for it."""

    def __init__(self, root: Path, workdir: str, extra: Sequence[str] = ()) -> None:
        self.root = root
        """The project. Only ever read."""
        self.workdir = workdir
        """Package directory relative to the root, "." for the root itself."""
        self.extra = list(extra)
        """Arguments that the user wants to pass through to the test runner."""

    @abstractmethod
    def describe(self) -> str:
        """The detected setup, for the first lines of the report."""

    @abstractmethod
    def baseline(
        self,
        box: Box,
        logs: Path,
        traced: Iterable[str],
        *,
        first: Baseline | None = None,
        cancelled: Callable[[], bool] = never,
    ) -> Baseline:
        """Run everything once, recording which test reaches which line of the traced files.

        With `first`, repeat that run the way mutants will be run: with the tests named one by one,
        and in the opposite order where the runner allows it.
        """

    @abstractmethod
    def judge(
        self,
        box: Box,
        logs: Path,
        changed: str,
        selection: Selection,
        cancelled: Callable[[], bool] = never,
    ) -> Verdict:
        """Run the selected tests against the changed file that is already in the box."""

    def probe(
        self,
        box: Box,
        logs: Path,
        result: Result,
        cancelled: Callable[[], bool] = never,
    ) -> Result:
        """Look for an input that shows the difference a surviving mutant makes, if possible."""
        return result

    def directory(self, box: Box) -> Path:
        return box.root / self.workdir

    def owns(self, path: str) -> bool:
        """True for files that belong to this package."""
        return self.workdir == "." or path.startswith(self.workdir + "/")


def last_lines(output: str, count: int = 12) -> str:
    """The end of a log, which is where runners say what went wrong."""
    lines = [line.rstrip() for line in without_colors(output).splitlines() if line.strip()]
    return "\n".join(lines[-count:])


def without_colors(text: str) -> str:
    return re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", text)
