"""The examples, the numbers and the links in the documentation have to be right."""

from __future__ import annotations

import re
from dataclasses import replace
from importlib import import_module
from pathlib import Path

import pytest

from testbite.dialects import dialect_for
from testbite.model import OPERATORS
from testbite.mutate import mutate

ROOT = Path(__file__).parent.parent
PAGE = (ROOT / "docs" / "mutations.md").read_text(encoding="utf-8")
ROW = re.compile(r"^\| (\w[^|]*) \| `(.+?)` \| `(.+?)` \|$", re.MULTILINE)
FRAMES = {
    "m.py": "def f(self, a, b, xs, name, item):\n    {}\n",
    "m.ts": "async function f(a, b, name) {{ {} }}\n",
    "m.go": "package p\nfunc f(s *T) (RESULT, error) {{ {} }}\n",
}


def rows() -> list[tuple[str, str, str, str]]:
    python, rest = PAGE.split("JavaScript and TypeScript have some more")
    script, go = rest.split("And so does Go")
    parts = {"m.py": python, "m.ts": script, "m.go": go}
    return [(name, *row) for name, text in parts.items() for row in ROW.findall(text)]


@pytest.mark.parametrize(("file", "change", "code", "becomes"), rows())
def test_example(file: str, change: str, code: str, becomes: str) -> None:
    def framed(line: str) -> bytes:
        line = line.replace(r"\|", "|")
        if line.startswith("except"):
            line = f"try: go()\n    {line}"
        result = "string" if "name" in code else "int"
        return FRAMES[file].format(line).replace("RESULT", result).encode()

    source, dialect = framed(code), dialect_for(file)
    assert dialect is not None
    changes = {
        # Compiled languages need scaffolding that neither the report nor this page shows.
        (
            OPERATORS[m.operator].title,
            replace(m, replacement=m.shown or m.replacement).apply(source),
        )
        for m in mutate(file, source, dialect)
    }
    assert (change, framed(becomes)) in changes


def test_every_kind_of_change_has_an_example() -> None:
    assert {change for _, change, _, _ in rows()} == {op.title for op in OPERATORS.values()}


def test_the_tables_show_the_results(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(ROOT / "evidence"))
    for path, text in import_module("summarize").render().items():
        assert path.read_text(encoding="utf-8") == text, "run evidence/summarize.py"


def test_links_inside_the_repository_lead_somewhere() -> None:
    pages = [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md"), *ROOT.glob("e*/**/*.md")]
    links = [
        (page, link)
        for page in pages
        for link in re.findall(r"\]\(([^)#]+)[^)]*\)", page.read_text(encoding="utf-8"))
        if not link.startswith("https:")
    ]
    assert len(links) > 10
    assert [(str(page), link) for page, link in links if not (page.parent / link).exists()] == []
