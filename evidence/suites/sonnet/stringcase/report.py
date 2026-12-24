"""Tests for the stringcase module.

These tests pin the current behaviour. Cases marked "Surprising" differ from
what the docstrings or function names suggest and are worth reviewing.

Two surviving mutants cannot be caught, because they do not change behaviour
(e65509 in pathcase, 89f7d0 in sentencecase). Each replaces an
`if not string: return string` shortcut with `if False:`. Without the shortcut,
an empty string still passes through the remaining re.sub, trimcase and
capitalcase calls and comes out as an empty string. test_empty_string already
checks that result, so no test was added for these two.
"""

import pytest

import stringcase


@pytest.mark.parametrize(
    "func",
    [
        stringcase.camelcase,
        stringcase.capitalcase,
        stringcase.constcase,
        stringcase.lowercase,
        stringcase.pascalcase,
        stringcase.pathcase,
        stringcase.backslashcase,
        stringcase.sentencecase,
        stringcase.snakecase,
        stringcase.spinalcase,
        stringcase.dotcase,
        stringcase.titlecase,
        stringcase.trimcase,
        stringcase.uppercase,
        stringcase.alphanumcase,
    ],
)
def test_empty_string(func):
    assert func("") == ""


@pytest.mark.parametrize(
    "func, value, expected",
    [
        (stringcase.camelcase, None, "none"),
        (stringcase.capitalcase, None, "None"),
        (stringcase.constcase, None, "NONE"),
        (stringcase.lowercase, True, "true"),
        (stringcase.pascalcase, None, "None"),
        (stringcase.pathcase, None, "none"),
        (stringcase.backslashcase, None, "none"),
        (stringcase.sentencecase, None, "None"),
        (stringcase.snakecase, 123, "123"),
        (stringcase.spinalcase, 1.5, "1_5".replace("_", "-")),
        (stringcase.dotcase, 123, "123"),
        (stringcase.titlecase, None, "None"),
        (stringcase.trimcase, 123, "123"),
        (stringcase.uppercase, None, "NONE"),
    ],
)
def test_non_string_input_is_converted(func, value, expected):
    assert func(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("foo", "foo"),
        ("Foo", "foo"),
        ("FooBar", "fooBar"),
        ("foo_bar", "fooBar"),
        ("foo_bar_baz", "fooBarBaz"),
        ("foo__bar", "foo_Bar"),
        ("Foo_Bar", "foo_Bar"),
        ("_foo", "_foo"),
        ("foo_1", "foo_1"),
        ("foo ", "foo "),
        # Surprising: a word character on each side of a space or
        # punctuation run is deleted together with the run.
        ("hello world", "hellorld"),
        ("foo-bar", "foar"),
        ("foo.bar", "foar"),
        ("a b", ""),
        ("a b c", " c"),
    ],
)
def test_camelcase(value, expected):
    assert stringcase.camelcase(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("hello", "Hello"),
        ("hELLO", "HELLO"),
        ("hello world", "Hello world"),
        (" hello", " hello"),
        ("1abc", "1abc"),
        ("a", "A"),
    ],
)
def test_capitalcase(value, expected):
    assert stringcase.capitalcase(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("fooBar", "FOO_BAR"),
        ("FooBar", "FOO_BAR"),
        ("foo bar-baz.qux", "FOO_BAR_BAZ_QUX"),
        ("ABC", "A_B_C"),
    ],
)
def test_constcase(value, expected):
    assert stringcase.constcase(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("HeLLo 123!", "hello 123!"),
        ("ÀÉ", "àé"),
    ],
)
def test_lowercase(value, expected):
    assert stringcase.lowercase(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("HeLLo 123!", "HELLO 123!"),
        ("àé", "ÀÉ"),
        ("ß", "SS"),
    ],
)
def test_uppercase(value, expected):
    assert stringcase.uppercase(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("foo", "Foo"),
        ("foo_bar", "FooBar"),
        ("fooBar", "FooBar"),
        # Surprising: inherited from camelcase.
        ("hello world", "Hellorld"),
    ],
)
def test_pascalcase(value, expected):
    assert stringcase.pascalcase(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("foo", "foo"),
        ("fooBar", "foo_bar"),
        ("FooBar", "foo_bar"),
        ("foo bar", "foo_bar"),
        ("foo-bar", "foo_bar"),
        ("foo.bar", "foo_bar"),
        ("foo\tbar\nbaz", "foo_bar_baz"),
        ("foo_bar", "foo_bar"),
        ("foo!bar", "foo!bar"),
        ("version2Beta", "version2_beta"),
        ("ABC", "a_b_c"),
        # Surprising: separators are not collapsed.
        ("foo  bar", "foo__bar"),
        ("Foo Bar", "foo__bar"),
    ],
)
def test_snakecase(value, expected):
    assert stringcase.snakecase(value) == expected


@pytest.mark.parametrize(
    "func, separator",
    [
        (stringcase.pathcase, "/"),
        (stringcase.backslashcase, "\\"),
        (stringcase.spinalcase, "-"),
        (stringcase.dotcase, "."),
    ],
)
@pytest.mark.parametrize(
    "value", ["fooBarBaz", "foo_bar_baz", "foo bar-baz", "foo.bar.baz"]
)
def test_separator_cases(func, separator, value):
    assert func(value) == separator.join(["foo", "bar", "baz"])


@pytest.mark.parametrize(
    "value, expected",
    [
        ("foo", "Foo"),
        ("fooBar", "Foo bar"),
        ("FooBar", "Foo bar"),
        ("foo_bar-baz.qux quux", "Foo bar baz qux quux"),
        ("  foo  ", "Foo"),
        ("   ", ""),
        # Surprising: a separator before a capital gives a double space.
        ("Foo Bar", "Foo  bar"),
    ],
)
def test_sentencecase(value, expected):
    assert stringcase.sentencecase(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("foo", "Foo"),
        ("foo_bar", "Foo Bar"),
        ("fooBar", "Foo Bar"),
        ("foo-bar.baz", "Foo Bar Baz"),
        # Surprising: a separator before a capital gives a double space.
        ("Foo Bar", "Foo  Bar"),
    ],
)
def test_titlecase(value, expected):
    assert stringcase.titlecase(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("  foo  ", "foo"),
        ("\t\nfoo bar\r\n", "foo bar"),
        ("   ", ""),
        ("foo", "foo"),
    ],
)
def test_trimcase(value, expected):
    assert stringcase.trimcase(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("abcXYZ019", "abcXYZ019"),
        ("a b-c.d!e", "abcde"),
        ("!@#$%", ""),
        # Surprising: underscores and non-ASCII letters are kept.
        ("foo_bar", "foo_bar"),
        ("café!", "café"),
    ],
)
def test_alphanumcase(value, expected):
    assert stringcase.alphanumcase(value) == expected


@pytest.mark.parametrize("value", [None, 123])
def test_alphanumcase_rejects_non_string(value):
    with pytest.raises(TypeError):
        stringcase.alphanumcase(value)
