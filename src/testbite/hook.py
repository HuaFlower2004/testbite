"""The Stop hook for Claude Code: a last look at the changed lines before Claude is done.

Claude Code starts it with a JSON object on stdin. Whatever goes wrong here must not get in the way
of the session, so the only reasons to speak up are changes that no test notices.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

_SHOWN = 5


def main(arguments: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="testbite hook", description=__doc__)
    parser.add_argument("--budget", default=90, type=int, metavar="SECONDS")
    options = parser.parse_args(arguments)
    try:
        event = json.load(sys.stdin)
    except ValueError:
        print("testbite hook: expected the JSON input of a Claude Code hook.", file=sys.stderr)
        return 0
    if event.get("stop_hook_active") or event.get("background_tasks"):
        return 0  # Claude has just worked on a report of ours, or will come back anyway
    reason = _review(Path(event.get("cwd") or "."), options.budget, event)
    if reason:
        print(json.dumps({"decision": "block", "reason": reason}))
    return 0


def _review(folder: Path, budget: float, event: dict) -> str:
    from testbite.engine import Engine, Options
    from testbite.model import Status, UserError
    from testbite.report.agent import render

    try:
        report = Engine(Options(start=folder, budget=budget)).run()
    except (UserError, OSError) as error:
        print(f"testbite hook: {error}", file=sys.stderr)  # nothing changed, or the tests are red
        return ""
    open_items = {r.mutant.id for r in report.having(Status.SURVIVED) if not r.swallowed}
    if not _remember_new(str(event.get("session_id", "")), open_items):
        return ""
    return render(report, limit=_SHOWN)


def _remember_new(session: str, items: set[str]) -> bool:
    """Whether any item has not been shown in this session. Claude may have left some on purpose."""
    name = hashlib.sha256(session.encode()).hexdigest()[:16]
    file = Path(tempfile.gettempdir()) / f"testbite-hook-{name}.json"
    try:
        known = set(json.loads(file.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        known = set()
    if items <= known:
        return False
    file.write_text(json.dumps(sorted(items | known)), encoding="utf-8")
    return True
