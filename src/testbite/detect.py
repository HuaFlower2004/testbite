"""Finds out which test runner belongs to a source file."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path

from testbite import noise
from testbite.dialects import dialect_for
from testbite.model import UserError
from testbite.runners.base import Runner

_MANIFESTS = {
    "python": ("pyproject.toml", "setup.py", "setup.cfg", "pytest.ini", "tox.ini"),
    "javascript": ("package.json",),
    "typescript": ("package.json",),
    "go": ("go.mod",),
    "rust": ("Cargo.toml",),
    "java": ("pom.xml", "build.gradle", "build.gradle.kts"),
}


class Detector:
    """Maps files to runners. Files of the same package share one."""

    def __init__(
        self,
        root: Path,
        inventory: Iterable[str],
        *,
        command: str | None = None,
        python: str | None = None,
        extra: Sequence[str] = (),
    ) -> None:
        self.root = root
        self.command = command
        self.python = python
        self.extra = extra
        self._files = set(inventory)
        self._tests = [f for f in self._files if noise.is_test_file(f) and dialect_for(f)]
        self._runners: dict[tuple[str, str], Runner] = {}

    def runner_for(self, path: str) -> Runner:
        dialect = dialect_for(path)
        assert dialect is not None
        family = "javascript" if dialect.name == "typescript" else dialect.name
        key = ("command", ".") if self.command else (family, self._package_of(path, family))
        if key not in self._runners:
            self._runners[key] = self._create(*key)
        return self._runners[key]

    def _package_of(self, path: str, family: str) -> str:
        """The closest folder with a manifest and tests of its own, or the outermost manifest."""
        outermost = "."
        for folder in Path(path).parents:
            name = folder.as_posix()
            prefix = "" if name == "." else name + "/"
            if not any(prefix + manifest in self._files for manifest in _MANIFESTS[family]):
                continue
            outermost = name
            if family in ("go", "rust", "java") or any(t.startswith(prefix) for t in self._tests):
                return name
        return outermost

    def _create(self, family: str, folder: str) -> Runner:
        # Imported on demand: `testbite --help` should not pay for six languages.
        if family == "command":
            from testbite.runners.command import CommandRunner

            assert self.command is not None
            return CommandRunner(self.root, folder, self.extra, self.command)
        if family == "python":
            from testbite.runners.python import PythonRunner, find_interpreter

            interpreter = find_interpreter(self.root, folder, self.python)
            return PythonRunner(self.root, folder, self.extra, interpreter)
        if family == "javascript":
            from testbite.runners.node import node_runner

            return node_runner(self.root, folder, self.extra)
        if family == "go":
            from testbite.runners.golang import GoRunner

            return GoRunner(self.root, folder, self.extra)
        if family == "rust":
            from testbite.runners.rust import CargoRunner

            return CargoRunner(self.root, folder, self.extra)
        if family == "java":
            from testbite.runners.java import java_runner

            return java_runner(self.root, folder, self.extra)
        raise UserError(f"testbite cannot run {family} tests. Use --cmd.")
