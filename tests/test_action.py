"""The GitHub Action, with `gh` replaced by a script that writes down what it is asked to do."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from helpers import commit_all, write

ROOT = Path(__file__).parent.parent
SCRIPT = ROOT / "action" / "run.sh"
BASH = shutil.which("bash") or ""

pytestmark = pytest.mark.skipif(
    not BASH or "system32" in BASH.lower(), reason="needs bash, and the one of WSL does not count"
)


def test_the_definition_passes_on_what_the_script_reads() -> None:
    action = yaml.safe_load((ROOT / "action.yml").read_text(encoding="utf-8"))
    (step,) = [step for step in action["runs"]["steps"] if "run" in step]
    assert str(SCRIPT.relative_to(ROOT).as_posix()) in step["run"]
    given = {name for name in step["env"] if name.startswith("INPUT_")}
    assert given == set(re.findall(r"INPUT_\w+", SCRIPT.read_text(encoding="utf-8")))
    expressions = [value for name, value in step["env"].items() if name != "PULL_REQUEST"]
    used = {re.fullmatch(r"\$\{\{ inputs\.([\w-]+) \}\}", value)[1] for value in expressions}
    assert used == set(action["inputs"])


FAKE_GH = """\
#!/usr/bin/env bash
echo "$@" >> "$GH_LOG"
case "$*" in *--paginate*) echo "$GH_EXISTING" ;; esac
"""


@pytest.fixture
def action(tmp_path: Path):
    project = write(tmp_path / "project", {"app.py": "def f(a):\n    return a\n"})
    commit_all(project)
    write(project, {"app.py": "def f(a):\n    return a + 1\n"})
    write(project, {"test_app.py": "from app import f\n\ndef test_f():\n    f(1)\n"})
    write(tmp_path / "bin", {"gh": FAKE_GH})
    (tmp_path / "bin/gh").chmod(0o755)

    def run(existing: str = "", **inputs: str) -> tuple[int, str, str, str]:
        log, summary = tmp_path / "gh.log", tmp_path / "summary.md"
        for file in (log, summary):
            file.write_text("")
        environment = {
            **os.environ,
            "PATH": f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}",
            "TESTBITE": f"{Path(sys.executable).as_posix()} -m testbite",
            "GITHUB_REPOSITORY": "someone/project",
            "GITHUB_STEP_SUMMARY": str(summary),
            "PULL_REQUEST": "7",
            "GH_LOG": str(log),
            "GH_EXISTING": existing,
            "INPUT_COMMENT": "true",
            "INPUT_ARGUMENTS": f"--python '{Path(sys.executable).as_posix()}'",
            **inputs,
        }
        environment.pop("GITHUB_BASE_REF", None)
        done = subprocess.run(
            [BASH, SCRIPT.as_posix()],
            cwd=project,
            env=environment,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        return done.returncode, done.stdout + done.stderr, log.read_text(), summary.read_text()

    run.project = project
    return run


def test_the_first_push_creates_a_comment(action) -> None:
    status, output, calls, summary = action()
    assert status == 0, output
    assert "bite score 0%" in output
    assert summary.startswith("<!-- testbite -->\n")
    listing, creation = calls.splitlines()
    assert "issues/7/comments" in listing
    assert creation.startswith(
        "api --method POST repos/someone/project/issues/7/comments -F body=@"
    )


def test_later_pushes_update_it(action) -> None:
    _, _, calls, _ = action(existing="4711")
    assert "--method PATCH repos/someone/project/issues/comments/4711 " in calls
    assert "POST" not in calls


def test_a_low_score_can_fail_the_job(action) -> None:
    status, _, calls, _ = action(INPUT_FAIL_UNDER="50", INPUT_COMMENT="false")
    assert status == 1
    assert calls == ""


def test_a_change_without_code_passes(action) -> None:
    commit_all(action.project)
    status, output, calls, summary = action()
    assert status == 0, output
    assert (calls, summary) == ("", "")


def test_red_tests_fail_the_job(action) -> None:
    write(action.project, {"test_app.py": "def test_f():\n    assert False\n"})
    status, output, _, _ = action()
    assert status == 2
    assert "have to pass before the code is changed" in output
