"""vitest, jest and node:test."""

from __future__ import annotations

import json
import re
import shlex
import shutil
import time
import uuid
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

from testbite import instrument
from testbite.dialects import dialect_for, parse
from testbite.model import Mutant, Status, TestInfo, UserError
from testbite.process import Finished, detached_environment, run
from testbite.runners.base import Baseline, Runner, Selection, Verdict, last_lines, never
from testbite.syntax import Place
from testbite.workspace import Box

SUPPORT = Path(__file__).resolve().parent.parent / "support" / "node"

_FIRST_RUN_LIMIT = 3600.0
_HOOKS = ".testbite"
"""Folder in the box for the hooks, so that they resolve the project's own test runner."""
_KEPT_OPTIONS = {
    *("--config", "-c", "--project", "--selectProjects", "--root", "-r", "--rootDir", "--dir"),
    *("--environment", "--env", "--globals", "--workspace", "--mode"),
}
_EXTENSIONS = (".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs")
_TYPE_ERROR = re.compile(r"\bTS\d{4,5}:|error TS\d{4,5}|Diagnostics:")


@dataclass
class Script:
    """The part of a package.json script that starts the tests."""

    tool: str
    node_options: list[str] = field(default_factory=list)
    options: list[str] = field(default_factory=list)
    patterns: list[str] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)


def node_runner(root: Path, workdir: str, extra: Sequence[str]) -> Runner:
    """The runner that the package, or the workspace around it, uses."""
    if shutil.which("node") is None:
        raise UserError("node is not on the PATH.")
    folder = PurePosixPath(workdir)
    for candidate in (folder, *folder.parents):
        manifest = root / candidate / "package.json"
        if not manifest.is_file():
            continue
        try:
            package = json.loads(manifest.read_text(encoding="utf-8"))
        except ValueError as error:
            raise UserError(f"{manifest} is not valid JSON.") from error
        script = _find_script(package)
        if script is not None:
            kind = {"vitest": VitestRunner, "jest": JestRunner, "node": NodeTestRunner}
            return kind[script.tool](root, candidate.as_posix(), extra, script)
    raise UserError(
        "No vitest, jest or `node --test` found in package.json. "
        'Name the test command yourself: --cmd "npm test".'
    )


def _find_script(package: dict) -> Script | None:
    scripts = package.get("scripts") or {}
    ordered = [scripts["test"]] if "test" in scripts else []
    ordered += [text for name, text in scripts.items() if name.startswith("test:")]
    for text in ordered:
        script = parse_script(text)
        if script is not None:
            return script
    installed = {**(package.get("devDependencies") or {}), **(package.get("dependencies") or {})}
    for tool in ("vitest", "jest"):
        if tool in installed:
            return Script(tool)
    return None


def parse_script(text: str) -> Script | None:
    """Find the test runner in a script such as `tsc && cross-env TZ=UTC vitest run -c a.ts`."""
    try:
        words = shlex.split(re.sub(r"(&&|\|\||;|\|)", r" \1 ", text), posix=True)
    except ValueError:
        return None
    segment: list[str] = []
    for word in [*words, ";"]:
        if word not in ("&&", "||", ";", "|"):
            segment.append(word)
            continue
        script = _parse_segment(segment)
        if script is not None:
            return script
        segment = []
    return None


def _parse_segment(words: list[str]) -> Script | None:
    env = {}
    wrappers = {"cross-env", "env", "npx", "exec", "pnpm", "yarn", "bunx", "dotenv", "--"}
    while words and (words[0] in wrappers or re.match(r"^\w+=", words[0])):
        name, given, value = words[0].partition("=")
        if given:
            env[name] = value
        words = words[1:]
    if not words:
        return None
    program, rest = PurePosixPath(words[0].replace("\\", "/")).name, words[1:]
    if program in ("vitest", "jest", "jest.js", "vitest.mjs"):
        options, patterns = _kept(rest)
        return Script(program.partition(".")[0], [], options, patterns, env)
    if program == "tsx" and "--test" in rest:
        program, rest = "node", ["--import", "tsx", *rest]
    if program != "node":
        return None
    for i, word in enumerate(rest):
        if word == "--test":
            after = rest[i + 1 :]
            tuning = [w for w in after if w.startswith("--") and "reporter" not in w]
            patterns = [w for w in after if not w.startswith("--")]
            return Script("node", rest[:i] + tuning, [], patterns, env)
        inner = _parse_segment(rest[i:]) if word.endswith((".js", ".mjs")) else None
        if inner is not None:  # node --experimental-vm-modules node_modules/jest/bin/jest.js
            inner.node_options, inner.env = rest[:i], env
            return inner
    return None


def _kept(words: list[str]) -> tuple[list[str], list[str]]:
    """The options that say where the tests are, without those that change how they are shown."""
    options, patterns, i = [], [], 0
    while i < len(words):
        word = words[i]
        if word.partition("=")[0] in _KEPT_OPTIONS:
            options.append(word)
            if "=" not in word and i + 1 < len(words):
                options.append(words[i + 1])
                i += 1
        elif not word.startswith("-") and word not in ("run", "watch", "dev"):
            patterns.append(word)
        i += 1
    return options, patterns


class NodeRunner(Runner):
    """What the three have in common: whole test files run, and hooks report single tests."""

    languages = ("javascript", "typescript")
    tool = ""
    entry = ""
    """Script of the test runner inside `node_modules`."""

    def __init__(self, root: Path, workdir: str, extra: Sequence[str], script: Script) -> None:
        super().__init__(root, workdir, extra)
        self.script = script
        self._files: dict[str, str] = {}
        self._durations: dict[str, float] = {}
        self._seconds = 0.0
        self._memory = 0
        self._hooked: dict[str, bytes] = {}
        """Test files with the import of the hooks, ready to be written to every box."""
        self._equipped: set[Path] = set()

    def describe(self) -> str:
        return f"{self.tool} {self._version()}".strip()

    def _version(self) -> str:
        manifest = self._find(self.root, f"node_modules/{self.tool}/package.json")
        return json.loads(manifest.read_text(encoding="utf-8"))["version"] if manifest else ""

    def _find(self, top: Path, name: str) -> Path | None:
        """Look for something in the package folder and in the folders around it."""
        folder = PurePosixPath(self.workdir)
        for candidate in (folder, *folder.parents):
            if (top / candidate / name).exists():
                return top / candidate / name
        return None

    def arguments(self, files: list[str], report: Path, *, bail: bool) -> list[str]:
        """Arguments of the test runner for these files, or for all of them."""
        raise NotImplementedError

    def headers(self) -> dict[str, str]:
        """The hook files to install, by name, with the runner specific part they start with."""
        raise NotImplementedError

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
        if first is None:
            done, _, results = self._run(box, logs, sorted(self.only), cancelled=cancelled)
            found = self._read_baseline(box, done, results)
            self._seconds, self._memory = found.seconds, max(4_000_000_000, 3 * found.memory)
            for name, test in found.tests.items():
                self._files[name] = test.file
                self._durations[name] = test.duration
            return found
        return self._instrumented_run(box, logs, list(traced), first, cancelled)

    def _instrumented_run(
        self,
        box: Box,
        logs: Path,
        traced: list[str],
        first: Baseline,
        cancelled: Callable[[], bool],
    ) -> Baseline:
        """The second run, with probes in the source files and hooks in the test files."""
        files = sorted({test.file for test in first.tests.values()})
        probes = {}
        for number, path in enumerate(traced):
            source, dialect = (box.root / path).read_bytes(), dialect_for(path)
            assert dialect is not None
            probes[path] = instrument.instrument(source, dialect, number)
        self._prepare_hooks(box, files)
        self._equip(box)
        for path, instrumented in probes.items():
            box.write(path, instrumented.source)
        done, events, results = self._run(box, logs, files, cancelled=cancelled)
        for path in probes:
            box.restore(path)
        found = self._read_baseline(box, done, results)
        if found.problem or found.failures:
            # Rather no line numbers than blaming the tests for what the probes did.
            self._hooked = {}
            for path in files:
                box.restore(path)
            done, _, results = self._run(box, logs, files, cancelled=cancelled)
            plain = self._read_baseline(box, done, results)
            plain.note = (
                "The tests fail when probes are added to the code, so testbite cannot tell which "
                "test runs which line."
            )
            return plain
        self._read_probes(found, events, traced, probes)
        self._find_calls(found)
        return found

    def _prepare_hooks(self, box: Box, files: list[str]) -> None:
        depth = "" if self.workdir == "." else self.workdir + "/"
        for path in files:
            source, dialect = (box.root / path).read_bytes(), dialect_for(path)
            if dialect is None:
                continue
            up = "../" * (len(PurePosixPath(path).parts) - 1) or "./"
            hooks = f"{up}{depth}{_HOOKS}/{self._hooks_for(path, source)}"
            self._hooked[path] = instrument.add_import(source, dialect, hooks)

    def _hooks_for(self, path: str, source: bytes) -> str:
        return next(iter(self.headers()))

    def _equip(self, box: Box) -> None:
        """Install the hooks in a box, once."""
        if box.root in self._equipped or not self._hooked:
            return
        folder = self.directory(box) / _HOOKS
        folder.mkdir(exist_ok=True)
        recorder = (SUPPORT / "recorder.js").read_text(encoding="utf-8")
        for name, header in self.headers().items():
            (folder / name).write_text(f"{header}\n{recorder}", encoding="utf-8")
        for path, source in self._hooked.items():
            box.write(path, source)
        self._equipped.add(box.root)

    # Mutants

    def judge(
        self,
        box: Box,
        logs: Path,
        changed: str,
        selection: Selection,
        cancelled: Callable[[], bool] = never,
    ) -> Verdict:
        self._equip(box)
        files = sorted({self._files[name] for name in selection.everything})
        longest = max((self._durations[n] for n in selection.everything), default=0.0)
        done, events, results = self._run(
            box,
            logs,
            files,
            bail=not selection.unproven,
            patience=5 + 10 * longest,
            cancelled=cancelled,
        )
        return self._read_verdict(box, done, events, results)

    # Running

    def _run(
        self,
        box: Box,
        logs: Path,
        files: list[str],
        *,
        bail: bool = False,
        patience: float = 0.0,
        cancelled: Callable[[], bool],
    ) -> tuple[Finished, list[dict], dict | None]:
        """Run test files, or everything. `patience` is how long a single test may stay silent."""
        name = uuid.uuid4().hex[:12]
        log, report = logs / f"{name}.events", logs / f"{name}.json"
        startup = 20 + 3 * self._seconds
        done = run(
            self._command(box, files, report, bail),
            cwd=self.directory(box),
            env=self._environment(box, log),
            timeout=2 * startup + 20 * self._seconds if patience else _FIRST_RUN_LIMIT,
            scratch=logs,
            memory=self._memory if patience else 0,
            cancelled=cancelled,
            stalled=_Silence(log, startup, patience) if patience and self._hooked else never,
        )
        events = _read_events(log)
        try:
            results = json.loads(report.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            results = None
        for leftover in logs.glob(f"{name}*"):
            leftover.unlink(missing_ok=True)
        return done, events, results

    def _command(self, box: Box, files: list[str], report: Path, bail: bool) -> list[str]:
        command = ["node", *self.script.node_options]
        if self.entry:
            entry = self._find(box.root, f"node_modules/{self.entry}")
            if entry is None:
                raise UserError(f"{self.tool} is not installed. Run your package manager first.")
            command.append(str(entry))
        folder = self.directory(box)
        inside = [(box.root / path).relative_to(folder).as_posix() for path in files]
        return [*command, *self.arguments(inside, report, bail=bail), *self.extra]

    def _environment(self, box: Box, log: Path) -> dict[str, str]:
        environment = {**detached_environment(), **self.script.env, "NO_COLOR": "1"}
        environment.pop("FORCE_COLOR", None)
        environment["TESTBITE_EVENTS"] = str(log)
        return environment

    # Reading results

    def _path(self, box: Box, name: str) -> str:
        """The project path of a file that the runner reports by its absolute path."""
        path = Path(name)
        try:
            return path.resolve().relative_to(box.root).as_posix()
        except ValueError:
            return path.as_posix()

    def _tests(self, box: Box, results: dict) -> Iterable[tuple[str, str, dict]]:
        for file in results["testResults"]:
            path = self._path(box, file["name"])
            for test in file["assertionResults"]:
                yield path, f"{path}::{test['fullName']}", test

    def _read_baseline(self, box: Box, done: Finished, results: dict | None) -> Baseline:
        found = Baseline(seconds=done.seconds, memory=done.peak_memory, output=done.output)
        if results is None:
            found.problem = f"The test run did not finish:\n{last_lines(done.output)}"
            return found
        for path, name, test in self._tests(box, results):
            if test["status"] == "passed":
                seconds = (test.get("duration") or 0) / 1000
                line = (test.get("location") or {}).get("line") or 0
                found.tests.setdefault(name, TestInfo(name, path, 0.0, line)).duration += seconds
            elif test["status"] == "failed":
                found.failures[name] = "\n".join(test.get("failureMessages") or [])[-2000:]
            else:
                found.neutral += 1
        for name in found.failures:
            found.tests.pop(name, None)
        for file in results["testResults"]:
            if file.get("status") == "failed" and not file["assertionResults"]:
                found.failures[self._path(box, file["name"])] = (file.get("message") or "")[-2000:]
        if not found.failures:
            if done.code:
                found.problem = f"An error outside of any test:\n{last_lines(done.output)}"
            elif not found.tests:
                found.problem = "No tests were found."
        return found

    def _read_probes(
        self,
        found: Baseline,
        events: list[dict],
        traced: list[str],
        probes: dict[str, instrument.Instrumented],
    ) -> None:
        by_file: dict[str, list[TestInfo]] = {}
        for test in found.tests.values():
            by_file.setdefault(test.file, []).append(test)
        for path, instrumented in probes.items():
            found.known[path] = set(range(len(instrumented.regions)))
            found.statements[path] = set(instrumented.statements)
            found.spots[path] = _spot_finder(instrumented)
            found.loaded_by[path] = set()
        names = {PurePosixPath(path).as_posix().lower(): path for path in by_file}
        for event in events:
            # Hooks report absolute paths, in the spelling that the test runner happens to use.
            file = event["f"].replace("\\", "/").lower()
            test_file = next((p for name, p in names.items() if file.endswith("/" + name)), "")
            hits: dict[str, set[int]] = {}
            for key in event.get("p", ()):
                number, _, probe = key.partition(":")
                hits.setdefault(traced[int(number)], set()).add(int(probe))
            for path, seen in hits.items():
                found.loaded_by[path].add(test_file)
                if event["e"] == "loaded":
                    found.imported.setdefault(path, set()).update(seen)
                    continue
                tests = by_file.get(test_file, [])
                if event["e"] == "end":
                    tests = [t for t in tests if t.id == f"{test_file}::{event['t']}"]
                for test in tests:
                    test.lines.setdefault(path, set()).update(seen)

    def _find_calls(self, found: Baseline) -> None:
        """Without a call stack: a test calls what its file imports and what it then executes."""
        imports: dict[str, set[str]] = {}
        for test in found.tests.values():
            if test.file not in imports:
                imports[test.file] = imported_files(self.root, test.file)
            executed = {path for path, seen in test.lines.items() if seen}
            test.calls = dict.fromkeys(imports[test.file] & executed)

    def _read_verdict(
        self, box: Box, done: Finished, events: list[dict], results: dict | None
    ) -> Verdict:
        if results is None:
            started, ended = [], []
            for event in events:
                name = f"{self._path(box, event['f'])}::{event.get('t')}"
                started += [name] if event["e"] == "start" else []
                ended += [name] if event["e"] == "end" else []
            hung = tuple(name for name in started if name not in ended)
            detail = "timeout" if done.timed_out else "crash"
            return Verdict(Status.CAUGHT, (*ended, *hung), hung, detail)
        ran, failed = {}, {}  # dictionaries, because they keep the order
        for _, name, test in self._tests(box, results):
            if test["status"] in ("passed", "failed"):
                ran[name] = True
            if test["status"] == "failed":
                failed[name] = True
        if failed:
            return Verdict(Status.CAUGHT, tuple(ran), tuple(failed))
        for file in results["testResults"]:
            if file.get("status") == "failed" and not file["assertionResults"]:
                if _TYPE_ERROR.search(file.get("message") or ""):
                    return Verdict(Status.INVALID, detail="type error")
                return Verdict(Status.CAUGHT, tuple(ran), (), "the tests cannot be loaded")
        if done.code:
            return Verdict(Status.CAUGHT, tuple(ran), (), "an error outside of any test")
        return Verdict(Status.SURVIVED, tuple(ran))


class VitestRunner(NodeRunner):
    tool = "vitest"
    entry = "vitest/vitest.mjs"

    def arguments(self, files: list[str], report: Path, *, bail: bool) -> list[str]:
        chosen = files or self.script.patterns
        return [
            "run",
            *self.script.options,
            "--reporter=json",
            f"--outputFile={report}",
            "--coverage.enabled=false",
            "--retry=0",
            *(["--includeTaskLocation"] if int(self._version().partition(".")[0]) >= 2 else []),
            *(["--bail=1"] if bail else []),
            *chosen,
        ]

    def headers(self) -> dict[str, str]:
        return {"hooks.mjs": (SUPPORT / "vitest.mjs").read_text(encoding="utf-8")}


class JestRunner(NodeRunner):
    tool = "jest"
    entry = "jest/bin/jest.js"

    def arguments(self, files: list[str], report: Path, *, bail: bool) -> list[str]:
        # A cache of our own: the default one would keep an entry per temporary copy forever.
        shared = ["--ci", "--coverage=false", "--watchAll=false"]
        shared += ["--json", f"--outputFile={report}", "--testLocationInResults"]
        shared += [f"--cacheDirectory={report.parent / 'jest'}", *self.script.options]
        if bail:
            shared.append("--bail")
        chosen = ["--runTestsByPath", *files] if files else self.script.patterns
        return [*shared, *chosen]

    def headers(self) -> dict[str, str]:
        return {"hooks.cjs": (SUPPORT / "jest.cjs").read_text(encoding="utf-8")}


class NodeTestRunner(NodeRunner):
    tool = "node:test"

    def _version(self) -> str:
        return ""

    def arguments(self, files: list[str], report: Path, *, bail: bool) -> list[str]:
        reporter = (SUPPORT / "reporter.mjs").as_uri()
        return [
            "--test",
            f"--test-reporter={reporter}",
            f"--test-reporter-destination={report}",
            *(files or self.script.patterns),
        ]

    def headers(self) -> dict[str, str]:
        return {
            f"hooks{suffix}": (SUPPORT / f"node{suffix}").read_text(encoding="utf-8")
            for suffix in (".mjs", ".cjs")
        }

    def _hooks_for(self, path: str, source: bytes) -> str:
        dialect = dialect_for(path)
        assert dialect is not None
        loads_modules = instrument.add_import(source, dialect, "").find(b'import "";') >= 0
        return "hooks.mjs" if loads_modules else "hooks.cjs"


class _Silence:
    """Notices a test that hangs: the hooks write to the log whenever a test starts or ends."""

    def __init__(self, log: Path, startup: float, patience: float) -> None:
        self._log = log
        self._startup = startup
        self._patience = patience
        self._size = 0
        self._changed = time.monotonic()

    def __call__(self) -> bool:
        size = sum(p.stat().st_size for p in self._log.parent.glob(self._log.name + ".*"))
        if size != self._size:
            self._size, self._changed = size, time.monotonic()
        limit = self._patience if self._size else self._startup
        return time.monotonic() - self._changed > limit


def _read_events(log: Path) -> list[dict]:
    events = []
    for part in sorted(log.parent.glob(log.name + ".*")):
        for line in part.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                events.append(json.loads(line))
            except ValueError:
                continue  # cut off when the process was killed
    return events


def _spot_finder(instrumented: instrument.Instrumented) -> Callable[[Mutant], set[int]]:
    def find(mutant: Mutant) -> set[int]:
        spot = instrumented.spot(mutant.start, mutant.end)
        return set() if spot is None else {spot}

    return find


def imported_files(root: Path, test: str) -> set[str]:
    """Source files that a test file imports, looking through files that only re-export."""
    found: set[str] = set()
    pending = [(test, name) for name in _specifiers(root / test)]
    while pending:
        importer, name = pending.pop()
        path = _resolve(root, importer, name)
        if path is None or path in found:
            continue
        found.add(path)
        dialect = dialect_for(path)
        if dialect is None:
            continue
        steps = Place(parse((root / path).read_bytes(), dialect).root_node).named()
        if all(step.type == "export_statement" and step.get("source") for step in steps):
            pending += [(path, name) for name in _specifiers(root / path)]
    return found


def _specifiers(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    return re.findall(r"""(?:from|import|require)\s*\(?\s*["']([^"'\n]+)["']""", text)


def _resolve(root: Path, importer: str, name: str) -> str | None:
    """The project file behind an import. Packages and unknown aliases are None."""
    if not name.startswith("."):
        for prefix, target in _aliases(root, importer):
            if name.startswith(prefix):
                return _with_extension(root, target / name[len(prefix) :])
        return None
    return _with_extension(root, (root / importer).parent / name)


def _with_extension(root: Path, path: Path) -> str | None:
    # TypeScript files import "./queue.js" and mean ./queue.ts.
    bare = path.with_suffix("") if path.suffix in (".js", ".mjs", ".cjs", ".jsx") else path
    options = [path, *(bare.with_name(bare.name + e) for e in _EXTENSIONS)]
    options += [path / f"index{extension}" for extension in _EXTENSIONS]
    for option in options:
        if option.is_file():
            try:
                return option.resolve().relative_to(root).as_posix()
            except ValueError:
                return None
    return None


def _aliases(root: Path, importer: str) -> list[tuple[str, Path]]:
    """`paths` of the closest tsconfig.json, such as "@/*" for "./src/*"."""
    for folder in (root / importer).parents:
        config = folder / "tsconfig.json"
        if config.is_file():
            text = re.sub(r"^\s*//.*$|/\*.*?\*/", "", config.read_text("utf-8"), flags=re.M)
            text = re.sub(r",(\s*[}\]])", r"\1", text)
            try:
                options = json.loads(text).get("compilerOptions") or {}
            except ValueError:
                return []
            base = folder / options.get("baseUrl", ".")
            return [
                (alias.rstrip("*"), base / targets[0].rstrip("*"))
                for alias, targets in (options.get("paths") or {}).items()
                if targets
            ]
        if folder == root:
            break
    return []
