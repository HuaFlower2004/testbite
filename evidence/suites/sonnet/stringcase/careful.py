import pytest

import stringcase

# Passing tests pin the current behaviour, including some surprising edge cases.
#
# Tests marked xfail(strict=True) describe KNOWN BUGS: the current code does not
# do what its docstring says. They are strict, so fixing a bug makes the test
# XPASS and fail the run. Remove the marker at that point.


def known_bug(reason):
    return pytest.mark.xfail(reason=reason, strict=True)


def check(function_name, value, expected):
    result = getattr(stringcase, function_name)(value)
    assert result == expected
    assert isinstance(result, str)


ALL_FUNCTIONS = [
    "alphanumcase",
    "backslashcase",
    "camelcase",
    "capitalcase",
    "constcase",
    "dotcase",
    "lowercase",
    "pascalcase",
    "pathcase",
    "sentencecase",
    "snakecase",
    "spinalcase",
    "titlecase",
    "trimcase",
    "uppercase",
]


@pytest.mark.parametrize("function_name", ALL_FUNCTIONS)
def test_empty_string(function_name):
    check(function_name, "", "")


@pytest.mark.parametrize(
    "function_name, value, expected",
    [
        ("backslashcase", 123, "123"),
        ("camelcase", 123, "123"),
        ("camelcase", None, "none"),
        ("capitalcase", 123, "123"),
        ("capitalcase", None, "None"),
        ("constcase", None, "NONE"),
        ("dotcase", 123, "123"),
        ("lowercase", None, "none"),
        ("pascalcase", None, "None"),
        ("pathcase", 123, "123"),
        ("sentencecase", None, "None"),
        ("snakecase", None, "none"),
        ("spinalcase", 123, "123"),
        ("titlecase", None, "None"),
        ("trimcase", 123, "123"),
        ("uppercase", None, "NONE"),
    ],
)
def test_non_string_input_is_converted(function_name, value, expected):
    check(function_name, value, expected)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("foo", "foo"),
        ("Foo", "foo"),
        ("FOO", "fOO"),
        ("fooBar", "fooBar"),
        ("FooBar", "fooBar"),
        ("foo_bar", "fooBar"),
        ("Foo_bar_baz", "fooBarBaz"),
        ("foo_Bar", "foo_Bar"),
        ("foo__bar", "foo_Bar"),
        ("foo_1", "foo_1"),
        ("_foo_bar", "_fooBar"),
        ("--foo", "-Foo"),
        ("..foo", ".Foo"),
        ("  foo", " Foo"),
        ("foo-", "foo-"),
    ],
)
def test_camelcase(value, expected):
    check("camelcase", value, expected)


@known_bug("camelcase deletes the characters on both sides of a separator")
@pytest.mark.parametrize("value", ["foo bar", "foo-bar", "foo.bar"])
def test_camelcase_joins_separated_words(value):
    check("camelcase", value, "fooBar")


@pytest.mark.parametrize(
    "value, expected",
    [
        ("a", "A"),
        ("foo", "Foo"),
        ("fooBAR", "FooBAR"),
        ("Foo", "Foo"),
        ("foo bar", "Foo bar"),
        (" foo", " foo"),
        ("1foo", "1foo"),
    ],
)
def test_capitalcase(value, expected):
    check("capitalcase", value, expected)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("foo", "FOO"),
        ("fooBar", "FOO_BAR"),
        ("FooBar", "FOO_BAR"),
        ("foo-bar.baz qux", "FOO_BAR_BAZ_QUX"),
    ],
)
def test_constcase(value, expected):
    check("constcase", value, expected)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("FOO Bar 1", "foo bar 1"),
        ("foo", "foo"),
        ("A-B_C", "a-b_c"),
    ],
)
def test_lowercase(value, expected):
    check("lowercase", value, expected)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("foo Bar 1", "FOO BAR 1"),
        ("FOO", "FOO"),
        ("a-b_c", "A-B_C"),
    ],
)
def test_uppercase(value, expected):
    check("uppercase", value, expected)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("foo", "Foo"),
        ("fooBar", "FooBar"),
        ("FooBar", "FooBar"),
        ("foo_bar_baz", "FooBarBaz"),
    ],
)
def test_pascalcase(value, expected):
    check("pascalcase", value, expected)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("foo", "foo"),
        ("A", "a"),
        ("fooBar", "foo_bar"),
        ("FooBar", "foo_bar"),
        ("foo_bar", "foo_bar"),
        ("foo-bar.baz qux", "foo_bar_baz_qux"),
        ("foo\tbar\nbaz", "foo_bar_baz"),
        ("foo--bar", "foo__bar"),
        ("-foo-", "_foo_"),
        ("Foo Bar", "foo__bar"),
        ("HTTP", "h_t_t_p"),
        ("version2Name", "version2_name"),
        ("foo!bar", "foo!bar"),
    ],
)
def test_snakecase(value, expected):
    check("snakecase", value, expected)


@pytest.mark.parametrize(
    "function_name, separator",
    [
        ("pathcase", "/"),
        ("backslashcase", "\\"),
        ("spinalcase", "-"),
        ("dotcase", "."),
    ],
)
@pytest.mark.parametrize(
    "value",
    ["fooBarBaz", "FooBarBaz", "foo_bar_baz", "foo-bar.baz", "foo bar\tbaz"],
)
def test_separator_cases(function_name, separator, value):
    check(function_name, value, separator.join(["foo", "bar", "baz"]))


@pytest.mark.parametrize(
    "value, expected",
    [
        ("foo", "Foo"),
        ("fooBar", "Foo bar"),
        ("FooBar", "Foo bar"),
        ("foo_bar-baz.qux quux", "Foo bar baz qux quux"),
        ("foo\tbar\nbaz", "Foo bar baz"),
        ("_foo_bar_", "Foo bar"),
        ("foo Bar", "Foo  bar"),
        ("   ", ""),
    ],
)
def test_sentencecase(value, expected):
    check("sentencecase", value, expected)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("foo", "Foo"),
        ("fooBar", "Foo Bar"),
        ("FooBar", "Foo Bar"),
        ("foo_bar-baz.qux quux", "Foo Bar Baz Qux Quux"),
        ("foo__bar", "Foo  Bar"),
        ("_foo_", " Foo "),
    ],
)
def test_titlecase(value, expected):
    check("titlecase", value, expected)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("foo", "foo"),
        ("  foo  ", "foo"),
        ("\t\n foo Bar \r\n", "foo Bar"),
        ("   ", ""),
        ("-_foo_-", "-_foo_-"),
    ],
)
def test_trimcase(value, expected):
    check("trimcase", value, expected)


@pytest.mark.parametrize(
    "value, expected",
    [
        ("fooBar123", "fooBar123"),
        ("foo bar-baz.qux", "foobarbazqux"),
        (" a!@#$%^&*()b\t\n1 ", "ab1"),
        ("!!!", ""),
    ],
)
def test_alphanumcase(value, expected):
    check("alphanumcase", value, expected)


@known_bug("alphanumcase keeps underscores because \\W does not match them")
def test_alphanumcase_removes_underscores():
    check("alphanumcase", "foo_bar", "foobar")


@known_bug("alphanumcase does not call str() on its input, unlike the others")
def test_alphanumcase_converts_non_string_input():
    check("alphanumcase", 123, "123")
