"""Throwaway copies of the project, so that the working tree is only ever read.

Every worker gets a box: a copy of the project in the system temp directory. Installed dependencies
are linked instead of copied, one package at a time. `node_modules` itself is a real directory,
since Vite, Babel and others keep caches in it and a single link would send those writes home.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from testbite.model import UserError
from testbite.process import detached_environment

PREFIX = "testbite-"
_LOCK = "owner.lock"
_STARTING_UP = 10

_NEVER_COPIED = {
    *(".git", ".hg", ".svn", ".jj", "node_modules", ".venv", "venv", ".tox", ".nox", "target"),
    *("__pycache__", ".mypy_cache", ".pytest_cache", ".ruff_cache", ".hypothesis", ".cache"),
    *(".gradle", ".next", ".nuxt", ".turbo", ".parcel-cache", ".terraform", ".idea", "htmlcov"),
    *(".stryker-tmp", ".eggs", ".ipynb_checkpoints", "coverage"),
}
_PACKAGE_CACHES = {".cache", ".vite", ".vitest", ".vite-temp"}
_LARGE_FILE = 20_000_000
_IGNORED_DIRECTORY_LIMIT = 100_000_000
_PROJECT_LIMIT = 2_000_000_000


@dataclass
class Inventory:
    """What has to be in a copy for the tests to run."""

    files: list[str] = field(default_factory=list)
    ignored: set[str] = field(default_factory=set)
    """Those of the files that git ignores. Tests may need them, but nobody wrote them."""
    packages: list[str] = field(default_factory=list)
    """`node_modules` directories, relative to the root."""
    left_out: list[str] = field(default_factory=list)
    """Ignored files and directories that are too large to copy."""
    bytes: int = 0


def git(root: Path, *arguments: str, env: dict[str, str] | None = None) -> str | None:
    """Output of a git command that only reads, or None when it fails or git is not installed."""
    environment = {**(env or os.environ), "GIT_OPTIONAL_LOCKS": "0"}  # not even the index cache
    try:
        done = subprocess.run(
            ["git", "-c", "core.quotepath=off", *arguments],
            cwd=root,
            capture_output=True,
            timeout=120,
            env=environment,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.decode("utf-8", "surrogateescape") if done.returncode == 0 else None


def take_inventory(root: Path) -> Inventory:
    found = Inventory()
    tracked = _listed(root, "--cached")
    # Outside of git, or in a folder that a repository further up ignores.
    if tracked is None or git(root, "check-ignore", "-q", ".") is not None:
        _add_tree(found, root, "", limit=0)
        return found
    for name in tracked:
        path = root / name
        if path.is_dir() and not path.is_symlink():  # a submodule
            _add_tree(found, root, name + "/", limit=0)
        elif os.path.lexists(path):
            _add_file(found, root, name)
    for name in _listed(root, "--others", "--exclude-standard") or ():
        parts = Path(name).parts[:-1]
        skipped = [i for i, part in enumerate(parts) if part in _NEVER_COPIED]
        if not skipped:
            _add_file(found, root, name)
        elif parts[skipped[0]] == "node_modules":  # nobody added it to .gitignore
            found.packages.append("/".join(parts[: skipped[0] + 1]))
    found.packages = list(dict.fromkeys(found.packages))
    # Ignored files can matter: a generated _version.py, a compiled extension, a built package.
    written = len(found.files)
    for name in _listed(root, "--others", "--ignored", "--exclude-standard", "--directory") or ():
        if name.endswith("/"):
            _add_tree(found, root, name, limit=_IGNORED_DIRECTORY_LIMIT)
        elif os.lstat(root / name).st_size <= _LARGE_FILE:
            _add_file(found, root, name)
        else:
            found.left_out.append(name)
    found.ignored = set(found.files[written:])
    return found


def _listed(root: Path, *options: str) -> list[str] | None:
    output = git(root, "ls-files", "-z", *options)
    return None if output is None else list(dict.fromkeys(filter(None, output.split("\0"))))


def _add_file(found: Inventory, root: Path, name: str) -> None:
    found.files.append(name)
    found.bytes += os.lstat(root / name).st_size


def _add_tree(found: Inventory, root: Path, prefix: str, limit: int) -> None:
    """Add everything below `prefix` ("" or "dir/"), unless it turns out to exceed the limit."""
    part = Inventory()
    pending = [prefix]
    while pending:
        folder = pending.pop()
        base = Path(folder).name
        if folder and (base in _NEVER_COPIED or (root / folder / "pyvenv.cfg").exists()):
            if base == "node_modules":
                part.packages.append(folder.rstrip("/"))
            continue
        try:
            entries = sorted(os.scandir(root / folder), key=lambda e: e.name)
        except OSError:
            continue
        for entry in entries:
            name = folder + entry.name
            if entry.is_dir(follow_symlinks=False) and not _is_link(entry):
                pending.append(name + "/")
            else:
                _add_file(part, root, name)
        if limit and part.bytes > limit:
            found.left_out.append(prefix)
            return
    found.files += part.files
    found.packages += part.packages
    found.bytes += part.bytes


class Box:
    """One isolated copy of the project. Only this class writes source files."""

    def __init__(self, root: Path, original: Path) -> None:
        self.root = root
        self._original = original
        self._clock = 0

    def read(self, path: str) -> bytes:
        return (self.root / path).read_bytes()

    def write(self, path: str, data: bytes) -> None:
        """Replace a file and give it a time stamp that no build cache can mistake for an old one.

        Python compares whole seconds and the size, Cargo compares times: a change of equal length
        within the same second would otherwise run the code of the previous mutant.
        """
        target = self.root / path
        target.write_bytes(data)
        self._clock = max(self._clock + 1, int(time.time()))
        os.utime(target, (self._clock, self._clock))

    def restore(self, path: str) -> None:
        self.write(path, (self._original / path).read_bytes())


class Workspace:
    """Owns the temporary directory of one run and everything in it."""

    def __init__(self, project: Path, *, keep: bool = False) -> None:
        self.project = project
        self.keep = keep
        sweep()
        # Resolved: a symlinked or shortened temp path would not match what tracers report.
        self.base = Path(tempfile.mkdtemp(prefix=PREFIX)).resolve()
        self._owner = _lock(self.base / _LOCK)
        self._boxes: dict[int, Box] = {}
        try:
            self.inventory = take_inventory(project)
            self._check_size()
        except BaseException:
            self.close()
            raise

    def _check_size(self) -> None:
        need, free = self.inventory.bytes, shutil.disk_usage(self.base).free
        if need > _PROJECT_LIMIT:
            raise UserError(
                f"{self.project} holds {need / 1e9:.1f} GB, too much to copy for every worker. "
                f"Use --root to name the folder that the tests need."
            )
        if need > free * 0.9:
            raise UserError(
                f"A copy of the project needs {need / 1e6:.0f} MB and {self.base.parent} has "
                f"{free / 1e6:.0f} MB free. Point TMPDIR (TEMP on Windows) to another disk."
            )

    def box(self, index: int) -> Box:
        """The copy of one worker, created on first use."""
        if index not in self._boxes:
            self._boxes[index] = self._make(index)
        return self._boxes[index]

    def prepare(self, count: int) -> None:
        """Make boxes ahead of time, so that they all show the project at the same moment."""
        with ThreadPoolExecutor(max(1, count)) as pool:
            list(pool.map(self.box, range(count)))

    def _make(self, index: int) -> Box:
        # The folder keeps its name: some tools and tests depend on it.
        target = self.base / str(index) / (self.project.name or "project")
        target.mkdir(parents=True)
        # Never from a box that is in use: its files may be mutants at this moment.
        first = self._boxes.get(0)
        try:
            _copy_files(self.project, target, self.inventory.files, first.root if first else None)
            for packages in self.inventory.packages:
                _link_packages(self.project, target, packages)
            if (self.project / ".git").exists():
                # Gives tools that look for the repository root one to find, and keeps a test that
                # calls git from reaching a repository further up.
                git(target, "init", "-q", env=detached_environment())
        except OSError as error:
            raise UserError(f"Could not copy the project to {target}: {error}.") from error
        return Box(target, self.project)

    def folder(self, name: str) -> Path:
        """A directory for logs and other files that must not land in a box."""
        path = self.base / name
        path.mkdir(exist_ok=True)
        return path

    def close(self) -> None:
        os.close(self._owner)
        if not self.keep:
            remove_tree(self.base)


def _copy_files(source: Path, target: Path, files: list[str], sibling: Path | None) -> None:
    """Copy files. Large ones are shared with another box, and never with the user's project."""
    for folder in sorted({os.path.dirname(name) for name in files}):  # noqa: PTH120
        (target / folder).mkdir(parents=True, exist_ok=True)

    def copy(name: str) -> None:
        origin, copied = source / name, target / name
        if origin.is_symlink():
            _copy_symlink(origin, copied, source, target)
        elif sibling and origin.stat().st_size > _LARGE_FILE:
            os.link(sibling / name, copied)
        else:
            shutil.copy2(origin, copied)

    with ThreadPoolExecutor(8) as pool:
        for _ in pool.map(copy, files):
            pass


def _copy_symlink(origin: Path, copied: Path, source: Path, target: Path) -> None:
    pointer = origin.readlink()
    if pointer.is_absolute() and pointer.is_relative_to(source):
        pointer = target / pointer.relative_to(source)
    try:
        copied.symlink_to(pointer, target_is_directory=origin.is_dir())
    except OSError:  # Windows without the privilege to create symbolic links
        if origin.is_dir():
            shutil.copytree(origin, copied)
        elif origin.exists():
            shutil.copy2(origin, copied)


def _link_packages(project: Path, target: Path, packages: str) -> None:
    """Rebuild one `node_modules` as a real directory full of links."""
    source = project / packages
    for scope, entry in _package_entries(source):
        copied = target / packages / scope / entry.name
        copied.parent.mkdir(parents=True, exist_ok=True)
        if not entry.is_dir():
            if entry.is_file():
                shutil.copy2(entry.path, copied)
            continue
        real = Path(entry.path).resolve()
        if real.is_relative_to(project) and "node_modules" not in real.relative_to(project).parts:
            # A workspace package: it has to lead to the copy, or its mutants would never run.
            real = target / real.relative_to(project)
            real.mkdir(parents=True, exist_ok=True)
        link_directory(real, copied)


def _package_entries(source: Path) -> Iterator[tuple[str, os.DirEntry[str]]]:
    for entry in os.scandir(source):
        if entry.name in _PACKAGE_CACHES:
            continue
        if entry.name.startswith("@") and entry.is_dir() and not _is_link(entry):
            for scoped in os.scandir(entry.path):
                yield entry.name, scoped
        else:
            yield "", entry


def link_directory(target: Path, link: Path) -> None:
    """A symbolic link, or a junction on Windows, where symbolic links need a privilege."""
    if sys.platform == "win32":
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


def _is_link(entry: os.DirEntry[str]) -> bool:
    """True for symbolic links and for junctions, which `is_symlink` does not know about."""
    if entry.is_symlink():
        return True
    if sys.platform != "win32":
        return False
    attributes = entry.stat(follow_symlinks=False).st_file_attributes
    return bool(attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def remove_tree(root: Path) -> None:
    """Delete a directory without ever following a link out of it."""
    if not root.exists():
        return
    pending, folders = [str(root)], []
    while pending:
        folder = pending.pop()
        folders.append(folder)
        try:
            entries = list(os.scandir(folder))
        except OSError:
            continue
        for entry in entries:
            if _is_link(entry):
                _retry(_unlink, entry.path, is_link=True)
            elif entry.is_dir(follow_symlinks=False):
                pending.append(entry.path)
            else:
                _retry(os.unlink, entry.path)
    for folder in reversed(folders):
        _retry(os.rmdir, folder)


def _unlink(link: str) -> None:
    """Remove a link itself. A junction counts as a directory that is already empty."""
    if sys.platform == "win32" and os.path.isdir(link):  # noqa: PTH112
        os.rmdir(link)  # noqa: PTH106
    else:
        os.unlink(link)  # noqa: PTH108


def _retry(delete: Callable[[str], None], path: str, *, is_link: bool = False) -> None:
    """Windows keeps files locked for a moment after the process that used them was killed."""
    for pause in (0, 0.05, 0.2, 0.5, 1):
        time.sleep(pause)
        try:
            delete(path)
            return
        except FileNotFoundError:
            return
        except OSError:
            if not is_link:  # chmod would follow the link and change the user's file
                with contextlib.suppress(OSError):
                    os.chmod(path, stat.S_IRWXU)  # noqa: PTH101


def sweep() -> None:
    """Delete what earlier runs left behind when they were killed too hard to clean up."""
    for leftover in _leftovers():
        try:
            owner = _lock(leftover / _LOCK)
        except OSError:
            continue  # still running
        os.close(owner)
        remove_tree(leftover)


def _leftovers() -> list[Path]:
    """Directories with our lock file: the prefix alone could belong to somebody else."""
    found = []
    for folder in Path(tempfile.gettempdir()).glob(PREFIX + "*"):
        with contextlib.suppress(OSError):
            # A run that is just starting has created its lock file but may not hold the lock yet.
            if time.time() - (folder / _LOCK).stat().st_mtime > _STARTING_UP:
                found.append(folder)
    return found


def _lock(path: Path) -> int:
    """Take a lock that the operating system releases when this process dies, however it dies."""
    descriptor = os.open(path, os.O_RDWR | os.O_CREAT)
    try:
        if sys.platform == "win32":
            import msvcrt

            msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(descriptor)
        raise
    return descriptor
