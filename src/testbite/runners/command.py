"""Test commands that are judged by their exit status: `--cmd`, and cargo, Maven and Gradle.

Nothing is known about single tests here, so every mutant costs a run of the whole suite.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

from testbite.model import Status, TestInfo, UserError
from testbite.process import Finished, detached_environment, run
from testbite.runners.base import (
    Baseline,
    Runner,
    Selection,
    Verdict,
    last_lines,
    never,
    unfinished,
)
from testbite.workspace import Box

_FIRST_RUN_LIMIT = 3600.0


class CommandRunner(Runner):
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
        done = self._run(box, logs, self.command, _FIRST_RUN_LIMIT, cancelled)
        found = Baseline(seconds=done.seconds, output=done.output)
        if done.code == 0:
            found.tests[self.command] = TestInfo(self.command, "", done.seconds)
            self._limit = max(self._limit, 10 + 4 * done.seconds)
            self.memory.learn(done.peak_memory)
        elif done.stopped:
            found.problem = unfinished(done)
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
        done = self._run(box, logs, self.command, self._limit, cancelled)
        if done.stopped:
            return Verdict(Status.CAUGHT, detail=done.stopped)
        return Verdict(Status.SURVIVED if done.code == 0 else Status.CAUGHT)

    def _run(
        self, box: Box, logs: Path, command: str, timeout: float, cancelled: Callable[[], bool]
    ) -> Finished:
        text = " ".join([command, *map(_quote, self.extra)])
        shell: str | list[str] = ["/bin/sh", "-c", text]
        if sys.platform == "win32":  # /s: strip the outer quotes and leave all the others alone
            shell = f'"{os.environ.get("COMSPEC", "cmd.exe")}" /d /s /c "{text}"'
        return run(
            shell,
            cwd=self.directory(box),
            env=detached_environment(),
            timeout=timeout,
            memory=self.memory.limit,
            scratch=logs,
            cancelled=cancelled,
        )


class BuildToolRunner(CommandRunner):
    """A command for a compiled language. A change that does not compile is not the tests' merit."""

    max_workers = 2  # compilers use all cores by themselves

    def __init__(
        self, root: Path, workdir: str, extra: Sequence[str], build: str, command: str
    ) -> None:
        super().__init__(root, workdir, extra, command)
        self.build = build
        self._build_limit = 0.0

    def describe(self) -> str:
        return f"{super().describe()} (experimental)"

    def baseline(
        self,
        box: Box,
        logs: Path,
        traced: Iterable[str],
        *,
        first: Baseline | None = None,
        cancelled: Callable[[], bool] = never,
    ) -> Baseline:
        built = self._run(box, logs, self.build, _FIRST_RUN_LIMIT, cancelled)
        if built.stopped:
            raise UserError(f"`{self.build}`: {unfinished(built)}")
        if built.code != 0:
            raise UserError(f"`{self.build}` fails:\n{last_lines(built.output)}")
        self._build_limit = max(self._build_limit, 60 + 4 * built.seconds)
        found = super().baseline(box, logs, traced, first=first, cancelled=cancelled)
        self.memory.learn(built.peak_memory)
        return found

    def judge(
        self,
        box: Box,
        logs: Path,
        changed: str,
        selection: Selection,
        cancelled: Callable[[], bool] = never,
    ) -> Verdict:
        built = self._run(box, logs, self.build, self._build_limit, cancelled)
        if built.code != 0:
            return Verdict(Status.INVALID, detail=built.stopped or "does not compile")
        return super().judge(box, logs, changed, selection, cancelled)


def cargo(root: Path, workdir: str, extra: Sequence[str]) -> Runner:
    _require("cargo")
    return BuildToolRunner(root, workdir, extra, "cargo test --no-run", "cargo test")


def java(root: Path, workdir: str, extra: Sequence[str]) -> Runner:
    if (root / workdir / "pom.xml").exists():
        tool, build, test = _wrapped(root, workdir, "mvnw", "mvn"), "test-compile", "test"
        flags = "-q -B"
    else:
        tool, build, test = _wrapped(root, workdir, "gradlew", "gradle"), "testClasses", "test"
        flags = "-q --no-daemon"  # a daemon would not outlive a single run here anyway
    return BuildToolRunner(
        root, workdir, extra, f"{tool} {flags} {build}", f"{tool} {flags} {test}"
    )


def _wrapped(root: Path, workdir: str, wrapper: str, tool: str) -> str:
    """The wrapper script that a project brings along, as seen from the package, or the tool."""
    names = {"mvnw": "mvnw.cmd", "gradlew": "gradlew.bat"}
    name = names[wrapper] if sys.platform == "win32" else wrapper
    folder = root / workdir
    for up in (folder, *folder.parents):
        if (up / name).is_file():
            path = os.path.relpath(up / name, folder)
            return path if os.sep in path else f".{os.sep}{path}"
        if up == root:
            break
    _require(tool)
    return tool


def _require(tool: str) -> None:
    if shutil.which(tool) is None:
        raise UserError(f"{tool} is not on the PATH.")


def _quote(argument: str) -> str:
    if sys.platform == "win32":
        return subprocess.list2cmdline([argument])
    return shlex.quote(argument)
