"""What `testbite init` writes, and the Stop hook of Claude Code."""

from __future__ import annotations

import io
import json
import re
import sys
from pathlib import Path

import pytest
from helpers import commit_all, write

from testbite import hook
from testbite.install import main as init


@pytest.fixture(autouse=True)
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "project"
    root.mkdir()
    monkeypatch.chdir(root)
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    return root


def test_the_skill_is_valid_and_complete(project: Path) -> None:
    assert init(["--claude"]) == 0
    text = (project / ".claude/skills/testbite/SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---\nname: testbite\ndescription: ")
    description = re.search(r"^description: (.*)$", text, re.MULTILINE)
    assert description is not None and len(description.group(1)) < 1536
    assert "{command}" not in text
    assert re.search(r"^allowed-tools: Bash\((uvx )?testbite \*\)$", text, re.MULTILINE)
    assert not (project / ".claude/settings.json").exists()


def test_a_second_run_changes_nothing(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    arguments = ["--claude", "--hook", "--agents"]
    init(arguments)
    before = {p: p.read_bytes() for p in project.rglob("*") if p.is_file()}
    assert len(before) == 3
    capsys.readouterr()
    assert init(arguments) == 0
    assert {p: p.read_bytes() for p in project.rglob("*") if p.is_file()} == before
    assert capsys.readouterr().out.count("unchanged") == 3


def test_an_edited_skill_is_not_overwritten(
    project: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write(project, {".claude/skills/testbite/SKILL.md": "mine\n"})
    assert init(["--claude"]) == 2
    assert "has been edited" in capsys.readouterr().err
    assert (project / ".claude/skills/testbite/SKILL.md").read_text() == "mine\n"


def test_the_hook_joins_existing_settings(project: Path) -> None:
    mine = {
        "model": "sonnet",
        "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "x"}]}]},
    }
    write(project, {".claude/settings.json": json.dumps(mine)})
    assert init(["--claude", "--hook"]) == 0
    settings = json.loads((project / ".claude/settings.json").read_text())
    assert settings["model"] == "sonnet"
    first, second = settings["hooks"]["Stop"]
    assert first == mine["hooks"]["Stop"][0]
    assert second["hooks"][0]["type"] == "command"
    assert second["hooks"][0]["command"].endswith("testbite hook")


def test_broken_settings_are_left_alone(project: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write(project, {".claude/settings.json": "{ // no\n}"})
    assert init(["--hook"]) == 2
    assert "not a valid settings file" in capsys.readouterr().err
    assert (project / ".claude/settings.json").read_text() == "{ // no\n}"


def test_agents_md_keeps_what_surrounds_the_section(project: Path) -> None:
    write(project, {"AGENTS.md": "# Mine\n\nBe nice.\n"})
    init(["--agents"])
    path = project / "AGENTS.md"
    text = path.read_text()
    assert text.startswith("# Mine\n\nBe nice.\n\n<!-- testbite:start -->\n## Tests\n")
    path.write_text(text.replace("Stop after three rounds.", "Old text.") + "\nMore of mine.\n")
    init(["--agents"])
    assert path.read_text() == text + "\nMore of mine.\n"


def test_without_a_choice_it_explains_itself(capsys: pytest.CaptureFixture[str]) -> None:
    assert init([]) == 2
    assert "--agents" in capsys.readouterr().out


# The hook


def stop(monkeypatch: pytest.MonkeyPatch, project: Path, **fields) -> dict:
    """The input that Claude Code sends, reduced to what a hook can rely on."""
    event = {
        "session_id": "abc123",
        "cwd": str(project),
        "hook_event_name": "Stop",
        "stop_hook_active": False,
        "last_assistant_message": "Done.",
        "background_tasks": [],
        **fields,
    }
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(event)))
    return event


@pytest.fixture
def gap(project: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A project with an uncommitted function whose test checks nothing."""
    write(project, {"README.md": "x\n", "pytest.ini": "[pytest]\n"})
    commit_all(project)
    write(
        project,
        {
            "app.py": "def double(n):\n    return n * 2\n",
            "test_app.py": "import app\n\ndef test_double():\n    app.double(4)\n",
        },
    )
    monkeypatch.setenv("VIRTUAL_ENV", sys.prefix)
    monkeypatch.setattr("testbite.runners.python._candidates", lambda *_: [Path(sys.executable)])
    return project


def test_the_hook_keeps_claude_going_once(
    gap: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    stop(monkeypatch, gap)
    assert hook.main([]) == 0
    answer = json.loads(capsys.readouterr().out)
    assert answer["decision"] == "block"
    assert "S1 app.py:2 in double: the computed value is not checked" in answer["reason"]
    assert "Change tests only" in answer["reason"]

    stop(monkeypatch, gap)  # Claude has decided to leave it, and says so
    assert hook.main([]) == 0
    assert capsys.readouterr().out == ""

    stop(monkeypatch, gap, session_id="another")
    hook.main([])
    assert json.loads(capsys.readouterr().out)["decision"] == "block"


@pytest.mark.parametrize(
    "fields", [{"stop_hook_active": True}, {"background_tasks": [{"id": "1", "status": "running"}]}]
)
def test_the_hook_does_not_interfere_twice_or_too_early(
    gap: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], fields: dict
) -> None:
    stop(monkeypatch, gap, **fields)
    assert hook.main([]) == 0
    assert capsys.readouterr().out == ""


def test_the_hook_is_silent_when_it_cannot_judge(
    gap: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    write(gap, {"test_app.py": "def test_red():\n    assert False\n"})
    stop(monkeypatch, gap)
    assert hook.main([]) == 0
    assert capsys.readouterr().out == ""

    monkeypatch.setattr(sys, "stdin", io.StringIO("not json"))
    assert hook.main([]) == 0
