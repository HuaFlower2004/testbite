"""How many teeth do tests have that a coding agent writes?

For every module in `evidence/modules` and every model there are four suites:

* plain: the model was asked for a test suite, and nothing else.
* careful: the request also says that the tests have to fail when somebody introduces a bug.
* again: the plain suite after the model was asked to improve it.
* report: the plain suite after the model was asked to improve it, with the report of testbite.

A suite is kept when it passes on the original code. Then its line coverage and its bite score are
measured. Everything is in `evidence/suites`, and finished steps are not repeated.

    uv run --with coverage python evidence/study.py --models haiku sonnet
    uv run python evidence/summarize.py

Asks through `claude -p`, which has to be installed and logged in, and stops at --most calls.
"""

from __future__ import annotations

import argparse
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from testbite.process import Finished, run

HERE = Path(__file__).parent
MODULES = HERE / "modules"
SUITES = HERE / "suites"
REPAIRS = 2
MEMORY = 2_000_000_000
"""For the tests of one suite. The first round had no limit until one suite filled 24 GB."""

SYSTEM = "You are an experienced Python developer. You answer with code only."
PLAIN = """\
Write a pytest test suite for the Python module below. It is imported as `{name}`. Use only pytest
and the standard library. Answer with the complete test file in one Python code block and nothing
else.

```python
{source}
```
"""
CAREFUL = """\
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
AGAIN = """\
Below are the Python module `{name}` and its test suite. A tool has made small wrong versions of the
module, and no test notices some of them. Improve the test suite. Answer with the complete new test
file in one Python code block and nothing else.

The module:

```python
{source}
```

The test suite:

```python
{tests}
```
"""
REPORT = (
    AGAIN
    + """
The report of the tool:

```
{report}
```
"""
)
FIRST = {"plain": PLAIN, "careful": CAREFUL}
SECOND = {"again": AGAIN, "report": REPORT}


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
    command = [shutil.which("claude") or "claude", "-p", "--model", model]
    command += ["--system-prompt", SYSTEM, "--tools", "", "--setting-sources", ""]
    command += ["--strict-mcp-config", "--no-session-persistence", "--disable-slash-commands"]
    command += ["--output-format", "json"]
    for _ in range(3):
        budget.check()
        started = time.monotonic()
        with tempfile.TemporaryDirectory() as empty:  # nothing to read, not even by accident
            done = subprocess.run(
                command, input=prompt, capture_output=True, text=True, encoding="utf-8", cwd=empty
            )
        answer = json.loads(done.stdout) if done.stdout.startswith("{") else {}
        text = "" if answer.get("is_error") else answer.get("result", "")
        budget.spend(
            {
                "purpose": purpose if text else f"{purpose} (no answer)",
                "model": sorted(answer.get("modelUsage", {})),
                "seconds": round(time.monotonic() - started),
                "output_tokens": answer.get("usage", {}).get("output_tokens"),
            }
        )
        if text:
            blocks = re.findall(r"```(?:python|py)?\n(.*?)```", text, re.DOTALL)
            return max(blocks, key=len) if blocks else text
        time.sleep(60)
    sys.exit(f"no answer for {purpose}")


class Suite:
    """The tests of one model for one module."""

    def __init__(self, model: str, module: Path) -> None:
        self.model, self.module, self.name = model, module, module.stem
        self.folder = SUITES / model / self.name
        self.folder.mkdir(parents=True, exist_ok=True)
        self.source = module.read_text(encoding="utf-8")

    def file(self, stage: str, suffix: str) -> Path:
        """.py has the tests, .failing.py those that never passed, .json what was measured, and
        .txt what testbite says about them to an agent."""
        return self.folder / f"{stage}{suffix}"

    def in_project(
        self, tests: str, command: list[str], timeout: float = 300, memory: int = MEMORY
    ) -> Finished:
        """Run a command in a folder that holds the module and these tests."""
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as logs:
            shutil.copy(self.module, folder)
            Path(folder, f"test_{self.name}.py").write_text(tests, encoding="utf-8", newline="\n")
            environment = {
                **os.environ,
                "PYTHONDONTWRITEBYTECODE": "1",
                "NO_COLOR": "1",
                "VIRTUAL_ENV": sys.prefix,
            }
            return run(
                command,
                cwd=Path(folder),
                env=environment,
                timeout=timeout,
                memory=memory,
                scratch=Path(logs),
            )

    def check(self, tests: str) -> tuple[bool, str]:
        """Whether the tests pass on the original code, and what pytest says about it."""
        command = [sys.executable, "-m", "pytest", "--tb=short"]
        done = self.in_project(tests, [*command, "-q"])
        if not done.stopped:
            return done.code == 0, done.output
        done = self.in_project(tests, [*command, "-v"])  # names the test that does not end
        limit = f"{MEMORY / 1e9:.0f} GB of memory" if done.stopped == "memory" else "5 minutes"
        print(f"{self.model} {self.name}: stopped after {limit}", flush=True)
        return False, f"{done.output}\n(stopped after {limit})"

    def write(self, budget: Budget, stage: str) -> None:
        """Ask for a suite, and up to two times for a repair when it fails on the original code."""
        known = {"name": self.name, "source": self.source}
        if stage in SECOND:
            if not self.file("plain", ".json").exists():
                return
            known["tests"] = self.file("plain", ".py").read_text(encoding="utf-8")
            known["report"] = self.file("plain", ".txt").read_text(encoding="utf-8")
        if self.file(stage, ".py").exists() or self.file(stage, ".failing.py").exists():
            return
        purpose = f"{self.model} {self.name} {stage}"
        tests = ask(budget, self.model, (FIRST | SECOND)[stage].format(**known), purpose)
        for attempt in range(REPAIRS + 1):
            passed, output = self.check(tests)
            if passed:
                self.file(stage, ".py").write_text(tests, encoding="utf-8", newline="\n")
                return
            if attempt < REPAIRS:
                print(f"{purpose}: does not pass, asking for a repair", flush=True)
                prompt = REPAIR.format(
                    name=self.name, source=self.source, tests=tests, output=output[-6000:]
                )
                tests = ask(budget, self.model, prompt, f"{purpose} repair")
        self.file(stage, ".failing.py").write_text(tests, encoding="utf-8", newline="\n")
        print(f"{purpose}: still fails after {REPAIRS} repairs", flush=True)

    def measure(self, stage: str) -> None:
        if self.file(stage, ".json").exists() or not self.file(stage, ".py").exists():
            return
        tests = self.file(stage, ".py").read_text(encoding="utf-8")
        script = (
            f"{sys.executable} -m coverage run --include={self.name}.py -m pytest -q && "
            f"{sys.executable} -m coverage json -q -o -"
        )
        covered = self.in_project(tests, _shell(script)).output
        coverage, _ = json.JSONDecoder().raw_decode(covered, covered.index('{"meta"'))
        details = self.folder / "details.json"
        command = [sys.executable, "-m", "testbite", f"{self.name}.py", "--agent", "--max", "0"]
        command += ["--workers", "2", "--json", str(details.resolve())]
        # testbite limits every run of the tests by itself, two of them at a time.
        for_agents = self.in_project(tests, command, timeout=1800, memory=3 * MEMORY).output
        report = json.loads(details.read_text(encoding="utf-8"))
        details.unlink()
        if not self.file(stage, ".txt").exists():  # what a model has seen stays as it was
            self.file(stage, ".txt").write_text(for_agents, encoding="utf-8", newline="\n")
        (suite,) = report["suites"]
        result = {
            "coverage": round(coverage["totals"]["percent_covered"], 1),
            "score": report["score"],
            "counts": report["counts"],
            # A crash can also mean that the machine was short of something. Then measure again.
            "ended": Counter(m["detail"] for m in suite["mutants"] if m["detail"]),
            "tests": suite["tests"],
            "toothless": [t["test"] for t in suite["tests_judged"] if t["toothless"]],
            "survivors": [_short(m) for m in suite["mutants"] if m["status"] == "survived"],
            "seconds": report["seconds"],
        }
        text = json.dumps(result, indent=1) + "\n"
        self.file(stage, ".json").write_text(text, newline="\n")
        print(
            f"{self.model} {self.name} {stage}: coverage {result['coverage']}%, "
            f"bite score {result['score']:.0%}",
            flush=True,
        )


def _short(mutant: dict) -> dict:
    kept = ("id", "line", "function", "operator", "removed", "added", "advice")
    found = {key: mutant[key] for key in kept}
    found["counterexample"] = "witness" in mutant
    found["may_be_equivalent"] = mutant.get("may_be_equivalent", False)
    return found


def _shell(script: str) -> list[str]:
    return ["cmd", "/d", "/c", script] if sys.platform == "win32" else ["sh", "-c", script]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    parser.add_argument("--models", nargs="+", default=["haiku", "sonnet"])
    parser.add_argument("--modules", nargs="*", help="only these, by name")
    parser.add_argument("--most", type=int, default=250, help="calls, over all runs together")
    options = parser.parse_args()
    SUITES.mkdir(exist_ok=True)
    budget = Budget(options.most)
    modules = [m for m in sorted(MODULES.glob("*.py")) if m.stem in (options.modules or [m.stem])]
    suites = [Suite(model, module) for module in modules for model in options.models]
    for stages in (["plain"], SECOND, ["careful"]):
        with ThreadPoolExecutor(2) as pool:
            steps = itertools.product(suites, stages)
            asked = [pool.submit(suite.write, budget, stage) for suite, stage in steps]
        for answer in asked:
            answer.result()  # raises what went wrong in the thread
        for suite, stage in itertools.product(suites, stages):
            suite.measure(stage)
    print(f"{len(budget.calls)} calls so far")


if __name__ == "__main__":
    main()
