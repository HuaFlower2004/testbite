"""pytest and unittest, run with the project's own interpreter."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import uuid
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from testbite.model import Result, Status, TestInfo, UserError
from testbite.process import Finished, detached_environment, run
from testbite.runners.base import Baseline, Runner, Selection, Verdict, last_lines, never
from testbite.runners.witness import WitnessSearch
from testbite.workspace import Box

SUPPORT = Path(__file__).resolve().parent.parent / "support" / "python"

_FIRST_RUN_LIMIT = 3600.0
"""Seconds for one baseline run, before anything is known about the suite."""
_SLOWEST_START = 20.0
"""Seconds that importing the tests may always take, on top of three times the baseline."""


@dataclass(frozen=True)
class Interpreter:
    path: Path
    version: str
    pytest: str
    """Version of pytest, or "" when it is not installed there."""
    modules: tuple[str, ...]
    warm: bool
    """False when the installed packages have no bytecode yet, so that every start is slow."""


def find_interpreter(root: Path, workdir: str, chosen: str | None) -> Interpreter:
    """The interpreter that has the project's dependencies.

    testbite usually runs in an environment of its own (`uvx testbite`), so its interpreter is only
    the last resort.
    """
    if chosen:
        path = shutil.which(chosen)
        if path is None:
            raise UserError(f"There is no Python interpreter at {chosen}.")
        return _describe(Path(path))
    usable = []
    for candidate in _candidates(root / workdir, root):
        try:
            found = _describe(candidate)
        except UserError:
            continue
        if found.pytest:
            return found
        usable.append(found)
    if not usable:
        raise UserError("No Python interpreter found. Name one with --python.")
    return usable[0]


def _candidates(start: Path, root: Path) -> Iterable[Path]:
    folder = start.resolve()
    while True:
        for name in (".venv", "venv", "env"):
            if (folder / name / "pyvenv.cfg").is_file():
                yield _binary(folder / name)
        if folder in (root.resolve(), folder.parent):
            break
        folder = folder.parent
    for variable in ("VIRTUAL_ENV", "CONDA_PREFIX"):
        prefix = os.environ.get(variable)
        if prefix and Path(prefix).resolve() != Path(sys.prefix).resolve():
            yield _binary(Path(prefix))
    for name in ("python3", "python"):
        found = shutil.which(name, path=detached_environment().get("PATH"))
        if found:
            yield Path(found)
    yield Path(sys.executable)


def _binary(prefix: Path) -> Path:
    if sys.platform == "win32":
        inside = prefix / "Scripts" / "python.exe"
        return inside if inside.exists() else prefix / "python.exe"  # conda has no Scripts/python
    return prefix / "bin" / "python"


def _describe(path: Path) -> Interpreter:
    script = SUPPORT / "testbite_describe.py"
    try:
        done = subprocess.run(
            [str(path), str(script)],
            capture_output=True,
            timeout=60,
            env={**detached_environment(), "PYTHONDONTWRITEBYTECODE": "1"},
        )
        facts = json.loads(done.stdout)
    except (OSError, subprocess.TimeoutExpired, ValueError) as error:
        raise UserError(f"{path} does not run as a Python interpreter.") from error
    return Interpreter(
        path, facts["python"], facts["pytest"], tuple(facts["modules"]), facts["warm"]
    )


class PythonRunner(Runner):
    languages = ("python",)
    single_tests = True
    reorders = True

    def __init__(
        self, root: Path, workdir: str, extra: Sequence[str], interpreter: Interpreter
    ) -> None:
        super().__init__(root, workdir, extra)
        self.interpreter = interpreter
        self._files: dict[str, str] = {}
        self._limits: dict[str, float] = {}
        self._start = 0.0
        self._memory = 0
        self._witnesses = WitnessSearch(interpreter.path, SUPPORT / "testbite_probe.py")

    def describe(self) -> str:
        return f"{self.tool}, Python {self.interpreter.version} from {self._where()}"

    @property
    def tool(self) -> str:
        return f"pytest {self.interpreter.pytest}" if self.interpreter.pytest else "unittest"

    def _where(self) -> str:
        path = self.interpreter.path
        prefix = path.parent.parent if path.parent.name in ("bin", "Scripts") else path.parent
        return prefix.name if prefix.is_relative_to(self.root) else str(path)

    # Running

    def baseline(
        self,
        box: Box,
        logs: Path,
        traced: Iterable[str],
        *,
        first: Baseline | None = None,
        cancelled: Callable[[], bool] = never,
    ) -> Baseline:
        targets = {_normalize(box.root / path): path for path in traced}
        everything = None if first is None else [*first.tests]
        done, events = self._run(
            box,
            logs,
            {
                "trace": targets,
                "examples": self.probes and first is None,
                "tests": everything,
                "reaching": everything or [],
                "unproven": everything or [],
                "reverse": first is not None,
                "startup_limit": _FIRST_RUN_LIMIT,
                "default_limit": _FIRST_RUN_LIMIT,
            },
            timeout=_FIRST_RUN_LIMIT,
            cancelled=cancelled,
        )
        found = _read_baseline(events, done)
        if first is None and not found.problem:
            self._learn(found)
            self._witnesses.learn(events)
        return found

    def _learn(self, found: Baseline) -> None:
        in_tests = sum(test.duration for test in found.tests.values())
        self._start = max(0.0, found.seconds - in_tests)
        self._memory = max(2_000_000_000, 3 * found.memory) if found.memory else 0
        for name, test in found.tests.items():
            self._limits[name] = _limit(test.duration)
            self._files[name] = test.file

    def judge(
        self,
        box: Box,
        logs: Path,
        changed: str,
        selection: Selection,
        cancelled: Callable[[], bool] = never,
    ) -> Verdict:
        limits = {name: self._limits.get(name, _limit(0)) for name in selection.everything}
        startup = _SLOWEST_START + 3 * self._start
        done, events = self._run(
            box,
            logs,
            {
                "trace": {},
                "tests": list(selection.everything),
                "reaching": list(selection.reaching),
                "unproven": sorted(selection.unproven),
                "limits": limits,
                "startup_limit": startup,
                "default_limit": _limit(0),
            },
            # A second line of defence. The watchdog inside the process knows which test hangs.
            timeout=2 * startup + sum(limits.values()),
            memory=self._memory,
            cancelled=cancelled,
        )
        return _read_verdict(events, done, changed)

    def probe(
        self, box: Box, logs: Path, result: Result, cancelled: Callable[[], bool] = never
    ) -> Result:
        spec = {"original": str(self.root), "box": str(box.root), "trace": {}}
        spec_file = logs / f"{uuid.uuid4().hex[:12]}.json"
        environment = self._environment(box, spec_file)
        return self._witnesses.look(
            result, box, spec, spec_file, self.directory(box), environment, cancelled
        )

    def _run(
        self,
        box: Box,
        logs: Path,
        spec: Mapping,
        *,
        timeout: float,
        memory: int = 0,
        cancelled: Callable[[], bool],
    ) -> tuple[Finished, list[dict]]:
        name = uuid.uuid4().hex[:12]
        events, spec_file = logs / f"{name}.events", logs / f"{name}.json"
        complete = {
            "original": str(self.root),
            "box": str(box.root),
            "events": str(events),
            "test_files": sorted(self.test_files),
            "examples": False,
            "tests": None,
            "reaching": [],
            "unproven": [],
            "only": sorted(self.only),
            "limits": {},
            "reverse": False,
            **spec,
        }
        spec_file.write_text(json.dumps(complete), encoding="utf-8")
        done = run(
            self._command(box, complete["tests"]),
            cwd=self.directory(box),
            env=self._environment(box, spec_file),
            timeout=timeout,
            scratch=logs,
            memory=memory,
            cancelled=cancelled,
        )
        found = _read_events(events)
        for leftover in logs.glob(f"{name}*"):
            leftover.unlink(missing_ok=True)
        return done, found

    def _command(self, box: Box, tests: list[str] | None) -> list[str]:
        python = str(self.interpreter.path)
        if not self.interpreter.pytest:
            return [python, str(SUPPORT / "testbite_unittest.py"), self._test_folder(), *self.extra]
        command = [python, "-m", "pytest", "-p", "testbite_pytest", "-q", "--tb=short"]
        # Undo what a project's own configuration may ask for and what would get in the way here:
        # stopping early, running in parallel, measuring coverage, repeating and shuffling.
        command += ["--maxfail=0", "-o", "faulthandler_timeout=0", "-p", "no:randomly"]
        if "xdist" in self.interpreter.modules:
            command += ["-n", "0"]
        if "pytest_cov" in self.interpreter.modules:
            command += ["--no-cov"]
        if "pytest_rerunfailures" in self.interpreter.modules:
            command += ["--reruns", "0"]
        files = sorted(self.only)
        if tests is not None:  # collecting only the files involved is what makes a mutant fast
            files = list(dict.fromkeys(self._files[test] for test in tests))
        if not files or len(files) > 200 or not all((box.root / f).is_file() for f in files):
            return command + self.extra
        folder = self.directory(box)
        options = [a for a in self.extra if not (folder / a.partition("::")[0]).exists()]
        return command + options + [str(box.root / file) for file in files]

    def _test_folder(self) -> str:
        """Where discovery starts: unittest does not look into a `tests` folder without __init__."""
        folder = self.root / self.workdir
        for name in ("tests", "test"):
            if (folder / name).is_dir() and not (folder / name / "__init__.py").exists():
                return name
        return "."

    def _environment(self, box: Box, spec_file: Path) -> dict[str, str]:
        environment = detached_environment()
        folder = self.directory(box)
        sources = [folder / "src"] if _is_source_root(folder / "src") else []
        inherited = environment.get("PYTHONPATH", "")
        paths = [str(p) for p in (SUPPORT, *sources, folder)] + [inherited]
        environment["PYTHONPATH"] = os.pathsep.join(filter(None, paths))
        environment["TESTBITE_SPEC"] = str(spec_file)
        environment.pop("TESTBITE_TEST", None)
        environment.pop("PYTEST_ADDOPTS", None)
        # Never write bytecode next to the user's installed packages. When they have none at all,
        # collect it in the workspace, or every single run would compile pytest again.
        if self.interpreter.warm:
            environment["PYTHONDONTWRITEBYTECODE"] = "1"
        else:
            environment.pop("PYTHONDONTWRITEBYTECODE", None)
            environment["PYTHONPYCACHEPREFIX"] = str(spec_file.parent / "bytecode")
        return environment


def _limit(duration: float) -> float:
    """How long a test may take before it counts as hanging."""
    return 3 + 10 * duration


def _is_source_root(folder: Path) -> bool:
    return folder.is_dir() and not (folder / "__init__.py").exists()


def _normalize(path: Path) -> str:
    return os.path.normcase(os.path.realpath(path))


# Reading what the plugin wrote


def _read_events(path: Path) -> list[dict]:
    events = []
    if path.exists():
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                continue  # cut off when the process was killed
    # Subprocesses of the tests write their lines to files of their own.
    for extra in path.parent.glob(path.name + ".*.lines"):
        for line in extra.read_text(encoding="utf-8", errors="replace").splitlines():
            key, number, context = line.split("\t", 2)
            events.append({"e": "lines", "c": context, "f": {key: [int(number)]}})
    hang = Path(f"{path}.hang")
    if hang.exists() and hang.stat().st_size:
        events.append({"e": "hang"})
    return events


def _read_baseline(events: list[dict], done: Finished) -> Baseline:
    found = Baseline(seconds=done.seconds, memory=done.peak_memory, output=done.output)
    contexts: dict[str, dict[str, set[int]]] = {}
    calls: dict[str, dict[str, set[int]]] = {}
    shares: dict[str, list[str]] = {}
    places: dict[str, tuple[str, int]] = {}
    finished = False
    for event in events:
        match event["e"]:
            case "start":
                places[event["t"]] = event["f"], event["l"]
            case "end" if event["o"] == "passed":
                name = event["t"]
                file, line = places.get(name, ("", 0))
                found.tests[name] = TestInfo(name, file, event["d"], line)
            case "end" if event["o"] == "failed":
                found.failures[event["t"]] = event["m"]
            case "end":
                found.neutral += 1
            case "broken":
                found.failures[event["t"]] = event["m"]
            case "lines":
                lines = contexts.setdefault(event["c"], {})
                for path, numbers in event["f"].items():
                    lines.setdefault(path, set()).update(numbers)
            case "calls":
                called = calls.setdefault(event["c"], {})
                for path, starts in event["f"].items():
                    called.setdefault(path, set()).update(starts)
            case "shares":
                shares[event["t"]] = event["c"]
            case "known":
                found.known[event["f"]] = set(event["r"])
                found.code[event["f"]] = {line: line for line in event["s"]}
            case "strays":
                name, origin = next(iter(event["m"].items()))
                found.problem = (
                    f"The tests import `{name}` from {origin} and not from the isolated copy, "
                    f"so changes would not be seen."
                )
            case "done":
                finished = True
    found.imported = contexts.pop("", {})
    for name, test in found.tests.items():
        for context in (name, *shares.get(name, ())):
            for path, starts in calls.get(context, {}).items():
                test.calls[path] = (test.calls.get(path) or set()) | starts
            for path, numbers in contexts.get(context, {}).items():
                test.lines.setdefault(path, set()).update(numbers)
    if not found.problem and not found.failures:
        if not finished:
            found.problem = f"The test run did not finish:\n{last_lines(done.output)}"
        elif not found.tests:
            found.problem = "No tests were found."
    return found


def _read_verdict(events: list[dict], done: Finished, changed: str) -> Verdict:
    ran, failed, running, broken = [], [], "", ""
    finished = hung = False
    for event in events:
        match event["e"]:
            case "start":
                running = event["t"]
            case "end":
                running = ""
                if event["o"] != "skipped":
                    ran.append(event["t"])
                if event["o"] == "failed":
                    failed.append(event["t"])
            case "broken":
                broken = event["m"]
            case "hang":
                hung = True
            case "done":
                finished = True
    if broken:
        if "SyntaxError" in broken and changed.rpartition("/")[2] in broken:
            return Verdict(Status.INVALID, detail="syntax error")
        return Verdict(Status.CAUGHT, tuple(ran), tuple(failed), "the tests cannot be loaded")
    if hung or done.timed_out:
        ended = (running,) if running else ()
        return Verdict(Status.CAUGHT, (*ran, *ended), (*failed, *ended), "timeout")
    if not finished:
        ended = (running,) if running else ()
        return Verdict(Status.CAUGHT, (*ran, *ended), (*failed, *ended), "crash")
    status = Status.CAUGHT if failed else Status.SURVIVED
    return Verdict(status, tuple(ran), tuple(failed))
