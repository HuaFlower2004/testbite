"""Which survivors of `compare.py` could a test catch at all?

Applies every surviving change of every tool to `timeparse.py` again and calls the original and the
changed `timeparse()` with a few thousand texts. A change that never gives another answer may still
be visible in a private function, but no test of `timeparse()` is going to notice it.

`compare.py` does this at the end. To repeat it for the results that are there already:

    uv run python evidence/compare/gaps.py
"""

from __future__ import annotations

import itertools
import json
import re
from collections.abc import Callable, Iterator
from pathlib import Path

HERE = Path(__file__).parent
SOURCE = (HERE / "project" / "pytimeparse" / "timeparse.py").read_text(encoding="utf-8")

SIGNS = ("", "-", "+", "- ", "  - ")
UNITS = ("", "1w", "2d", "3h", "4m", "5s", "08s", "1.5s", "0.5s", "1.5m", "1.5h", "1.5d", "1.5w")
UNITS += ("1w 2d", "1w 2d 3h 4m 5s", "2 days, 3 hrs")
CLOCKS = ("", "1:24", ":24", ":08", "0:08", "1:24.5", "1:02:03", "1:02:03.5", "2-01:02:03")
CLOCKS += ("2:01:02:03", "1.2.3m", ".")
TEXTS = {
    f"{sign}{units}{blank}{clock}{end}"
    for sign, units, blank, clock, end in itertools.product(
        SIGNS, UNITS, ("", " "), CLOCKS, ("", " ")
    )
}
# Put together here, because `is` can tell such a text from the same one in the source.
MINUTES = "".join(["min", "utes"])
CALLS = [
    (text, options)
    for text in sorted(TEXTS, key=lambda text: (len(text), text))
    for options in ({}, {"granularity": MINUTES}, {"granularity": "hours"})
]

COSMIC_RAY = {
    "Eq_GtE": ("==", ">="),
    "Eq_LtE": ("==", "<="),
    "Eq_Is": ("==", "is"),
    "Is_IsNot": ("is", "is not"),
    "AndWithOr": ("and", "or"),
}


def versions(line: int, change: str) -> Iterator[str]:
    """The changed source. More than one when the text to replace is there several times."""
    start = [0, *(match.end() for match in re.finditer("\n", SOURCE))][line - 1]
    if match := re.fullmatch(r"(\w+) at column (\d+)", change):
        operator, column = match[1], int(match[2])
        names = (names for key, names in COSMIC_RAY.items() if operator.endswith(key))
        old, new = next(names, (r"\w+", "ZeroDivisionError"))  # ExceptionReplacer
        place = re.compile(old).match(SOURCE, start + column)
        assert place is not None, change
        yield SOURCE[: place.start()] + new + SOURCE[place.end() :]
        return
    parts = change.split(" -> ")  # an arrow of its own, as in `def f() -> int:`, is on both sides
    old, new = (" -> ".join(half) for half in (parts[: len(parts) // 2], parts[len(parts) // 2 :]))
    # The reports have shortened white space, and a name is not a part of a longer name.
    pattern = r"\s+".join(map(re.escape, old.split()))
    for place in re.compile(rf"(?<!\w){pattern}(?!\w)").finditer(SOURCE, start):
        if place.start() < SOURCE.find("\n", start):
            yield SOURCE[: place.start()] + new + SOURCE[place.end() :]


def load(source: str) -> Callable | None:
    names: dict = {"__name__": "timeparse"}
    try:
        exec(compile(source, "timeparse.py", "exec"), names)
    except SyntaxError:
        return None
    return names["timeparse"]


def answer(function: Callable, text: str, options: dict) -> str:
    try:
        return f"returns {function(text, **options)!r}"
    except Exception as error:
        return f"raises {type(error).__name__}"


def find_examples(results: dict) -> None:
    """Adds to every survivor a call that shows the difference, or None when there is none."""
    original = load(SOURCE)
    assert original is not None
    expected = [answer(original, *call) for call in CALLS]
    for result in results.values():
        seen: set[str] = set()
        for mutant in result["mutants"]:
            if mutant["status"] != "survived":
                continue
            candidates = versions(mutant["line"], mutant["change"])
            changed = next(source for source in candidates if source not in seen and load(source))
            seen.add(changed)
            mutant["example"] = _difference(load(changed), expected)


def _difference(function: Callable, expected: list[str]) -> str | None:
    for (text, options), before in zip(CALLS, expected, strict=True):
        after = answer(function, text, options)
        if after != before:
            shown = ", ".join([repr(text), *(f"{key}={value!r}" for key, value in options.items())])
            return f"`timeparse({shown})` {before}, with the change it {after}."
    return None


if __name__ == "__main__":
    file = HERE / "results.json"
    known = json.loads(file.read_text(encoding="utf-8"))
    find_examples(known)
    text = json.dumps(known, indent=1, ensure_ascii=False)
    file.write_text(text + "\n", encoding="utf-8", newline="\n")
    print(f"{len(TEXTS)} texts, {len(CALLS)} calls")
    for tool, result in known.items():
        survivors = [m for m in result["mutants"] if m["status"] == "survived"]
        lines = [m["line"] for m in survivors if m["example"]]
        print(f"{tool}: {len(lines)} of {len(survivors)} survivors, on lines {sorted(set(lines))}")
