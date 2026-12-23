"""The hard rule: whatever happens to testbite, the user's project stays as it was."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest
from helpers import commit_all, copy_project, snapshot

# Every run of this suite announces itself and then takes its time, so that it can be interrupted.
SLOW_TEST = """
import os, time
from pathlib import Path
from shop import line_total

def test_slowly():
    Path(os.environ["STARTED"], f"{os.getpid()}").touch()
    time.sleep(2)
    assert line_total(2, 3.0) == 6.0
    Path(os.environ["STARTED"], f"{os.getpid()}.finished").touch()
"""


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = copy_project("python-shop", tmp_path)
    (root / "tests/test_shop.py").write_text(SLOW_TEST)
    commit_all(root)
    (root / "shop.py").write_text((root / "shop.py").read_text() + "\nLAST = 1\n")
    return root


@pytest.fixture
def temp(tmp_path: Path) -> Path:
    path = tmp_path / "temp"
    path.mkdir()
    return path


def start(project: Path, temp: Path, **options) -> subprocess.Popen:
    (temp / "started").mkdir()
    environment = {
        **os.environ,
        **{name: str(temp) for name in ("TMPDIR", "TEMP", "TMP")},
        "STARTED": str(temp / "started"),
    }
    command = [sys.executable, "-m", "testbite", "shop.py", "--python", sys.executable]
    return subprocess.Popen(
        [*command, "--workers", "2"],
        cwd=project,
        env=environment,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        **options,
    )


def wait_for_mutants(temp: Path, process: subprocess.Popen) -> None:
    """Two baseline runs come first. The third process and those after it run mutants."""
    limit = time.monotonic() + 90
    while len(list((temp / "started").glob("*"))) < 6:
        assert process.poll() is None, process.communicate()[0]
        assert time.monotonic() < limit
        time.sleep(0.05)


def boxes(temp: Path) -> list[Path]:
    return list(temp.glob("testbite-*"))


def test_a_killed_run_leaves_the_project_alone(project: Path, temp: Path) -> None:
    before = snapshot(project)
    process = start(project, temp)
    wait_for_mutants(temp, process)
    process.kill()
    process.communicate()

    assert snapshot(project) == before
    (left,) = boxes(temp)
    mutated = [(p / project.name / "shop.py").read_bytes() for p in left.glob("[0-9]")]
    assert (project / "shop.py").read_bytes() not in mutated, "it was killed too early to matter"

    # The tests of the mutants died as well, instead of finishing in the background.
    finished = len(list((temp / "started").glob("*.finished")))
    time.sleep(3)
    if sys.platform == "win32":
        assert len(list((temp / "started").glob("*.finished"))) == finished

    # The next run cleans up. The lock file is aged because fresh ones are given time to settle.
    os.utime(left / "owner.lock", (0, 0))
    sweep = "from testbite.workspace import sweep; sweep()"
    environment = {**os.environ, **{name: str(temp) for name in ("TMPDIR", "TEMP", "TMP")}}
    subprocess.run([sys.executable, "-c", sweep], env=environment, check=True)
    assert boxes(temp) == []


def test_ctrl_c_reports_what_is_known_and_cleans_up(project: Path, temp: Path) -> None:
    before = snapshot(project)
    if sys.platform == "win32":
        process = start(project, temp, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    else:
        process = start(project, temp)
    wait_for_mutants(temp, process)
    process.send_signal(signal.CTRL_BREAK_EVENT if sys.platform == "win32" else signal.SIGINT)
    output, _ = process.communicate(timeout=30)

    assert process.returncode == 130, output
    assert "Interrupted" in output
    assert "Traceback" not in output
    assert boxes(temp) == []
    assert snapshot(project) == before
