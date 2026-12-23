"""Telling a test that asserts nothing from one that does, in every language with test names."""

from __future__ import annotations

from textwrap import dedent

import pytest

from testbite.assertions import asserts_nothing
from testbite.model import TestInfo


def is_empty(file: str, source: str, line: int = 1) -> bool:
    return asserts_nothing(TestInfo("x", file, line=line), lambda _: source.encode())


@pytest.mark.parametrize(
    ("file", "source"),
    [
        ("test_a.py", "def test_x():\n    price(3)"),
        ("test_a.py", "@pytest.mark.parametrize('n', [1])\n@slow\ndef test_x(n):\n    f(n)"),
        ("a.test.ts", "it('runs', async () => {\n  await price(3);\n});"),
        ("a_test.go", "func TestX(t *testing.T) {\n\tPrice(3)\n}"),
    ],
)
def test_nothing_in_the_test_can_fail(file: str, source: str) -> None:
    assert is_empty(file, source)
    assert is_empty(file, f"{source}\n\n// somebody should assert something here\n")


@pytest.mark.parametrize(
    ("file", "source"),
    [
        ("test_a.py", "def test_x():\n    assert price(3) == 9"),
        ("test_a.py", "def test_x():\n    with pytest.raises(KeyError):\n        price(None)"),
        ("test_a.py", "def test_x():\n    check_price(3, 9)"),
        ("a.test.ts", "it('runs', () => {\n  expect(price(3)).toBe(9);\n});"),
        ("a_test.go", "func TestX(t *testing.T) {\n\tif Price(3) != 9 { t.Errorf() }\n}"),
        ("tests/a.rb", "def test_x\nend"),  # nobody knows
    ],
)
def test_something_in_the_test_may_fail(file: str, source: str) -> None:
    assert not is_empty(file, source)


def test_the_neighbours_of_a_test_do_not_count() -> None:
    source = dedent("""\
        class TestPrice:
            def test_first(self):
                price(3)

            def test_second(self):
                assert price(3) == 9
    """)
    assert is_empty("test_a.py", source, line=2)
    assert not is_empty("test_a.py", source, line=5)
    assert not is_empty("test_a.py", source, line=0)  # the runner did not say where it is
    assert not is_empty("test_a.py", source, line=99)
