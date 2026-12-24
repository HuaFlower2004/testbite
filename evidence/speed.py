"""How long does testbite take for a commit of a real project?

Takes the three newest commits of click, ufo and cast that change a source file, leaving out merges,
commits that are about formatting or documentation only, and one whose own tests fail (as of
2026-12-21). For each of them it runs the tests of the project, and then `testbite --base HEAD~1`
with three workers.

    uv run python evidence/speed.py D:/somewhere/with/space

Clones and installs the projects into that folder, so it needs git, uv, Node.js, Go and the network.
Writes `speed.json`. With the name of a project after the folder it only measures that one again.
Run it on a machine that has nothing else to do.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from testbite.process import detached_environment

HERE = Path(__file__).parent
BIN = "Scripts" if sys.platform == "win32" else "bin"
LIMITS = {"VITEST_MIN_FORKS": "1", "VITEST_MAX_FORKS": "2"}
"""Vitest starts a process for every core otherwise, which was too much for the memory."""


@dataclass(frozen=True)
class Project:
    name: str
    language: str
    url: str
    commits: tuple[str, ...]
    setup: tuple[str, ...]
    test: str


PROJECTS = (
    Project(
        "click",
        "Python, pytest",
        "https://github.com/pallets/click",
        ("7a81527", "1ef22c0", "0ba0f95"),
        ("uv venv .venv", "uv pip install --python .venv -e . pytest"),
        f".venv/{BIN}/python -m pytest -q",
    ),
    Project(
        "ufo",
        "TypeScript, Vitest",
        "https://github.com/unjs/ufo",
        ("3c4b43d", "7959de5", "4d024df"),
        ("npx --yes pnpm@10.7.1 install --frozen-lockfile --ignore-scripts",),
        "npx vitest run",
    ),
    Project(
        "cast",
        "Go",
        "https://github.com/spf13/cast",
        ("6bbc2e0", "bced705", "fa4ea64"),
        ("go mod download",),
        "go test -count=1 ./...",
    ),
)


def run(command: str, folder: Path) -> tuple[str, float]:
    """Standard output and the time it took."""
    program, *arguments = command.split()
    local = folder / program
    program = str(local) if "/" in program else shutil.which(program) or program
    started = time.monotonic()
    done = subprocess.run(
        [program, *arguments],
        cwd=folder,
        env={**detached_environment(), **LIMITS},  # these projects bring a Python of their own
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if done.returncode:
        sys.exit(f"{command} failed in {folder}\n{done.stdout[-3000:]}\n{done.stderr[-3000:]}")
    return done.stdout, time.monotonic() - started


def prepare(project: Project, folder: Path) -> None:
    if folder.exists():
        return
    run(f"git clone --quiet {project.url} {folder.as_posix()}", folder.parent)
    run(f"git checkout --quiet {project.commits[0]}", folder)
    for command in project.setup:
        run(command, folder)


def measure(project: Project, commit: str, folder: Path) -> dict:
    run(f"git checkout --quiet {commit}", folder)
    _, plain = run(project.test, folder)
    command = (
        f"{Path(sys.executable).parent.as_posix()}/testbite --base HEAD~1 --workers 3 --json -"
    )
    report = json.loads(run(command, folder)[0])
    counts = report["counts"]
    (suite,) = report["suites"]
    return {
        "project": project.name,
        "language": project.language,
        "url": project.url,
        "commit": commit,
        "tests": suite["tests"],
        "plain_seconds": round(plain, 1),
        "changes": counts["caught"] + counts["survived"] + counts["unreached"],
        **{key: counts[key] for key in ("caught", "survived", "unreached")},
        "seconds": round(report["seconds"]),
    }


def main() -> None:
    root, chosen = Path(sys.argv[1]).resolve(), sys.argv[2:]
    root.mkdir(parents=True, exist_ok=True)
    file = HERE / "speed.json"
    rows = json.loads(file.read_text(encoding="utf-8"))["rows"] if file.exists() else []
    for project in [project for project in PROJECTS if project.name in chosen] or PROJECTS:
        folder = root / project.name
        prepare(project, folder)
        rows = [row for row in rows if row["project"] != project.name]
        for commit in project.commits:
            rows.append(measure(project, commit, folder))
            print(rows[-1], flush=True)
    order = [project.name for project in PROJECTS]
    rows.sort(key=lambda row: order.index(row["project"]))
    result = {"cpus": os.cpu_count(), "platform": sys.platform, "rows": rows}
    file.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
