"""How many teeth do tests have that a coding agent writes?

For every module in `evidence/modules` and every model: ask for a test suite, keep it when it passes
on the original code, measure line coverage and bite score, give the report of testbite back once,
and measure again. Everything is kept in `evidence/suites`, and finished steps are not repeated.

    uv run --with coverage python evidence/study.py --models haiku sonnet
    uv run python evidence/summarize.py

Asks through `claude -p`, which has to be installed and logged in, and stops at --most calls.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
MODULES = HERE / "modules"
SUITES = HERE / "suites"
REPAIRS = 2

SYSTEM = "You are an experienced Python developer. You answer with code only."
FIRST = """\
Write a pytest test suite for the Python module below. It is imported as `{name}`. The suite has to
protect the code: when somebody introduces a bug later, a test should fail. Use only pytest and the
standard library. Answer with the complete test file in one Python code block and nothing else.

```python
{source}
```
"""
REPAIR = """\
Some tests in this suite for the module `{name}` fail, although the module is correct. Fix the
tests. Answer with the complete test file in one Python code block and nothing else.

The module:

```python
{source}
```

The test suite:

```python
{tests}
```

The end of the pytest output:

```
{output}
```
"""
SECOND = """\
Below are the Python module `{name}`, its test suite, and a report about the suite. The report comes
from a tool that makes small wrong versions of the module and lists those that no test notices.
Improve the test suite. Answer with the complete new test file in one Python code block and nothing
else.

The module:

```python
{source}
```

The test suite:

```python
{tests}
```

The report:

```
{report}
```
"""


class Budget:
    """Counts every call, also over several runs of this script."""

    def __init__(self, most: int) -> None:
        self.most = most
        self.file = SUITES / "calls.json"
        self._lock = threading.Lock()
        self.calls = json.loads(self.file.read_text()) if self.file.exists() else []

    def spend(self, entry: dict) -> None:
        with self._lock:
            self.calls.append(entry)
            self.file.write_text(json.dumps(self.calls, indent=1) + "\n", newline="\n")

    def check(self) -> None:
        if len(self.calls) >= self.most:
            sys.exit(f"stopped after {len(self.calls)} calls")


def ask(budget: Budget, model: str, prompt: str, purpose: str) -> str:
    """The code block in the answer."""
    budget.check()
    command = [shutil.which("claude") or "claude", "-p", "--model", model]
    command += ["--system-prompt", SYSTEM, "--tools", "", "--setting-sources", ""]
    command += ["--strict-mcp-config", "--no-session-persistence", "--disable-slash-commands"]
    command += ["--output-format", "json"]
    started = time.monotonic()
    with tempfile.TemporaryDirectory() as empty:  # nothing to read, not even by accident
        done = subprocess.run(
            command, input=prompt, capture_output=True, text=True, encoding="utf-8", cwd=empty
        )
    answer = json.loads(done.stdout) if done.stdout.startswith("{") else {}
    budget.spend(
        {
            "purpose": purpose,
            "model": sorted(answer.get("modelUsage", {})),
            "seconds": round(time.monotonic() - started),
            "output_tokens": answer.get("usage", {}).get("output_tokens"),
        }
    )
    text = answer.get("result", "")
    blocks = re.findall(r"```(?:python|py)?\n(.*?)```", text, re.DOTALL)
    return max(blocks, key=len) if blocks else text


class Suite:
    """The tests of one model for one module, in both rounds."""

    def __init__(self, model: str, module: Path) -> None:
        self.model, self.module, self.name = model, module, module.stem
        self.folder = SUITES / model / self.name
        self.folder.mkdir(parents=True, exist_ok=True)
        self.source = module.read_text(encoding="utf-8")

    def tests(self, number: int) -> Path:
        return self.folder / f"round{number}.py"

    def result(self, number: int) -> Path:
        return self.folder / f"round{number}.json"

    def in_project(self, tests: str, command: list[str]) -> subprocess.CompletedProcess:
        """Run a command in a folder that holds the module and these tests."""
        with tempfile.TemporaryDirectory() as folder:
            shutil.copy(self.module, folder)
            Path(folder, f"test_{self.name}.py").write_text(tests, encoding="utf-8", newline="\n")
            environment = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "NO_COLOR": "1"}
            return subprocess.run(
                command,
                cwd=folder,
                env=environment,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=1800,
            )

    def write(self, budget: Budget, number: int) -> None:
        """Ask for a suite, and up to two times for a repair when it fails on the original code."""
        if self.tests(number).exists() or (number == 2 and not self.result(1).exists()):
            return
        if number == 1:
            prompt = FIRST.format(name=self.name, source=self.source)
        else:
            before = self.tests(1).read_text(encoding="utf-8")
            report = self.in_project(before, testbite(self.name, "--agent", "--max", "0")).stdout
            prompt = SECOND.format(name=self.name, source=self.source, tests=before, report=report)
        purpose = f"{self.model} {self.name} round {number}"
        tests = ask(budget, self.model, prompt, purpose)
        for attempt in range(REPAIRS + 1):
            checked = self.in_project(tests, [sys.executable, "-m", "pytest", "-q", "--tb=short"])
            if checked.returncode == 0:
                self.tests(number).write_text(tests, encoding="utf-8", newline="\n")
                return
            if attempt < REPAIRS:
                print(f"{purpose}: does not pass, asking for a repair", flush=True)
                output = checked.stdout[-6000:]
                prompt = REPAIR.format(
                    name=self.name, source=self.source, tests=tests, output=output
                )
                tests = ask(budget, self.model, prompt, f"{purpose} repair")
        rejected = self.folder / f"round{number}.failing.py"
        rejected.write_text(tests, encoding="utf-8", newline="\n")
        print(f"{purpose}: still fails after {REPAIRS} repairs", flush=True)

    def measure(self, number: int) -> None:
        if self.result(number).exists() or not self.tests(number).exists():
            return
        tests = self.tests(number).read_text(encoding="utf-8")
        script = (
            f"{sys.executable} -m coverage run --include={self.name}.py -m pytest -q && "
            f"{sys.executable} -m coverage json -q -o -"
        )
        covered = self.in_project(tests, _shell(script)).stdout
        coverage = json.loads(covered[covered.index('{"meta"') :])["totals"]
        report = json.loads(self.in_project(tests, testbite(self.name, "--json", "-")).stdout)
        (suite,) = report["suites"]
        result = {
            "coverage": round(coverage["percent_covered"], 1),
            "score": report["score"],
            "counts": report["counts"],
            "tests": suite["tests"],
            "toothless": [t["test"] for t in suite["tests_judged"] if t["toothless"]],
            "survivors": [_short(m) for m in suite["mutants"] if m["status"] == "survived"],
            "seconds": report["seconds"],
        }
        self.result(number).write_text(json.dumps(result, indent=1) + "\n", newline="\n")
        print(
            f"{self.model} {self.name} round {number}: coverage {result['coverage']}%, "
            f"bite score {result['score']:.0%}",
            flush=True,
        )


def _short(mutant: dict) -> dict:
    kept = ("id", "line", "function", "operator", "removed", "added", "advice")
    found = {key: mutant[key] for key in kept}
    found["may_be_equivalent"] = mutant.get("may_be_equivalent", False)
    return found


def _shell(script: str) -> list[str]:
    return ["cmd", "/d", "/c", script] if sys.platform == "win32" else ["sh", "-c", script]


def testbite(name: str, *options: str) -> list[str]:
    command = [sys.executable, "-m", "testbite", f"{name}.py", "--python", sys.executable]
    return [*command, *options]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    parser.add_argument("--models", nargs="+", default=["haiku", "sonnet"])
    parser.add_argument("--modules", nargs="*", help="only these, by name")
    parser.add_argument("--most", type=int, default=200, help="calls, over all runs together")
    options = parser.parse_args()
    SUITES.mkdir(exist_ok=True)
    budget = Budget(options.most)
    modules = [m for m in sorted(MODULES.glob("*.py")) if m.stem in (options.modules or [m.stem])]
    suites = [Suite(model, module) for module in modules for model in options.models]
    for number in (1, 2):
        with ThreadPoolExecutor(3) as pool:
            list(pool.map(lambda suite: suite.write(budget, number), suites))  # noqa: B023
        for suite in suites:
            suite.measure(number)
    print(f"{len(budget.calls)} calls so far")


if __name__ == "__main__":
    main()
