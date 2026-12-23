"""Running testbite on throwaway copies of the fixture projects."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from testbite.engine import Engine, Observer, Options, Report
from testbite.model import Result, Status

PROJECTS = Path(__file__).parent / "projects"


def copy_project(name: str, target: Path) -> Path:
    root = target / name
    ignored = shutil.ignore_patterns("node_modules", "__pycache__", "target", ".pytest_cache")
    shutil.copytree(PROJECTS / name, root, ignore=ignored)
    return root


def bite(root: Path, *paths: str, observer: Observer | None = None, **options) -> Report:
    options.setdefault("python", sys.executable)
    options.setdefault("workers", 2)
    options.setdefault("probe", False)
    return Engine(Options(start=root, paths=paths, **options), observer).run()


def outcomes(report: Report, status: Status) -> set[str]:
    """Mutants with this status as `line operator`, which is how the tests name them."""
    return {f"{r.mutant.line} {r.mutant.operator}" for r in report.having(status)}


def verdicts(report: Report) -> dict[str, tuple[Status, tuple[str, ...]]]:
    return {r.mutant.id: (r.status, tuple(sorted(r.failed))) for r in report.results}


def find(report: Report, line: int, operator: str) -> Result:
    (found,) = [r for r in report.results if (r.mutant.line, r.mutant.operator) == (line, operator)]
    return found


def git(root: Path, *arguments: str) -> None:
    identity = (
        "-c",
        "user.name=t",
        "-c",
        "user.email=t@example.com",
        "-c",
        "init.defaultBranch=main",
    )
    subprocess.run(["git", *identity, *arguments], cwd=root, check=True, capture_output=True)


def commit_all(root: Path, message: str = "change") -> None:
    if not (root / ".git").exists():
        git(root, "init")
    git(root, "add", "-A")
    git(root, "commit", "-m", message)


def snapshot(root: Path) -> dict[str, tuple[int, bytes | None]]:
    """Every path with its time stamp and content. Links are not followed."""
    seen: dict[str, tuple[int, bytes | None]] = {}
    for folder, folders, files in os.walk(root):
        for name in folders + files:
            path = Path(folder) / name
            content = path.read_bytes() if name in files else None
            seen[str(path.relative_to(root))] = (path.lstat().st_mtime_ns, content)
    return seen
