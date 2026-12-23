"""The report for people: survivors as they are found, then what they add up to."""

from __future__ import annotations

import os
import shutil
import sys
import textwrap
import time
from collections.abc import Mapping
from typing import TextIO

from testbite import report as shared
from testbite.engine import Observer, Report, Suite
from testbite.model import Result, Status
from testbite.report import count, percent
from testbite.runners.base import Runner


class Style:
    """Colours and characters that the output can show."""

    def __init__(self, stream: TextIO) -> None:
        self.live = stream.isatty()
        wanted = os.environ.get("FORCE_COLOR") or os.environ.get("CLICOLOR_FORCE")
        self.color = bool(wanted) or (self.live and not os.environ.get("NO_COLOR"))
        self.width = min(shutil.get_terminal_size((100, 24)).columns, 110)
        encoding = (stream.encoding or "").lower().replace("-", "")
        self.bar = ("\u2588", "\u2591") if encoding == "utf8" else ("#", ".")
        if self.color and sys.platform == "win32":
            os.system("")  # switches the console to ANSI sequences

    def paint(self, text: str, *codes: int) -> str:
        if not self.color or not codes:
            return text
        return f"\x1b[{';'.join(str(c) for c in codes)}m{text}\x1b[0m"

    def bold(self, text: str) -> str:
        return self.paint(text, 1)

    def dim(self, text: str) -> str:
        return self.paint(text, 2)

    def red(self, text: str) -> str:
        return self.paint(text, 31)

    def green(self, text: str) -> str:
        return self.paint(text, 32)

    def yellow(self, text: str) -> str:
        return self.paint(text, 33)


class Terminal(Observer):
    """Prints while the run is going on. `finish` prints the summary."""

    def __init__(self, stream: TextIO, *, limit: int, tests_first: bool = False) -> None:
        self.stream = stream
        self.style = Style(stream)
        self.limit = limit
        self.tests_first = tests_first
        self._shown = 0
        self._survived = 0
        self._last_status = 0.0
        self._has_status = False
        self._sources: Mapping[str, bytes] = {}

    # During the run

    def started(self, report: Report) -> None:
        self._sources = report.sources
        self._line(f"{self.style.bold('testbite')}  {report.scope}")

    def runner_known(self, runner: Runner) -> None:
        where = "" if runner.workdir == "." else f" in {runner.workdir}"
        self._line(f"{'':10}{runner.describe()}{where}")
        self._status("running the tests on the unchanged code ...")

    def notice(self, text: str) -> None:
        self._line(f"{'':10}{self.style.yellow('note:')} {text}")

    def baseline_known(self, suite: Suite) -> None:
        if suite.per_test:
            text = f"{count(suite.tests, 'test')} pass{'es' if suite.tests == 1 else ''}"
        else:
            text = "The command succeeds"
        text += f" in {suite.seconds:.1f} s, twice."
        if suite.lines:
            lines = count(suite.lines, "line")
            text += f" They run {percent(suite.executed / suite.lines)} of the {lines} of code."
        self._line(f"{'':10}{text}\n")

    def judging(self, mutants: int, workers: int) -> None:
        self._status(f"trying {count(mutants, 'mutant')} with {count(workers, 'worker')} ...")

    def result(self, result: Result, done: int, total: int, seconds_left: float) -> None:
        if result.status is Status.SURVIVED:
            self._survived += 1
            if not self.tests_first and self._shown < self.limit:
                self._shown += 1
                self._survivor(result)
        left = f", about {_duration(seconds_left)} left" if seconds_left > 2 else ""
        self._status(f"{done} of {total} mutants, {self._survived} survived{left}")

    def questioning(self, tests: int) -> None:
        self._status(f"looking for changes that {count(tests, 'silent test')} would notice ...")

    def _survivor(self, result: Result) -> None:
        style, mutant = self.style, result.mutant
        diff = shared.diff_of(mutant, self._sources[mutant.path])
        head = f"{style.red('SURVIVED')}  {style.bold(shared.place(mutant))}"
        self._line(f"{head}  {shared.owner(mutant)}: {shared.gap(mutant)}")
        for line in diff.removed:
            self._line(f"{'':10}{style.red('- ' + line)}")
        for line in diff.added:
            self._line(f"{'':10}{style.green('+ ' + line)}")
        self._paragraph(shared.witnesses(result), dim=True)
        self._paragraph(shared.advice(result))
        self._line("")

    # Afterwards

    def finish(self, report: Report) -> None:
        self._clear()
        if self.tests_first:
            self._teeth(report, limit=self.limit)
        hidden = self._survived - self._shown
        if hidden and not self.tests_first:
            more = count(hidden, "more survivor")
            self._line(f"{'':10}and {more}: --max 0 shows all of them\n")
        self._not_run(report)
        self._score(report)
        if not self.tests_first:
            self._teeth(report, limit=5)
        for reason, text in (
            ("budget", "The time budget ran out"),
            ("interrupted", "Interrupted"),
        ):
            if report.stopped == reason:
                left = len(report.having(Status.SKIPPED))
                self._line(self.style.yellow(f"{text}: {count(left, 'mutant')} not tried."))

    def _not_run(self, report: Report) -> None:
        groups = shared.unrun(report)
        for group in groups[: self.limit]:
            place = self.style.bold(group.place)
            what = f"{group.function}()" if group.function else "module level"
            noun = count(len(group.mutants), "mutant")
            head = self.style.yellow("NOT RUN ")
            self._line(f"{head}  {place}  {what}: no test executes this ({noun})")
        if len(groups) > self.limit:
            more = count(len(groups) - self.limit, "more place")
            self._line(f"{'':10}and {more}: --max 0 shows all of them")
        if report.having(Status.UNREACHED):
            self._line("")

    def _score(self, report: Report) -> None:
        score = report.score
        if score is None:
            self._line("There is nothing to break in this scope.")
            return
        caught = len(report.having(Status.CAUGHT))
        survived = len(report.having(Status.SURVIVED))
        missed = len(report.having(Status.UNREACHED))
        if not report.repeats:
            filled = round(score * 24)
            bar = self.style.bar[0] * filled + self.style.dim(self.style.bar[1] * (24 - filled))
            self._line(f"{self.style.bold('bite score ' + percent(score))}  {bar}")
        total = caught + survived + missed
        parts = [f"{caught} of {count(total, 'mutant')} caught", f"{survived} survived"]
        doubtful = sum(1 for result in report.having(Status.SURVIVED) if result.swallowed)
        if doubtful:
            parts[-1] += f" ({doubtful} may be equivalent)"
        if missed:
            parts.append(f"{missed} on lines no test executes")
        invalid = len(report.having(Status.INVALID))
        if invalid:
            parts.append(f"{invalid} not counted because they do not compile")
        self._line(f"{', '.join(parts)}, in {_duration(report.seconds)}")

    def _teeth(self, report: Report, limit: int) -> None:
        """The tests that never failed. With --tests, every test with what it caught."""
        judged = [t for t in report.teeth if t.judged and t.reached]
        toothless = [t for t in judged if t.toothless]
        if self.tests_first:
            shown = sorted(judged, key=lambda t: (t.caught / t.reached, -t.reached, t.test))
        else:
            shown = sorted(toothless, key=lambda t: (-t.reached, t.test))
        if toothless:
            title = f"{len(toothless)} of {count(len(judged), 'test')} never failed for any mutant"
            self._line(f"\n{self.style.red('NO TEETH')}  {title}")
        elif self.tests_first and judged:
            self._line("Every test that ran a mutant has caught at least one.")
        for teeth in shown[:limit]:
            name = teeth.test if teeth.caught else self.style.bold(teeth.test)
            caught = f"caught {teeth.caught} of the {count(teeth.reached, 'mutant')} it ran"
            told = caught if teeth.caught else shared.passed_for(teeth)
            self._line(f"{'':10}{name}  {self.style.dim(told)}")
        if len(shown) > limit:
            self._line(f"{'':10}and {len(shown) - limit} more: --tests --max 0 shows all of them")
        idle = [name for suite in report.suites for name in suite.idle_tests]
        if idle:
            verb = "runs" if len(idle) == 1 else "run"
            names = shared.test_names(idle)
            self._line(f"\n{self.style.red('IDLE')}      {names} {verb} none of the project's code")
        if self.tests_first and (shown or idle):
            self._line("")

    # Printing

    def _paragraph(self, text: str, *, dim: bool = False) -> None:
        for line in textwrap.wrap(text, self.style.width - 10, break_on_hyphens=False):
            self._line(f"{'':10}{self.style.dim(line) if dim else line}")

    def _line(self, text: str) -> None:
        self._clear()
        print(text, file=self.stream, flush=True)

    def _status(self, text: str) -> None:
        """One line that is overwritten. Not for log files."""
        if not self.style.live or time.monotonic() - self._last_status < 0.05:
            return
        self._last_status = time.monotonic()
        self._clear()
        print(self.style.dim(text[: self.style.width - 1]), end="", file=self.stream, flush=True)
        self._has_status = True

    def _clear(self) -> None:
        if self._has_status:
            print(f"\r{'':{self.style.width - 1}}\r", end="", file=self.stream)
            self._has_status = False


def _duration(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.0f} s" if seconds >= 10 else f"{seconds:.1f} s"
    return f"{int(seconds // 60)} min {int(seconds % 60)} s"
