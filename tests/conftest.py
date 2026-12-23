from __future__ import annotations

import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

# Projects that testbite is run on have tests of their own, which are not meant for this suite.
collect_ignore = ["projects", "samples"]

_PROJECTS = Path(__file__).parent / "projects"


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--run-node", action="store_true", help="also run what needs npm packages from the network"
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    tools = {"node": "node", "npm": "npm", "go": "go"}
    for item in items:
        for marker, program in tools.items():
            if item.get_closest_marker(marker) is None:
                continue
            if shutil.which(program) is None:
                item.add_marker(pytest.mark.skip(reason=f"{program} is not installed"))
            elif marker == "npm" and not config.getoption("--run-node"):
                item.add_marker(pytest.mark.skip(reason="needs --run-node"))


@pytest.fixture(scope="session")
def installed() -> Callable[[str], Path]:
    """A fixture project with its npm packages. They stay there, and git ignores them."""

    def install(name: str) -> Path:
        root = _PROJECTS / name
        if not (root / "node_modules").is_dir():
            npm = shutil.which("npm")
            assert npm is not None
            subprocess.run([npm, "ci", "--no-audit", "--no-fund"], cwd=root, check=True)
        return root

    return install
