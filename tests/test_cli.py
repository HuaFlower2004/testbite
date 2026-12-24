"""The command line as a user meets it: output, exit status, and errors in one sentence."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest
from helpers import commit_all, write

from testbite.cli import _bytes, _seconds, main
from testbite.engine import Options

FILES = {
    "app.py": """
        def double(n):
            return n * 2

        def triple(n):
            if n > 100:
                n = 0
            return n * 3
    """,
    "test_app.py": """
        from app import double, triple

        def test_double():
            assert double(4) == 8

        def test_triple():
            triple(4)
    """,
}


@pytest.fixture(scope="module")
def project(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = write(tmp_path_factory.mktemp("cli"), FILES)
    commit_all(root)
    return root


def run(project: Path, *arguments: str) -> subprocess.CompletedProcess:
    command = [sys.executable, "-m", "testbite", *arguments]
    return subprocess.run(command, cwd=project, capture_output=True, text=True, encoding="utf-8")


def test_a_run_from_start_to_finish(project: Path) -> None:
    done = run(project, "app.py", "--python", sys.executable)
    assert done.returncode == 0, done.stderr
    assert "SURVIVED  app.py:7  triple(): the computed value is not checked" in done.stdout
    assert (
        "test_triple already runs this call, but nothing asserts the outcome: triple(4) returns "
        "12," in " ".join(done.stdout.split())
    )
    assert "bite score 17%" in done.stdout  # only `n * 2` is caught, and 5 others are not
    assert (
        "test_app.py::test_triple  passed for all 4 mutants it ran, and has no assertion of its own"
        in done.stdout
    )


def test_reports_in_files_and_the_exit_status(project: Path, tmp_path: Path) -> None:
    files = tmp_path / "report.json", tmp_path / "report.md"
    done = run(
        project,
        *("app.py", "--python", sys.executable, "--agent", "--no-probe", "--fail-under", "60"),
        *("--json", str(files[0]), "--markdown", str(files[1])),
    )
    assert done.returncode == 1
    assert done.stdout.startswith("testbite: bite score 17% (1 caught, 4 survived, 1 not run")
    data = json.loads(files[0].read_text(encoding="utf-8"))
    assert data["counts"]["survived"] == 4
    assert "### testbite" in files[1].read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("options", "listed", "heading"),
    [
        (("--max", "0"), 4, "SURVIVED  "),
        (("--max", "0", "--agent"), 4, r"S\d app"),
        (("--max", "1", "--agent"), 1, r"S\d app"),
    ],
)
def test_how_many_survivors_to_show(
    project: Path, options: tuple[str, ...], listed: int, heading: str
) -> None:
    done = run(project, "app.py", "--python", sys.executable, "--no-probe", *options)
    assert len(re.findall(f"^{heading}", done.stdout, re.MULTILINE)) == listed


def test_json_on_stdout_is_nothing_but_json(project: Path) -> None:
    done = run(project, "app.py", "--python", sys.executable, "--json", "-")
    assert json.loads(done.stdout)["score"] == pytest.approx(1 / 6, abs=0.001)


def test_arguments_for_the_test_runner(project: Path) -> None:
    done = run(project, "app.py", "--python", sys.executable, "--json", "-", "--", "-k", "triple")
    (suite,) = json.loads(done.stdout)["suites"]
    assert suite["tests"] == 1


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["missing.py"], "testbite: missing.py does not exist."),
        ([], "testbite: No source lines changed compared with the last commit. Name a file"),
        (["app.py", "--python", "no-such-python"], "There is no Python interpreter at no-such-py"),
        (["app.py", "--budget", "soon"], "'soon' is not a duration such as 90s, 5m or 1h30m"),
        (["app.py", "--workers", "0"], "'0' is not a positive number"),
        (["app.py", "--memory", "4"], "'4' is not an amount of memory such as 500M or 4G"),
        (["app.py", "--root", "missing"], "testbite: --root missing is not a directory."),
        (["--base", "v9"], "testbite: git does not know v9."),
        (["--nonsense"], "unrecognized arguments: --nonsense"),
    ],
)
def test_mistakes_are_answered_in_one_sentence(
    project: Path, arguments: list[str], message: str
) -> None:
    done = run(project, *arguments)
    assert done.returncode == 2
    assert message in done.stderr
    assert "Traceback" not in done.stderr


def test_the_project_is_untouched_by_all_of_this(project: Path) -> None:
    done = subprocess.run(
        ["git", "status", "--porcelain", "--ignored"], cwd=project, capture_output=True, text=True
    )
    assert done.stdout == ""


@pytest.mark.parametrize(
    ("text", "seconds"), [("90", 90), ("90s", 90), ("5m", 300), ("5min", 300), ("1h30m", 5400)]
)
def test_durations(text: str, seconds: int) -> None:
    assert _seconds(text) == seconds


@pytest.mark.parametrize(
    ("text", "size"), [("500M", 5 * 10**8), ("4000MB", 4 * 10**9), ("1.5g", 15 * 10**8)]
)
def test_amounts_of_memory(text: str, size: int) -> None:
    assert _bytes(text) == size


def test_the_scope_can_be_repeated_in_a_shell() -> None:
    assert Options(start=Path()).scope_arguments == ""
    options = Options(start=Path(), paths=("my file.py",), base="v1", extra=("-k", "not slow"))
    assert options.scope_arguments == "'my file.py' --base v1 -- -k 'not slow'"
    assert Options(start=Path(), memory=4 * 10**9).scope_arguments == "--memory 4000M"


def test_help_is_quick_and_complete(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as leaving:
        main(["--help"])
    assert leaving.value.code == 0
    text = capsys.readouterr().out
    for option in ("--base", "--agent", "--tests", "--budget", "--cmd", "init --claude"):
        assert option in text


def test_help_does_not_load_what_it_does_not_need() -> None:
    code = "import sys; from testbite.cli import _parser; _parser(); print(*sys.modules)"
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    loaded = set(done.stdout.split())
    assert not {m for m in loaded if m.startswith("tree_sitter")}
    assert not loaded & {"testbite.engine", "asyncio", "subprocess", "concurrent.futures"}


def test_startup_time() -> None:
    """A generous limit that still notices a heavy import."""
    times = []
    for _ in range(3):
        started = time.perf_counter()
        subprocess.run([sys.executable, "-m", "testbite", "--version"], check=True)
        times.append(time.perf_counter() - started)
    assert min(times) < 2
