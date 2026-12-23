"""Which tests does a diff touch? The syntax tree of the test file knows."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping

from testbite.dialects import dialect_for, parse
from testbite.model import TestInfo


def changed_tests(
    tests: Iterable[TestInfo],
    changed: Mapping[str, set[int] | None],
    read: Callable[[str], bytes],
) -> set[str]:
    """Names of the tests that the changed lines belong to.

    A line belongs to the test around it. When there is none, as for a fixture in a class or a table
    of inputs in a `describe` block, it belongs to all tests of that class or block.
    """
    by_file: dict[str, list[TestInfo]] = defaultdict(list)
    for test in tests:
        if test.file in changed:
            by_file[test.file].append(test)
    found = set()
    for file, group in by_file.items():
        lines, starts = changed[file], {test.line for test in group if test.line}
        hit = _starts_around(file, read(file), lines, starts) if lines else starts
        # A helper outside of everything can matter to any test, and some runners give no lines.
        found.update(test.id for test in group if not hit or test.line in hit)
    return found


def _starts_around(file: str, source: bytes, lines: set[int], starts: set[int]) -> set[int]:
    dialect = dialect_for(file)
    assert dialect is not None
    root, rows = parse(source, dialect).root_node, source.split(b"\n")
    hit: set[int] = set()
    for line in lines:
        if line > len(rows):
            continue
        place = line - 1, len(rows[line - 1]) - len(rows[line - 1].lstrip())
        node = root.descendant_for_point_range(place, place)
        while node is not None and node.parent is not None:
            first, last = node.start_point[0] + 1, node.end_point[0] + 1
            inside = {start for start in starts if first <= start <= last}
            if inside:
                hit |= inside
                break
            node = node.parent
    return hit
