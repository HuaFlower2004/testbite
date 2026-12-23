"""From changed lines of a test file to the tests that they belong to."""

from __future__ import annotations

from testbite.changed import changed_tests
from testbite.model import TestInfo

PYTHON = b"""\
import pytest

LIMIT = 3

@pytest.mark.parametrize("n", [1,
                               2])
def test_one(n):
    assert n < LIMIT


class TestGroup:
    @pytest.fixture
    def item(self):
        return 5

    def test_two(self, item):
        assert item

    def test_three(self):
        assert True
"""

SCRIPT = b"""\
import { it, describe } from "vitest";

describe("first", () => {
  const table = [1, 2];
  for (const n of table) {
    it(`works for ${n}`, () => {});
  }
});

describe("second", () => {
  const table = [3, 4];
  for (const n of table) {
    it(`works for ${n}`, () => {});
  }
});
"""


def touched(source: bytes, file: str, starts: dict[str, int], *lines: int) -> set[str]:
    tests = [TestInfo(name, file, line=line) for name, line in starts.items()]
    return changed_tests(tests, {file: set(lines) or None}, lambda _: source)


def python(*lines: int) -> set[str]:
    starts = {"one[1]": 5, "one[2]": 5, "two": 16, "three": 19}
    return touched(PYTHON, "test_a.py", starts, *lines)


def test_a_line_inside_of_a_test() -> None:
    assert python(8) == {"one[1]", "one[2]"}
    assert python(6) == {"one[1]", "one[2]"}  # in the decorator
    assert python(17) == {"two"}
    assert python(17, 20) == {"two", "three"}


def test_a_fixture_belongs_to_its_class() -> None:
    assert python(14) == {"two", "three"}


def test_a_line_outside_of_everything_only_counts_when_nothing_else_does() -> None:
    assert python(3) == {"one[1]", "one[2]", "two", "three"}
    assert python(3, 20) == {"three"}


def test_a_named_file_counts_as_a_whole() -> None:
    assert python() == {"one[1]", "one[2]", "two", "three"}


def test_a_table_of_inputs_belongs_to_its_block() -> None:
    starts = {"first 1": 6, "first 2": 6, "second 3": 13, "second 4": 13}
    assert touched(SCRIPT, "a.test.ts", starts, 11) == {"second 3", "second 4"}
    assert touched(SCRIPT, "a.test.ts", starts, 4) == {"first 1", "first 2"}


def test_without_line_numbers_every_test_counts() -> None:
    assert touched(PYTHON, "test_a.py", {"a": 0, "b": 0}, 8) == {"a", "b"}
