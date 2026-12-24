"""Runs testbite, mutmut, cosmic-ray and fermut on the same file with the same tests.

The file is `timeparse.py` of pytimeparse 1.1.10 and the tests are the ones that its authors wrote.
Every tool gets a fresh copy of the project and its default settings, with at most four processes.

    uv run --with mutmut==3.10.0 --with cosmic-ray==8.9.0 --with fermut==0.10.0 \\
        python evidence/compare/compare.py

Writes `results.json` with every mutant of every tool, and prints the survivors. With the name of a
tool as an argument it only runs that one again.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from importlib.metadata import version
from pathlib import Path

from gaps import find_examples

HERE = Path(__file__).parent
MODULE = "pytimeparse/timeparse.py"
TESTS = "pytimeparse/tests"


def run(project: Path, tool: str, *arguments: str) -> str:
    program = shutil.which(tool, path=str(Path(sys.executable).parent)) or tool
    done = subprocess.run(
        [program, *arguments],
        cwd=project,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if "Traceback" in done.stderr:
        sys.exit(done.stderr)
    return done.stdout


def testbite(project: Path) -> list[dict]:
    options = ["--json", "-", "--python", sys.executable, "--workers", "4"]
    report = json.loads(run(project, "testbite", MODULE, *options))
    return [
        {
            "line": mutant["line"],
            "change": f"{' '.join(mutant['removed']).strip()} -> {' '.join(mutant['added'])}",
            "status": "killed" if mutant["status"] == "caught" else mutant["status"],
        }
        for suite in report["suites"]
        for mutant in suite["mutants"]
    ]


def mutmut(project: Path) -> list[dict]:
    (project / "setup.cfg").write_text(
        f"[mutmut]\nsource_paths=pytimeparse\nonly_mutate={MODULE}\n"
        f"pytest_add_cli_args_test_selection={TESTS}\n"
    )
    run(project, "mutmut", "run", "--max-children", "4")
    source, found = (project / MODULE).read_text(encoding="utf-8"), []
    for entry in run(project, "mutmut", "results", "--all", "true").splitlines():
        name, _, status = entry.strip().partition(": ")
        line, change = 0, name
        if status == "survived":  # a diff takes a second, and only survivors are compared
            function = re.search(r"\.x_(\w+)__mutmut_\d+$", name)[1]
            line, change = _first_change(run(project, "mutmut", "show", name))
            line += source[: source.index(f"def {function}(")].count("\n")
        found.append({"line": line, "change": change, "status": status})
    return found


def _first_change(diff: str) -> tuple[int, str]:
    """The number of the first line that differs, and what becomes of it."""
    line, removed = 0, ""
    for row in diff.splitlines():
        if header := re.match(r"@@ -(\d+)", row):
            line = int(header[1])
        elif line and row.startswith("-"):
            removed = row[1:].strip()
        elif line and row.startswith("+"):
            return line, f"{removed} -> {row[1:].strip()}"
        elif line:
            line += 1
    return 0, ""


def cosmic_ray(project: Path) -> list[dict]:
    command = f'"{Path(sys.executable).as_posix()}" -m pytest -x -q {TESTS}'
    (project / "cosmic-ray.toml").write_text(
        f"[cosmic-ray]\nmodule-path = '{MODULE}'\ntimeout = 20.0\nexcluded-modules = []\n"
        f"test-command = '{command}'\n[cosmic-ray.distributor]\nname = 'local'\n"
    )
    run(project, "cosmic-ray", "init", "cosmic-ray.toml", "session.sqlite")
    run(project, "cosmic-ray", "exec", "cosmic-ray.toml", "session.sqlite")
    found = []
    for line in run(project, "cosmic-ray", "dump", "session.sqlite").splitlines():
        item, result = json.loads(line)
        (mutation,) = item["mutations"]
        operator = mutation["operator_name"].removeprefix("core/")
        found.append(
            {
                "line": mutation["start_pos"][0],
                "change": f"{operator} at column {mutation['start_pos'][1]}",
                "status": result["test_outcome"],
            }
        )
    return found


def fermut(project: Path) -> list[dict]:
    options = ["--tests", TESTS, "--python", sys.executable, "--jobs", "4", "--json", "report.json"]
    run(project, "fermut", "run", MODULE, *options)
    report = json.loads((project / "report.json").read_text(encoding="utf-8"))
    return [
        {
            "line": outcome["mutant"]["line"],
            "change": f"{outcome['mutant']['original']} -> {outcome['mutant']['replacement']}",
            "status": outcome["status"],
        }
        for outcome in report["outcomes"]
    ]


def main() -> None:
    raw, tools = HERE / "results.json", (testbite, mutmut, cosmic_ray, fermut)
    results = json.loads(raw.read_text(encoding="utf-8")) if raw.exists() else {}
    for tool in [tool for tool in tools if tool.__name__ in sys.argv[1:]] or tools:
        with tempfile.TemporaryDirectory() as folder:
            project = Path(folder, "project")
            shutil.copytree(HERE / "project", project)
            started = time.monotonic()
            mutants = tool(project)
            seconds = round(time.monotonic() - started)
        mutants.sort(key=lambda mutant: (mutant["line"], mutant["change"]))
        name = tool.__name__.replace("_", "-")
        results[name] = {"version": version(name), "seconds": seconds, "mutants": mutants}
    find_examples(results)
    text = json.dumps(results, indent=1, ensure_ascii=False)
    raw.write_text(text + "\n", encoding="utf-8", newline="\n")
    show(results)


def show(results: dict) -> None:
    print("| Tool | Mutants | Statuses | Lines with survivors | Seconds |")
    print("| --- | --- | --- | --- | --- |")
    survivors: dict[int, dict[str, list[str]]] = defaultdict(dict)
    for name, result in results.items():
        statuses = Counter(mutant["status"] for mutant in result["mutants"])
        told = ", ".join(f"{count} {status}" for status, count in statuses.most_common())
        for mutant in result["mutants"]:
            if mutant["status"] == "survived":
                survivors[mutant["line"]].setdefault(name, []).append(mutant["change"])
        lines = sum(name in tools for tools in survivors.values())
        count = len(result["mutants"])
        print(f"| {name} {result['version']} | {count} | {told} | {lines} | {result['seconds']} |")
    for line, tools in sorted(survivors.items()):
        print(f"\nline {line}")
        for name, changes in tools.items():
            print(f"  {name}: {'; '.join(changes)}")


if __name__ == "__main__":
    main()
