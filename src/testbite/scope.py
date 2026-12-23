"""Decides which code to break: changed lines, named files, or the code that changed tests call."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from testbite import noise
from testbite.dialects import dialect_for
from testbite.model import Mutant, UserError
from testbite.workspace import git

_HUNK = re.compile(r"^@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
_DEFAULT_BRANCHES = ("origin/HEAD", "origin/main", "origin/master", "main", "master")


@dataclass
class Scope:
    files: dict[str, set[int] | None] = field(default_factory=dict)
    """Source files to mutate, with the lines that count. None stands for the whole file."""
    tests: dict[str, set[int] | None] = field(default_factory=dict)
    """Test files that were changed or named, with the lines that changed or None for all."""
    judges_only: bool = False
    """True when the named test files are the only ones that get to judge."""
    follow_tests: bool = False
    """True when only tests changed, so the code to break is whatever those tests call."""
    title: str = ""
    """The scope in words, for the first lines of the report."""

    def holds(self, mutant: Mutant) -> bool:
        lines = self.files.get(mutant.path, set())
        if lines is None:
            return True
        return not lines.isdisjoint(range(mutant.line, mutant.end_line + 1))


def find_root(start: Path, chosen: str | None) -> Path:
    """The folder that gets copied: the repository, or the current folder outside of one."""
    if chosen:
        root = Path(chosen).resolve()
        if not root.is_dir():
            raise UserError(f"--root {chosen} is not a directory.")
        return root
    top = git(start, "rev-parse", "--show-toplevel")
    if top is None or git(start, "check-ignore", "-q", ".") is not None:
        return start.resolve()
    return Path(top.strip()).resolve()


def from_paths(root: Path, start: Path, paths: Iterable[str]) -> Scope:
    """Source files are broken, test files judge. Naming only tests asks what those tests notice."""
    scope = Scope()
    for given in paths:
        path = (start / given).resolve()
        if not path.exists():
            raise UserError(f"{given} does not exist.")
        if not path.is_relative_to(root):
            raise UserError(f"{given} is outside of {root}. Use --root to widen the project.")
        name = path.relative_to(root).as_posix()
        found = _files_below(root, name) if path.is_dir() else [name]
        if path.is_file() and dialect_for(name) is None:
            raise UserError(f"{given} is not in a language that testbite can change.")
        scope.tests.update((f, None) for f in found if noise.looks_like_test_module(f))
        named = path.is_file()
        scope.files.update((f, None) for f in found if _is_target(f) or (named and _is_source(f)))
    if not scope.files and not scope.tests:
        raise UserError("There is no source code in " + ", ".join(paths) + ".")
    scope.follow_tests = not scope.files
    scope.judges_only = bool(scope.tests) and any(_names_tests(start, p) for p in paths)
    shown = ", ".join(paths)
    scope.title = f"the code that {shown} calls" if scope.follow_tests else shown
    return scope


def _names_tests(start: Path, given: str) -> bool:
    """`testbite src/` may contain tests by accident, `testbite tests/test_a.py` means them."""
    path = start / given
    return noise.is_test_file(Path(given).as_posix() + ("/x" if path.is_dir() else ""))


def everything(root: Path, workdir: str) -> Scope:
    below = "" if workdir == "." else workdir
    scope = Scope({f: None for f in _files_below(root, below) if _is_target(f)})
    if not scope.files:
        raise UserError(f"There is no source code that testbite can change below {root}.")
    scope.title = f"all source code, {_count(len(scope.files), 'file')}"
    return scope


def from_git(root: Path, base: str | None) -> Scope:
    """Everything that differs from the merge base, committed or not."""
    if git(root, "rev-parse", "--git-dir") is None:
        raise UserError(
            "This is not a git repository, so there are no changed lines to look at. "
            "Name a file or folder, or use --all."
        )
    if git(root, "rev-parse", "--verify", "-q", "HEAD") is None:
        scope = _with_untracked(root, Scope())
        scope.title = "everything, because there is no commit yet"
        return _checked(scope, "There is no source code yet.")
    commit, name = _merge_base(root, base)
    scope = _with_untracked(root, _parse_diff(_diff(root, commit)))
    uncommitted = commit == _commit(root, "HEAD")
    against = "the last commit" if uncommitted and base is None else name
    lines = sum(len(numbers or ()) for numbers in scope.files.values())
    scope.follow_tests = not scope.files and bool(scope.tests)
    if scope.follow_tests:
        scope.title = f"the code that {_count(len(scope.tests), 'changed test file')} call"
        scope.title += "s" if len(scope.tests) == 1 else ""
    else:
        files = _count(len(scope.files), "file")
        scope.title = f"{_count(lines, 'changed line')} in {files}, compared with {against}"
    return _checked(scope, f"No source lines changed compared with {against}.")


def _checked(scope: Scope, message: str) -> Scope:
    if scope.files or scope.tests:
        return scope
    raise UserError(
        f"{message} Name a file or folder, compare with an older commit (--base HEAD~1), "
        "or use --all."
    )


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}" + ("" if number == 1 else "s")


def _commit(root: Path, reference: str) -> str | None:
    found = git(root, "rev-parse", "--verify", "-q", f"{reference}^{{commit}}")
    return found.strip() if found else None


def _merge_base(root: Path, base: str | None) -> tuple[str, str]:
    """(commit to compare with, name to show for it)."""
    head = _commit(root, "HEAD") or ""
    if base is not None:
        if _commit(root, base) is None:
            raise UserError(
                f"git does not know {base}. In CI, check out the full history (fetch-depth: 0)."
            )
        shared = git(root, "merge-base", base, "HEAD")
        return (shared.strip() if shared else _commit(root, base) or head), base
    for name in _DEFAULT_BRANCHES:
        if _commit(root, name) is None:
            continue
        shared = git(root, "merge-base", name, "HEAD")
        if shared:
            shown = (git(root, "rev-parse", "--abbrev-ref", name) or name).strip()
            return shared.strip(), shown
    return head, "HEAD"


def _diff(root: Path, commit: str) -> str:
    """What changed since a commit, in one format whatever the user configured for diff."""
    return (
        git(
            root,
            "diff",
            "--unified=0",
            "--no-color",
            "--no-ext-diff",
            "--find-renames",
            "--diff-filter=AMR",
            "--src-prefix=a/",
            "--dst-prefix=b/",
            "--relative",
            commit,
        )
        or ""
    )


def _parse_diff(diff: str) -> Scope:
    scope = Scope()
    path, number, inside = "", 0, 0
    for line in diff.split("\n"):
        is_test = noise.looks_like_test_module(path) and dialect_for(path) is not None
        if inside:  # an added line may look like a header, such as "+++ i" for "++ i"
            inside -= not line.startswith("\\")  # "\ No newline at end of file"
            if line.startswith("+"):
                if line[1:].strip():
                    _add_line(scope.tests if is_test else scope.files, path, number)
                number += 1
        elif line.startswith("+++ "):
            path = _unquoted(line[4:].rstrip("\t\r")).removeprefix("b/")
        elif hunk := _HUNK.match(line):
            removed, number, added = (int(n) if n else 1 for n in hunk.groups())
            inside = removed + added
            if is_test and not added:  # a test that has only lost its assertion has changed too
                _add_line(scope.tests, path, number)
    scope.files = {path: lines for path, lines in scope.files.items() if _is_target(path)}
    return scope


def _add_line(files: dict[str, set[int] | None], path: str, number: int) -> None:
    known = files.setdefault(path, set())
    assert known is not None
    known.add(number)


def _unquoted(path: str) -> str:
    """git puts names with quotes, tabs or newlines in double quotes, with C escapes."""
    if not path.startswith('"'):
        return path
    return path.strip('"').encode().decode("unicode_escape").encode("latin-1", "replace").decode()


def _with_untracked(root: Path, scope: Scope) -> Scope:
    new = git(root, "ls-files", "-z", "--others", "--exclude-standard") or ""
    if git(root, "rev-parse", "--verify", "-q", "HEAD") is None:
        new += git(root, "ls-files", "-z", "--cached") or ""
    for path in filter(None, new.split("\0")):
        if noise.looks_like_test_module(path) and dialect_for(path):
            scope.tests[path] = None
        elif _is_target(path) and (root / path).is_file():
            count = (root / path).read_bytes().count(b"\n") + 1
            scope.files[path] = set(range(1, count + 1))
    return scope


def _files_below(root: Path, folder: str) -> list[str]:
    from testbite.workspace import take_inventory

    prefix = "" if folder in ("", ".") else folder.rstrip("/") + "/"
    inventory = take_inventory(root)
    found = [f for f in inventory.files if f.startswith(prefix)]
    # An ignored folder that is named as such is meant, but nobody means `build` with `--all`.
    return sorted([f for f in found if f not in inventory.ignored] or found)


def _is_source(path: str) -> bool:
    return dialect_for(path) is not None and not noise.looks_like_test_module(path)


def _is_target(path: str) -> bool:
    return _is_source(path) and not noise.is_test_file(path) and not noise.is_config(path)
