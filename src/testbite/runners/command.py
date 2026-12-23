"""Any other test command. All it has to do is exit with a status other than 0 when a test fails."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

from testbite.model import Status, TestInfo
from testbite.process import Finished, detached_environment, run
from testbite.runners.base import Baseline, Runner, Selection, Verdict, last_lines, never
from testbite.workspace import Box

_FIRST_RUN_LIMIT = 3600.0


class CommandRunner(Runner):
    """Knows nothing about single tests, so every mutant costs a run of the whole suite."""

    languages = ("python", "javascript", "typescript", "go", "rust", "java")
    per_test = False
    max_workers = 4

    def __init__(self, root: Path, workdir: str, extra: Sequence[str], command: str) -> None:
        super().__init__(root, workdir, extra)
        self.command = command
        self._limit = 0.0

    def describe(self) -> str:
        return f"`{self.command}`, judged by its exit status"

    def baseline(
        self,
        box: Box,
        logs: Path,
        traced: Iterable[str],
        *,
        first: Baseline | None = None,
        cancelled: Callable[[], bool] = never,
    ) -> Baseline:
        done = self._run(box, logs, _FIRST_RUN_LIMIT, cancelled)
        found = Baseline(seconds=done.seconds, memory=done.peak_memory, output=done.output)
        if done.code == 0:
            found.tests[self.command] = TestInfo(self.command, "", done.seconds)
            self._limit = max(self._limit, 10 + 4 * done.seconds)
        else:
            found.failures[self.command] = last_lines(done.output)
        return found

    def judge(
        self,
        box: Box,
        logs: Path,
        changed: str,
        selection: Selection,
        cancelled: Callable[[], bool] = never,
    ) -> Verdict:
        done = self._run(box, logs, self._limit, cancelled)
        if done.timed_out:
            return Verdict(Status.CAUGHT, detail="timeout")
        return Verdict(Status.SURVIVED if done.code == 0 else Status.CAUGHT)

    def _run(self, box: Box, logs: Path, timeout: float, cancelled: Callable[[], bool]) -> Finished:
        text = " ".join([self.command, *map(_quote, self.extra)])
        shell: str | list[str] = ["/bin/sh", "-c", text]
        if sys.platform == "win32":  # /s: strip the outer quotes and leave all the others alone
            shell = f'"{os.environ.get("COMSPEC", "cmd.exe")}" /d /s /c "{text}"'
        return run(
            shell,
            cwd=self.directory(box),
            env=detached_environment(),
            timeout=timeout,
            scratch=logs,
            cancelled=cancelled,
        )


def _quote(argument: str) -> str:
    if sys.platform == "win32":
        return subprocess.list2cmdline([argument])
    import shlex

    return shlex.quote(argument)
