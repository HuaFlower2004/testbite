"""One run from start to finish: scope, baseline, mutants, verdicts."""

from __future__ import annotations

import os
import queue
import shlex
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path

from testbite import noise
from testbite import scope as scopes
from testbite.detect import Detector
from testbite.dialects import dialect_for
from testbite.model import Mutant, Result, Status, Teeth, UserError
from testbite.mutate import mutate
from testbite.process import Cancelled
from testbite.reach import Reach, judge_tests
from testbite.runners.base import Baseline, Runner, Selection, Verdict
from testbite.schedule import Schedule
from testbite.workspace import Box, Workspace

IGNORE_MARK = b"testbite: ignore"


@dataclass(frozen=True)
class Options:
    start: Path
    paths: tuple[str, ...] = ()
    base: str | None = None
    everything: bool = False
    root: str | None = None
    command: str | None = None
    python: str | None = None
    budget: float | None = None
    workers: int | None = None
    only: frozenset[str] = frozenset()
    """Mutant ids to repeat, from an earlier report."""
    every_test: bool = False
    """Run every test against every mutant it reaches, for exact numbers per test."""
    probe: bool = True
    keep: bool = False
    extra: tuple[str, ...] = ()

    @property
    def scope_arguments(self) -> str:
        """The part of the command line that has to be repeated to get the same mutants again."""
        words = [*self.paths, *(["--all"] if self.everything else [])]
        named = {
            "--base": self.base,
            "--root": self.root,
            "--cmd": self.command,
            "--python": self.python,
        }
        for option, value in named.items():
            words += [option, value] if value else []
        return shlex.join([*words, *(["--", *self.extra] if self.extra else [])])


@dataclass
class Suite:
    """What happened to the code of one package, judged by one test runner."""

    runner: str
    workdir: str
    per_test: bool
    tests: int = 0
    seconds: float = 0.0
    """Wall time of one plain run of the tests."""
    covered: int = 0
    statements: int = 0
    """Statements in scope, and how many of them the tests execute."""
    results: list[Result] = field(default_factory=list)
    teeth: list[Teeth] = field(default_factory=list)
    idle_tests: list[str] = field(default_factory=list)
    """Changed or named tests that run none of the code in scope."""


@dataclass
class Report:
    scope: str
    root: Path
    arguments: str = ""
    """What to add to the command to look at the same scope again."""
    suites: list[Suite] = field(default_factory=list)
    sources: dict[str, bytes] = field(default_factory=dict)
    """The code as it was when the run started. The user may go on editing."""
    notices: list[str] = field(default_factory=list)
    seconds: float = 0.0
    stopped: str = ""
    """Why the run ended early: "budget" or "interrupted"."""

    @property
    def results(self) -> list[Result]:
        return [result for suite in self.suites for result in suite.results]

    @property
    def teeth(self) -> list[Teeth]:
        return [teeth for suite in self.suites for teeth in suite.teeth]

    def having(self, status: Status) -> list[Result]:
        """Results with this status, in source order."""
        found = [r for r in self.results if r.status is status]
        return sorted(found, key=lambda r: (r.mutant.path, r.mutant.start, r.mutant.id))

    @property
    def score(self) -> float | None:
        """Share of the mutants that at least one test noticed. None when none was judged."""
        caught = len(self.having(Status.CAUGHT))
        missed = len(self.having(Status.SURVIVED)) + len(self.having(Status.UNREACHED))
        return caught / (caught + missed) if caught + missed else None


class Observer:
    """Hears about everything that is worth showing while a run is in progress."""

    def started(self, report: Report) -> None: ...

    def runner_known(self, runner: Runner) -> None: ...

    def baseline_known(self, suite: Suite) -> None: ...

    def judging(self, mutants: int, workers: int) -> None: ...

    def result(self, result: Result, done: int, total: int, seconds_left: float) -> None: ...

    def notice(self, text: str) -> None: ...


@dataclass
class _Part:
    """The share of the scope that one runner is responsible for."""

    files: dict[str, set[int] | None] = field(default_factory=dict)
    tests: set[str] = field(default_factory=set)

    @property
    def follows_tests(self) -> bool:
        return not self.files


class Engine:
    def __init__(self, options: Options, observer: Observer | None = None) -> None:
        self.options = options
        self.observer = observer or Observer()
        self._stop = threading.Event()
        self._deadline = float("inf")

    def run(self) -> Report:
        started = time.monotonic()
        if self.options.budget is not None:
            self._deadline = started + self.options.budget
        root = scopes.find_root(self.options.start, self.options.root)
        scope = self._scope(root)
        report = Report(scope.title, root, self.options.scope_arguments)
        self.observer.started(report)
        with self._workspace(root) as space:
            for runner, part in self._divide(root, scope, space).items():
                if self._stop.is_set():
                    break
                self.observer.runner_known(runner)
                try:
                    self._run_suite(report, space, runner, part)
                except KeyboardInterrupt:
                    report.stopped = "interrupted"
                except Cancelled:
                    report.stopped = "interrupted" if self._stop.is_set() else "budget"
                if report.stopped:
                    break
        if report.stopped == "budget" and not report.suites:
            raise UserError(
                "The time budget was over before the tests had passed twice on the unchanged code."
            )
        self._report_missing(report)
        if not report.stopped and time.monotonic() > self._deadline:
            report.stopped = "budget"
        report.seconds = time.monotonic() - started
        return report

    def _report_missing(self, report: Report) -> None:
        """Mutants of an earlier report that are gone: usually their line has been edited."""
        missing = self.options.only - {result.mutant.id for result in report.results}
        if missing and not report.stopped:
            text = f"There is no mutant {', '.join(sorted(missing))} in {report.scope} any more."
            if missing == self.options.only:
                raise UserError(text)
            self._notice(report, text)

    @contextmanager
    def _workspace(self, root: Path) -> Iterator[Workspace]:
        space = Workspace(root, keep=self.options.keep)
        try:
            yield space
        finally:
            self._stop.set()
            space.close()

    def _scope(self, root: Path) -> scopes.Scope:
        start = self.options.start.resolve()
        if self.options.paths:
            return scopes.from_paths(root, start, self.options.paths)
        if self.options.everything:
            inside = start.is_relative_to(root)
            return scopes.everything(root, start.relative_to(root).as_posix() if inside else ".")
        return scopes.from_git(root, self.options.base)

    def _divide(self, root: Path, scope: scopes.Scope, space: Workspace) -> dict[Runner, _Part]:
        detector = Detector(
            root,
            space.inventory.files,
            command=self.options.command,
            python=self.options.python,
            extra=self.options.extra,
        )
        parts: dict[Runner, _Part] = {}
        for path, lines in sorted(scope.files.items()):
            parts.setdefault(detector.runner_for(path), _Part()).files[path] = lines
        for path in sorted(scope.tests):
            parts.setdefault(detector.runner_for(path), _Part()).tests.add(path)
        for runner, part in parts.items():
            runner.probes = self.options.probe
            if scope.judges_only:
                runner.only = frozenset(part.tests)
        return parts

    # One package

    def _run_suite(self, report: Report, space: Workspace, runner: Runner, part: _Part) -> None:
        box = space.box(0)
        files = part.files or self._followable(space, runner)
        reach, first = self._baseline(report, runner, space, files)
        if part.follows_tests:
            called = {
                path
                for name, test in first.tests.items()
                if test.file in part.tests
                for path in test.calls
            }
            files = {path: None for path in files if path in called}
        report.sources.update((path, (box.root / path).read_bytes()) for path in files)
        mutants = self._mutants(report.sources, files)
        if part.follows_tests:
            mutants = _in_called_functions(mutants, reach, part.tests)
        if self.options.only:
            mutants = [m for m in mutants if m.id in self.options.only]

        suite = Suite(runner.describe(), runner.workdir, runner.per_test, len(first.tests))
        suite.seconds = first.seconds
        self._measure_coverage(suite, reach, files, mutants, part)
        report.suites.append(suite)
        self.observer.baseline_known(suite)

        pending = []
        for mutant in mutants:
            if reach.select(mutant, set()) is None:
                suite.results.append(Result(mutant, Status.UNREACHED))
            else:
                pending.append(mutant)
        for i, result in enumerate(suite.results, 1):
            self.observer.result(result, i, len(mutants), 0)
        if pending:
            self._judge_all(suite, space, runner, reach, report.sources, pending)
        judged = {result.mutant.id for result in suite.results}
        suite.results += [Result(m, Status.SKIPPED) for m in mutants if m.id not in judged]

        if runner.per_test:
            wanted = [n for n in reach.order if not part.tests or reach.files[n] in part.tests]
            suite.teeth = judge_tests(wanted, mutants, suite.results, reach)
            if part.follows_tests:
                suite.idle_tests = [n for n in wanted if not first.tests[n].calls]

    def _followable(self, space: Workspace, runner: Runner) -> dict[str, set[int] | None]:
        """Every source file of the package: which of them count is known after the baseline."""
        found: dict[str, set[int] | None] = {}
        for path in space.inventory.files:
            dialect = dialect_for(path)
            if dialect is None or dialect.name not in runner.languages or not runner.owns(path):
                continue
            if path in space.inventory.ignored:
                continue
            if not noise.is_test_file(path) and not noise.is_config(path):
                found[path] = None
        return found

    def _baseline(
        self, report: Report, runner: Runner, space: Workspace, files: dict
    ) -> tuple[Reach, Baseline]:
        """Run the tests twice, and refuse to judge anything with tests that cannot be trusted."""
        logs, box = space.folder("logs"), space.box(0)
        first = runner.baseline(box, logs, files, cancelled=self._out_of_time)
        _refuse(first, runner, space.inventory.left_out)
        second = runner.baseline(box, logs, files, first=first, cancelled=self._out_of_time)
        reach = Reach(first, second)
        if second.problem or second.failures:
            self._refuse_if_flaky(runner, box, logs, files, first, second)
            self._keep_together(report, runner, box, logs, reach, set(second.failures))
        if second.note:
            self._notice(report, second.note)
        lost = first.tests.keys() - second.tests.keys() - second.failures.keys()
        if lost:
            reach.forget(lost)
            self._notice(report, f"{_some(lost)} cannot be run by name and does not judge.")
        return reach, first

    def _refuse_if_flaky(
        self,
        runner: Runner,
        box: Box,
        logs: Path,
        files: dict,
        first: Baseline,
        second: Baseline,
    ) -> None:
        """Tell tests that depend on their order, which can be respected, from unreliable ones."""
        broken = second.failures
        if runner.reorders and broken and broken.keys() <= first.tests.keys():
            again = runner.baseline(box, logs, files, first=first, cancelled=self._out_of_time)
            broken = {
                name: broken.get(name) or again.failures[name]
                for name in broken.keys() ^ again.failures.keys()
            }
            if not broken and not again.problem:
                broken = runner.baseline(box, logs, files, cancelled=self._out_of_time).failures
                if not broken:
                    return
        name = next(iter(broken), "the suite")
        raise UserError(
            f"The tests are flaky: {name} passed and failed on the same code. "
            f"Fix it or leave it out before measuring anything.\n"
            f"{(broken.get(name) or second.problem).strip()}"
        )

    def _keep_together(
        self, report: Report, runner: Runner, box: Box, logs: Path, reach: Reach, suspects: set[str]
    ) -> None:
        """Tests that only pass in their original order run as whole files from now on."""
        reach.together = {reach.files[name] for name in suspects}
        whole = tuple(n for n, file in reach.files.items() if file in reach.together)
        verdict = runner.judge(box, logs, "", Selection(whole), self._out_of_time)
        if verdict.status is Status.SURVIVED:
            text = f"{_some(suspects)} only passes in the original order, so its file runs whole."
        else:
            reach.forget(whole)
            reach.together = set()
            text = f"{_some(suspects)} only passes after tests of other files and does not judge."
        self._notice(report, text)

    def _notice(self, report: Report, text: str) -> None:
        report.notices.append(text)
        self.observer.notice(text)

    def _mutants(
        self, sources: dict[str, bytes], files: dict[str, set[int] | None]
    ) -> list[Mutant]:
        found = []
        scope = scopes.Scope(files)
        for path in files:
            source, dialect = sources[path], dialect_for(path)
            assert dialect is not None
            lines = source.split(b"\n")
            for mutant in mutate(path, source, dialect):
                if scope.holds(mutant) and IGNORE_MARK not in lines[mutant.line - 1]:
                    found.append(mutant)
        return found

    def _measure_coverage(
        self, suite: Suite, reach: Reach, files: dict, mutants: list[Mutant], part: _Part
    ) -> None:
        for path, lines in files.items():
            if part.follows_tests:  # only the functions that are in scope
                spans = [m.statement for m in mutants if m.path == path]
                lines = {n for first, last in spans for n in range(first, last + 1)}
            covered, statements = reach.coverage(path, lines)
            suite.covered += covered
            suite.statements += statements

    # Workers

    def _out_of_time(self) -> bool:
        return self._stop.is_set() or time.monotonic() > self._deadline

    def _judge_all(
        self,
        suite: Suite,
        space: Workspace,
        runner: Runner,
        reach: Reach,
        sources: dict[str, bytes],
        pending: list[Mutant],
    ) -> None:
        schedule, unproven = Schedule(pending), set(reach.order)
        workers = min(self.options.workers or default_workers(), runner.max_workers, len(pending))
        logs, lock = space.folder("logs"), threading.Lock()
        patient = self.options.every_test
        finished: queue.Queue[Result | Exception | None] = queue.Queue()

        def work(box: Box) -> None:
            try:
                while not self._out_of_time():
                    with lock:
                        mutant = schedule.next()
                        selection = reach.select(mutant, unproven, patient) if mutant else None
                    if mutant is None or selection is None:
                        break
                    source = sources[mutant.path]
                    finished.put(
                        self._judge_one(box, logs, runner, reach, mutant, source, selection)
                    )
            except Cancelled:
                pass
            except Exception as error:
                finished.put(error)
            finally:
                finished.put(None)

        self.observer.judging(len(pending), workers)
        space.prepare(workers)
        before, started = len(suite.results), time.monotonic()
        total = before + len(pending)
        for index in range(workers):
            threading.Thread(target=work, args=(space.box(index),), daemon=True).start()
        active, interrupted = workers, False
        while active:
            try:
                item = finished.get(timeout=0.2)  # without a timeout Ctrl-C is ignored on Windows
            except queue.Empty:
                continue
            except KeyboardInterrupt:
                self._stop.set()
                interrupted = True
                continue
            if item is None:
                active -= 1
            elif isinstance(item, Exception):
                self._stop.set()
                raise item
            else:
                with lock:
                    schedule.learn(item)
                    if not patient:
                        unproven.difference_update(item.failed)
                suite.results.append(item)
                done = len(suite.results)
                pace = (time.monotonic() - started) / (done - before)
                self.observer.result(item, done, total, pace * (total - done))
        if interrupted:
            raise KeyboardInterrupt

    def _judge_one(
        self,
        box: Box,
        logs: Path,
        runner: Runner,
        reach: Reach,
        mutant: Mutant,
        source: bytes,
        selection: Selection,
    ) -> Result:
        started = time.monotonic()
        box.write(mutant.path, mutant.apply(source))
        verdict = runner.judge(box, logs, mutant.path, selection, self._out_of_time)
        if runner.single_tests:
            verdict = self._give_every_test_its_turn(box, logs, runner, mutant, selection, verdict)
        box.write(mutant.path, source)
        direct = reach.tests_on(mutant)
        result = Result(
            mutant,
            verdict.status,
            ran=verdict.ran,
            reaching=tuple(name for name in verdict.ran if name in direct),
            failed=verdict.failed,
            seconds=time.monotonic() - started,
            detail=verdict.detail,
        )
        if verdict.status is Status.SURVIVED and self.options.probe:
            return runner.probe(box, logs, result, self._out_of_time)
        return result

    def _give_every_test_its_turn(
        self,
        box: Box,
        logs: Path,
        runner: Runner,
        mutant: Mutant,
        selection: Selection,
        verdict: Verdict,
    ) -> Verdict:
        """Run the tests that lost their turn because an earlier one crashed or hung."""
        for _ in range(3):
            left = tuple(n for n in selection.reaching if n in selection.unproven - {*verdict.ran})
            if not left or verdict.detail not in ("crash", "timeout"):
                break
            again = Selection(left, unproven=frozenset(left))
            more = runner.judge(box, logs, mutant.path, again, self._out_of_time)
            if not more.ran:
                break
            verdict = replace(
                verdict, ran=verdict.ran + more.ran, failed=verdict.failed + more.failed
            )
        return verdict


def default_workers() -> int:
    """Half of the cores, since test runners start helpers of their own, and four at most."""
    return max(1, min(4, (os.cpu_count() or 2) // 2))


def _in_called_functions(mutants: list[Mutant], reach: Reach, tests: set[str]) -> list[Mutant]:
    """Mutants in functions that these test files execute, at least in part."""
    judges = {name for name, file in reach.files.items() if file in tests}
    called = {
        (mutant.path, mutant.function)
        for mutant in mutants
        if not judges.isdisjoint(reach.tests_on(mutant))
    }
    return [m for m in mutants if (m.path, m.function) in called]


def _refuse(baseline: Baseline, runner: Runner, left_out: list[str]) -> None:
    if baseline.failures:
        name, message = next(iter(baseline.failures.items()))
        others = len(baseline.failures) - 1
        more = f" and {others} more fail" if others else " fails"
        raise UserError(
            f"The tests have to pass before the code is changed, but {name}{more} "
            f"in a clean copy of the project.\n{message.strip()}"
            + (f"\nToo large to be copied: {', '.join(left_out[:5])}" if left_out else "")
        )
    if baseline.problem:
        raise UserError(f"{runner.describe()}: {baseline.problem}")


def _some(names: set[str]) -> str:
    first = min(names)
    return first if len(names) == 1 else f"{first} (and {len(names) - 1} more)"
