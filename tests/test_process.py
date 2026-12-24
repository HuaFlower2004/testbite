"""Nothing that a mutant starts may outlive it."""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

from testbite.process import Cancelled, Finished, detached_environment, free_memory, run

# Starts a grandchild that appends to a file ten times a second, for as long as it lives.
HEARTBEAT = """
import subprocess, sys, time
beat = "import time\\nwhile True:\\n    open('beat', 'a').write('.')\\n    time.sleep(0.1)"
subprocess.Popen([sys.executable, "-c", beat])
while not __import__("os").path.exists("beat"):
    time.sleep(0.02)
"""


# Takes 5 MB a hundred times a second, up to 1.5 GB in case that nobody stops it.
HUNGRY = """
import time
data = []
for _ in range(300):
    data.append(b"x" * 5_000_000)
    time.sleep(0.01)
"""


def python(
    code: str, cwd: Path, timeout: float = 30, memory: int = 1_000_000_000, **options
) -> Finished:
    command = [sys.executable, "-c", textwrap.dedent(code)]
    limits = {"timeout": timeout, "memory": memory}
    return run(command, cwd=cwd, env=os.environ, scratch=cwd, **limits, **options)


def is_beating(folder: Path) -> bool:
    before = (folder / "beat").stat().st_size
    time.sleep(0.5)
    return (folder / "beat").stat().st_size > before


def test_output_and_exit_code(tmp_path: Path) -> None:
    code = """
        import sys
        sys.stdout.buffer.write('价格'.encode())
        sys.stdout.flush()
        sys.stderr.write('err')
        sys.exit(3)
    """
    done = python(code, tmp_path)
    assert done.code == 3
    assert "价格" in done.output
    assert "err" in done.output
    assert done.stopped == ""


def test_only_the_end_of_endless_output_is_kept(tmp_path: Path) -> None:
    done = python("print('start'); print('x' * 1_000_000); print('end')", tmp_path)
    assert done.output.endswith("end\n")
    assert len(done.output) <= 200_000


def test_a_timeout_kills_the_whole_tree(tmp_path: Path) -> None:
    done = python(HEARTBEAT + "time.sleep(60)", tmp_path, timeout=3)
    assert (done.code, done.stopped) == (None, "timeout")
    assert done.seconds < 10
    assert not is_beating(tmp_path)


def test_a_background_process_does_not_survive_a_normal_exit(tmp_path: Path) -> None:
    assert python(HEARTBEAT, tmp_path).code == 0
    assert not is_beating(tmp_path)


def test_cancelling_kills_the_tree(tmp_path: Path) -> None:
    started = lambda: (tmp_path / "beat").exists()  # noqa: E731
    with pytest.raises(Cancelled):
        python(HEARTBEAT + "time.sleep(60)", tmp_path, cancelled=started)
    assert not is_beating(tmp_path)


@pytest.mark.skipif(sys.platform != "win32", reason="job objects are a Windows feature")
def test_the_tree_dies_with_testbite_itself(tmp_path: Path) -> None:
    driver = f"""
        import os, sys
        from pathlib import Path
        from testbite.process import run
        run([sys.executable, "-c", {HEARTBEAT + "time.sleep(60)"!r}], cwd=Path("."),
            env=os.environ, timeout=60, memory=10**9, scratch=Path("."))
    """
    ours = subprocess.Popen([sys.executable, "-c", textwrap.dedent(driver)], cwd=tmp_path)
    while not (tmp_path / "beat").exists():
        time.sleep(0.05)
    ours.kill()
    ours.wait()
    assert not is_beating(tmp_path)


def test_a_command_that_takes_too_much_memory_is_stopped(tmp_path: Path) -> None:
    done = python(HUNGRY, tmp_path, memory=300_000_000)
    assert (done.code, done.stopped) == (None, "memory")
    assert 300_000_000 < done.peak_memory < 1_200_000_000


def test_the_memory_of_children_counts(tmp_path: Path) -> None:
    code = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {HUNGRY!r}])"
    assert python(code, tmp_path, memory=300_000_000).stopped == "memory"


def test_enough_memory_is_no_problem(tmp_path: Path) -> None:
    done = python("data = b'x' * 100_000_000; print(len(data))", tmp_path, memory=300_000_000)
    assert (done.code, done.stopped, done.output) == (0, "", "100000000\n")


@pytest.mark.skipif(sys.platform != "win32", reason="job objects are a Windows feature")
def test_a_huge_request_is_refused(tmp_path: Path) -> None:
    done = python("data = b'x' * 1_000_000_000; print('got it')", tmp_path, memory=300_000_000)
    assert "got it" not in done.output.splitlines()  # since 3.14 a traceback shows the code of -c
    # The peak includes what was refused, so testbite may stop the process before it can complain.
    assert done.stopped == "memory" or "MemoryError" in done.output


def test_the_free_memory_of_this_machine() -> None:
    assert 2**24 < free_memory() < 2**46


def test_a_missing_program_is_an_os_error(tmp_path: Path) -> None:
    with pytest.raises(OSError):
        run(
            ["no-such-program-xyz"],
            cwd=tmp_path,
            env=os.environ,
            timeout=5,
            memory=10**9,
            scratch=tmp_path,
        )


def test_the_environment_does_not_lead_git_back_to_the_user(monkeypatch) -> None:
    monkeypatch.setenv("GIT_DIR", "/home/user/project/.git")
    monkeypatch.setenv("KEPT", "1")
    environment = detached_environment()
    assert "GIT_DIR" not in environment
    assert environment["KEPT"] == "1"


def test_the_environment_does_not_lead_other_interpreters_to_ours(monkeypatch) -> None:
    monkeypatch.setenv("PYTHONHOME", sys.base_prefix)  # by uv, for our own interpreter
    assert "PYTHONHOME" not in detached_environment()
    monkeypatch.setenv("PYTHONHOME", str(Path(sys.base_prefix) / "other"))  # by the user
    assert "PYTHONHOME" in detached_environment()


def test_uvx_does_not_change_which_python_the_tests_get(monkeypatch, tmp_path: Path) -> None:
    cache = tmp_path / "archive-v0" / "abc"
    scripts = cache / ("Scripts" if sys.platform == "win32" else "bin")
    monkeypatch.setenv("PATH", os.pathsep.join([str(scripts), "theirs", "more"]))
    assert detached_environment()["PATH"].startswith(str(scripts))  # nothing to do with us
    monkeypatch.setattr(sys, "prefix", str(cache))
    assert detached_environment()["PATH"] == os.pathsep.join(["theirs", "more"])
