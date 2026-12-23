"""`testbite init`: teaches coding agents to check their own tests."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from importlib.resources import files
from pathlib import Path

from testbite.model import UserError

_START, _END = "<!-- testbite:start -->", "<!-- testbite:end -->"
_HOOK_SECONDS = 180

_DESCRIPTION = """\
Teaches coding agents to check their own tests. Files are written to the current project, so that
they can be committed and shared."""


def main(arguments: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="testbite init",
        description=_DESCRIPTION,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--claude", action="store_true", help="add a skill for Claude Code: .claude/skills/testbite"
    )
    parser.add_argument(
        "--hook",
        action="store_true",
        help="with --claude: also check the changed lines whenever Claude is about to stop",
    )
    parser.add_argument(
        "--agents",
        action="store_true",
        help="add a section to AGENTS.md, which Codex, Cursor and others read",
    )
    options = parser.parse_args(arguments)
    if not (options.claude or options.agents or options.hook):
        parser.print_help()
        return 2
    root, command = Path.cwd(), own_command()
    try:
        if options.claude or options.hook:
            _write_skill(root / ".claude/skills/testbite/SKILL.md", command)
        if options.hook:
            _add_hook(root / ".claude/settings.json", command)
        if options.agents:
            _add_section(root / "AGENTS.md", command)
    except (UserError, OSError) as error:
        print(f"testbite: {error}", file=sys.stderr)
        return 2
    return 0


def own_command() -> str:
    """How to start testbite from any shell. `uvx` runs it from a cache that is not on the PATH."""
    runs_from_cache = "archive-v" in sys.prefix
    return "testbite" if shutil.which("testbite") and not runs_from_cache else "uvx testbite"


def _text(name: str, command: str) -> str:
    text = (files("testbite") / "assets" / name).read_text(encoding="utf-8")
    return text.replace("{command}", command)


def _write_skill(path: Path, command: str) -> None:
    text = _text("SKILL.md", command)
    before = _read(path)
    if before not in ("", text):
        raise UserError(f"{path} has been edited. Delete it first if you want the standard text.")
    _write(path, before, text)


def _add_section(path: Path, command: str) -> None:
    """Put our part between two markers, so that a second run replaces it and nothing else."""
    section = f"{_START}\n{_text('AGENTS.md', command)}{_END}\n"
    before = _read(path)
    head, start, rest = before.partition(_START)
    if start:
        _, end, tail = rest.partition(_END)
        if not end:
            raise UserError(f"{path} has a {_START} without {_END}. Repair or remove it first.")
        text = head + section + tail.removeprefix("\n")
    else:
        text = (before.rstrip("\n") + "\n\n" if before.strip() else "") + section
    _write(path, before, text)


def _add_hook(path: Path, command: str) -> None:
    before = _read(path)
    try:
        settings = json.loads(before or "{}")
        stop = settings.setdefault("hooks", {}).setdefault("Stop", [])
        known = [hook.get("command", "") for entry in stop for hook in entry.get("hooks", ())]
    except (ValueError, AttributeError, TypeError) as error:
        raise UserError(f"{path} is not a valid settings file, so it was left alone.") from error
    if not any("testbite hook" in text for text in known):
        hook = {"type": "command", "command": f"{command} hook", "timeout": _HOOK_SECONDS}
        stop.append({"hooks": [hook]})
        _write(path, before, json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
    else:
        print(f"unchanged  {_shown(path)}")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _write(path: Path, before: str, text: str) -> None:
    if text != before:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    word = "unchanged" if text == before else "updated  " if before else "created  "
    print(f"{word}  {_shown(path)}")


def _shown(path: Path) -> str:
    return path.relative_to(Path.cwd()).as_posix()
