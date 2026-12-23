"""Shared by the tests: small projects, runs of testbite on them, and shorter ways to ask."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from textwrap import dedent

from testbite.engine import Engine, Observer, Options, Report
from testbite.model import Mutant, Result, Status

PROJECTS = Path(__file__).parent / "projects"


def copy_project(name: str, target: Path) -> Path:
    root = target / name
    ignored = shutil.ignore_patterns("node_modules", "__pycache__", "target", ".pytest_cache")
    shutil.copytree(PROJECTS / name, root, ignore=ignored)
    return root


def write(root: Path, files: dict[str, str]) -> Path:
    """A small project, made on the spot. Texts may be indented like the code around them."""
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dedent(text).lstrip("\n"), encoding="utf-8", newline="\n")
    return root


def bite(root: Path, /, *paths: str, observer: Observer | None = None, **options) -> Report:
    options.setdefault("python", sys.executable)
    options.setdefault("workers", 2)
    options.setdefault("probe", False)
    return Engine(Options(start=root, paths=paths, **options), observer).run()


def mutant(name: str, *, line: int = 1, operator: str = "constant", function: str = "f") -> Mutant:
    """A change on one line of app.py, for tests that do not care what it does."""
    return Mutant(
        id=name,
        path="app.py",
        language="python",
        operator=operator,
        start=line,
        end=line + 1,
        replacement="x",
        line=line,
        end_line=line,
        function=function,
        import_time=False,
        catch="",
        statement=(line, line),
    )


def outcomes(report: Report, status: Status) -> set[str]:
    """Mutants with this status as `line operator`, which is how the tests name them."""
    return {f"{r.mutant.line} {r.mutant.operator}" for r in report.having(status)}


def verdicts(report: Report) -> dict[str, tuple[Status, tuple[str, ...]]]:
    return {r.mutant.id: (r.status, tuple(sorted(r.failed))) for r in report.results}


def silent(report: Report) -> set[str]:
    """Names of the tests that had all of their chances and never failed, however few there were."""
    quiet = [t.test for t in report.teeth if t.judged and t.reached and not t.caught]
    return {name.partition("::")[2] or name for name in quiet}


def find(report: Report, line: int, operator: str) -> Result:
    (found,) = [r for r in report.results if (r.mutant.line, r.mutant.operator) == (line, operator)]
    return found


def git(root: Path, *arguments: str) -> None:
    settings = ("user.name=t", "user.email=t@example.com", "init.defaultBranch=main")
    options = [part for setting in settings for part in ("-c", setting)]
    subprocess.run(["git", *options, *arguments], cwd=root, check=True, capture_output=True)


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
