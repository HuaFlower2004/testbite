"""go test. The toolchain brings its own coverage, so nothing has to be added to the code."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from testbite.model import Mutant, Status, TestInfo, UserError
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
_TEST_FUNCTION = re.compile(r"^func ((?:Test|Example|Fuzz)\w*)\(", re.MULTILINE)
_BLOCK = re.compile(r"^(.+):(\d+)\.(\d+),(\d+)\.(\d+) (\d+) (\d+)$")
_MOST_SINGLE_RUNS = 400
"""With more tests than this, one process per test takes longer than it saves."""
_ALL_OUTPUT = 1_000_000_000
"""`go test -json` prints several lines per subtest, and all of them count."""


@dataclass
class Package:
    path: str
    """Import path."""
    folder: str
    """Relative to the project root."""
    imports: set[str] = field(default_factory=set)
    """Everything that its tests are linked with, directly or not."""
    tests: dict[str, tuple[str, int]] = field(default_factory=dict)
    """Test functions with the file and the line where they start."""


class GoRunner(Runner):
    languages = ("go",)
    single_tests = True
    reorders = True
    max_workers = 2  # the compiler uses all cores by itself

    def __init__(self, root: Path, workdir: str, extra: Sequence[str]) -> None:
        super().__init__(root, workdir, extra)
        if shutil.which("go") is None:
            raise UserError("go is not on the PATH.")
        self._packages: dict[str, Package] = {}
        self._home: dict[str, Package] = {}
        """The package of each test."""
        self._durations: dict[str, float] = {}
        self._seconds = 0.0

    def describe(self) -> str:
        done = subprocess.run(["go", "env", "GOVERSION"], capture_output=True, text=True)
        return f"go test, {done.stdout.strip()}"

    # The two baseline runs

    def baseline(
        self,
        box: Box,
        logs: Path,
        traced: Iterable[str],
        *,
        first: Baseline | None = None,
        cancelled: Callable[[], bool] = never,
    ) -> Baseline:
        if first is not None:
            return self._one_by_one(box, logs, list(traced), first, cancelled)
        self._list_packages(box, logs)
        tests = [t for p in self._packages.values() for t in self._ids(p) if self._may_judge(t)]
        done = self._test(
            box, logs, ["./..."], self._pattern(tests) if self.only else "", [], cancelled=cancelled
        )
        found = Baseline(seconds=done.seconds, output=done.output)
        if done.stopped:
            found.problem = unfinished(done)
            return found
        ran = _read_events(done.output)
        for package in self._packages.values():
            for name, (file, line) in package.tests.items():
                outcome = ran.tests.get((package.path, name))
                identity = f"{file}::{name}"
                if outcome is None or not self._may_judge(identity):
                    continue
                if outcome.action == "pass":
                    found.tests[identity] = TestInfo(identity, file, outcome.seconds, line)
                    self._home[identity] = package
                    self._durations[identity] = outcome.seconds
                elif outcome.action == "fail":
                    found.failures[identity] = outcome.output[-2000:]
                else:
                    found.neutral += 1
        for path, output in ran.broken.items():
            found.failures[path] = output[-2000:]
        self._seconds = found.seconds
        self.memory.learn(done.peak_memory)
        if not found.failures:
            if done.code:
                found.problem = f"go test failed:\n{last_lines(ran.log or done.output)}"
            elif not found.tests:
                found.problem = "No tests were found."
        return found

    def _ids(self, package: Package) -> list[str]:
        return [f"{file}::{name}" for name, (file, _) in package.tests.items()]

    def _may_judge(self, identity: str) -> bool:
        return not self.only or identity.partition("::")[0] in self.only

    def _list_packages(self, box: Box, logs: Path) -> None:
        fields = "ImportPath,Dir,Deps,TestGoFiles,XTestGoFiles,TestImports,XTestImports"
        done = self._go(box, logs, ["list", "-e", f"-json={fields}", "./..."])
        decoder, text, position = json.JSONDecoder(), done.output, done.output.find("{")
        listed = []
        while 0 <= position < len(text):
            try:
                entry, position = decoder.raw_decode(text, position)
            except ValueError:
                break
            listed.append(entry)
            position = text.find("{", position)
        linked = {e["ImportPath"]: {e["ImportPath"], *(e.get("Deps") or ())} for e in listed}
        for entry in listed:
            folder = Path(entry["Dir"]).resolve().relative_to(box.root).as_posix()
            package = Package(entry["ImportPath"], folder, set(linked[entry["ImportPath"]]))
            for name in (*(entry.get("TestImports") or ()), *(entry.get("XTestImports") or ())):
                package.imports |= linked.get(name, {name})
            for file in (*(entry.get("TestGoFiles") or ()), *(entry.get("XTestGoFiles") or ())):
                path = file if folder == "." else f"{folder}/{file}"
                source = (box.root / path).read_text(encoding="utf-8", errors="replace")
                for match in _TEST_FUNCTION.finditer(source):
                    if match.group(1) != "TestMain":
                        line = source.count("\n", 0, match.start()) + 1
                        package.tests[match.group(1)] = path, line
            self._packages[package.path] = package

    def _one_by_one(
        self,
        box: Box,
        logs: Path,
        traced: list[str],
        first: Baseline,
        cancelled: Callable[[], bool],
    ) -> Baseline:
        """Every test alone in a process, which shows what it runs and whether it needs others."""
        folders = {PurePosixPath(path).parent.as_posix() for path in traced}
        targets = {p.path for p in self._packages.values() if p.folder in folders}
        found = Baseline(output=first.output)
        blocks = _Blocks(box.root, self._packages, set(traced))
        for package in self._packages.values():
            names = [t for t in first.tests if self._home[t] is package]
            if not names:
                continue
            if targets.isdisjoint(package.imports):
                found.tests |= {name: first.tests[name] for name in names}  # cannot reach anything
                continue
            binary = self._compile(box, logs, package, targets, cancelled)
            groups = [[name] for name in reversed(names)]
            if len(first.tests) > _MOST_SINGLE_RUNS:
                groups = [names]
                self.per_test = False
            with ThreadPoolExecutor(self.workers) as pool:

                def alone(group: list[str], binary=binary, package=package):
                    return self._run_binary(box, logs, package, binary, group, cancelled)

                for group, (done, profile) in zip(groups, pool.map(alone, groups), strict=True):
                    if done.code != 0:
                        found.failures[group[0]] = last_lines(done.output, 30)
                        continue
                    executed = blocks.read(profile)
                    for name in group:
                        info = first.tests[name]
                        test = TestInfo(name, info.file, info.duration, info.line, executed)
                        # A test calls the package it sits in. Everything else is a detail of that.
                        test.calls = {
                            path: None
                            for path, spots in executed.items()
                            if spots and PurePosixPath(path).parent.as_posix() == package.folder
                        }
                        found.tests[name] = test
            binary.unlink(missing_ok=True)
        for path in traced:
            found.known[path] = blocks.spots(path)
            found.code[path] = blocks.code(path)
            found.spots[path] = blocks.finder(path)
        return found

    def _compile(
        self,
        box: Box,
        logs: Path,
        package: Package,
        targets: set[str],
        cancelled: Callable[[], bool],
    ) -> Path:
        binary = logs / (re.sub(r"\W+", "-", package.path) + ".test.exe")
        command = ["test", "-c", "-cover", f"-coverpkg={','.join(sorted(targets))}"]
        command += ["-o", str(binary), *self.extra, package.path]
        done = self._go(box, logs, command, cancelled=cancelled)
        if done.code != 0:
            raise UserError(f"{package.path} does not compile:\n{last_lines(done.output)}")
        return binary

    def _run_binary(
        self,
        box: Box,
        logs: Path,
        package: Package,
        binary: Path,
        tests: list[str],
        cancelled: Callable[[], bool],
    ) -> tuple[Finished, Path]:
        names = [name.partition("::")[2] for name in tests]
        profile = logs / f"{binary.stem}-{names[0]}.cover"
        done = run(
            [binary, f"-test.run=^({'|'.join(names)})$", f"-test.coverprofile={profile}"],
            cwd=box.root / package.folder,
            env=detached_environment(),
            timeout=60 + 20 * sum(self._durations[name] for name in tests),
            memory=self.memory.limit,
            scratch=logs,
            cancelled=cancelled,
        )
        return done, profile

    # Mutants

    def judge(
        self,
        box: Box,
        logs: Path,
        changed: str,
        selection: Selection,
        cancelled: Callable[[], bool] = never,
    ) -> Verdict:
        chosen = selection.everything
        packages = sorted({self._home[name].path for name in chosen})
        limit = 10 + 10 * sum(self._durations[name] for name in chosen)
        flags = ["-vet=off", f"-timeout={limit:.0f}s"]
        if not selection.unproven:
            flags.append("-failfast")
        done = self._test(
            box,
            logs,
            packages,
            self._pattern(chosen),
            flags,
            timeout=60 + 5 * self._seconds + 2 * limit,
            cancelled=cancelled,
        )
        if done.stopped:
            return Verdict(Status.CAUGHT, detail=done.stopped)
        outcome = _read_events(done.output)
        if outcome.broken:
            return Verdict(Status.INVALID, detail="does not compile")
        ran, failed = [], []
        for name in chosen:
            package, function = self._home[name], name.partition("::")[2]
            result = outcome.tests.get((package.path, function))
            if result is not None and result.action in ("pass", "fail"):
                ran.append(name)
                if result.action == "fail":
                    failed.append(name)
        if failed or done.code:
            hung = "panic: test timed out after" in outcome.log
            crashed = "panic:" in outcome.log and len(ran) < len(chosen)
            detail = "timeout" if hung else "crash" if crashed else ""
            return Verdict(Status.CAUGHT, tuple(ran), tuple(failed), detail)
        return Verdict(Status.SURVIVED, tuple(ran))

    @staticmethod
    def _pattern(tests: Iterable[str]) -> str:
        names = dict.fromkeys(name.partition("::")[2] for name in tests)
        return f"^({'|'.join(names)})$"

    # Running

    def _test(
        self,
        box: Box,
        logs: Path,
        packages: list[str],
        pattern: str,
        flags: list[str],
        *,
        timeout: float = _FIRST_RUN_LIMIT,
        cancelled: Callable[[], bool] = never,
    ) -> Finished:
        command = ["test", "-json", "-count=1", *flags]
        if pattern:
            command.append(f"-run={pattern}")
        return self._go(
            box, logs, [*command, *self.extra, *packages], timeout=timeout, cancelled=cancelled
        )

    def _go(
        self,
        box: Box,
        logs: Path,
        arguments: list[str],
        *,
        timeout: float = _FIRST_RUN_LIMIT,
        cancelled: Callable[[], bool] = never,
    ) -> Finished:
        return run(
            ["go", *arguments],
            cwd=self.directory(box),
            env=detached_environment(),
            timeout=timeout,
            memory=self.memory.limit,
            scratch=logs,
            cancelled=cancelled,
            kept_output=_ALL_OUTPUT,
        )


@dataclass
class _Outcome:
    action: str = ""
    seconds: float = 0.0
    output: str = ""


@dataclass
class _Run:
    tests: dict[tuple[str, str], _Outcome] = field(default_factory=dict)
    broken: dict[str, str] = field(default_factory=dict)
    """Packages that did not compile, with the compiler output."""
    log: str = ""


def _read_events(output: str) -> _Run:
    found = _Run()
    compiler: dict[str, str] = {}
    for line in output.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            found.log += line + "\n"
            continue
        text, action = event.get("Output", ""), event.get("Action")
        found.log += text
        if action == "build-output":
            name = event.get("ImportPath", "").partition(" ")[0]
            compiler[name] = compiler.get(name, "") + text
        package, test = event.get("Package"), event.get("Test")
        if package and "[build failed]" in text:
            found.broken[package] = ""
        if package and event.get("FailedBuild"):
            found.broken[package] = compiler.get(event["FailedBuild"].partition(" ")[0], "")
        if not package or not test:
            continue
        outcome = found.tests.setdefault((package, test.partition("/")[0]), _Outcome())
        outcome.output += text
        if action in ("pass", "fail", "skip") and "/" not in test:
            outcome.action, outcome.seconds = action, event.get("Elapsed") or 0.0
    return found


class _Blocks:
    """Translates cover profiles, which name blocks by line and column, to byte ranges."""

    def __init__(self, root: Path, packages: dict[str, Package], traced: set[str]) -> None:
        self._folders = {package.path: package.folder for package in packages.values()}
        self._traced = traced
        self._root = root
        self._blocks: dict[str, dict[tuple[int, int], int]] = {}
        """Per file, the byte ranges of its blocks with a number for each."""
        self._line_starts: dict[str, list[int]] = {}

    def read(self, profile: Path) -> dict[str, set[int]]:
        """Executed blocks per file."""
        executed: dict[str, set[int]] = {}
        if not profile.exists():
            return executed
        for line in profile.read_text(encoding="utf-8").splitlines():
            match = _BLOCK.match(line)
            if match is None:
                continue
            package, _, file = match.group(1).rpartition("/")
            folder = self._folders.get(package, "")
            path = file if folder == "." else f"{folder}/{file}"
            if path not in self._traced:
                continue
            *place, _statements, hits = (int(part) for part in match.groups()[1:])
            block = self._number(path, *place)
            if hits:
                executed.setdefault(path, set()).add(block)
        profile.unlink()
        return executed

    def _number(self, path: str, line: int, column: int, last_line: int, last_column: int) -> int:
        if path not in self._line_starts:
            source = (self._root / path).read_bytes()
            self._line_starts[path] = [0] + [i + 1 for i, byte in enumerate(source) if byte == 0x0A]
        starts, known = self._line_starts[path], self._blocks.setdefault(path, {})
        span = starts[line - 1] + column - 1, starts[last_line - 1] + last_column - 1
        return known.setdefault(span, len(known))

    def spots(self, path: str) -> set[int]:
        return set(self._blocks.get(path, {}).values())

    def code(self, path: str) -> dict[int, int]:
        """Lines with more on them than brackets and comments, and the block they are in."""
        found = {}
        lines = (self._root / path).read_bytes().split(b"\n") if path in self._blocks else []
        for number, line in enumerate(lines, 1):
            if re.match(rb"\s*(?!//)[^\s{}()\[\],;]", line):
                first = self._line_starts[path][number - 1] + len(line) - len(line.lstrip())
                block = self._around(path, first)
                if block is not None:
                    found[number] = block
        return found

    def finder(self, path: str) -> Callable[[Mutant], set[int]]:
        def find(mutant: Mutant) -> set[int]:
            block = self._around(path, mutant.start)
            return set() if block is None else {block}

        return find

    def _around(self, path: str, offset: int) -> int | None:
        around = [
            (end - start, number)
            for (start, end), number in self._blocks.get(path, {}).items()
            if start <= offset < end
        ]
        return min(around)[1] if around else None
