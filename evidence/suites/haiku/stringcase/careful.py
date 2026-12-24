"""Pytest suite for the ``stringcase`` module.

Every public conversion function is pinned down with explicit input/output
pairs, plus cross-function relationships and idempotence checks. Defects in
the current implementation are recorded as strict ``xfail`` tests: they are
visible in the report, and once a defect is fixed the strict marker turns the
test into a failure, prompting removal of the marker.
"""

import pytest

from stringcase import (
    alphanumcase,
    backslashcase,
    camelcase,
    capitalcase,
    constcase,
    dotcase,
    lowercase,
    pascalcase,
    pathcase,
    sentencecase,
    snakecase,
    spinalcase,
    titlecase,
    trimcase,
    uppercase,
)

ALL_FUNCTIONS = [
    alphanumcase,
    backslashcase,
    camelcase,
    capitalcase,
    constcase,
    dotcase,
    lowercase,
    pascalcase,
    pathcase,
    sentencecase,
    snakecase,
    spinalcase,
    titlecase,
    trimcase,
    uppercase,
]

# Functions that call str() on their input (alphanumcase does not).
STRINGIFYING_FUNCTIONS = [f for f in ALL_FUNCTIONS if f is not alphanumcase]

SAMPLES = [
    "helloWorld",
    "HelloWorld",
    "hello_world",
    "hello-world",
    "hello world",
    "hello",
]


def _name(func):
    return func.__name__


# ---------------------------------------------------------------------------
# Edge cases shared by all functions
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("func", ALL_FUNCTIONS, ids=_name)
def test_empty_string_maps_to_empty_string(func):
    assert func("") == ""


@pytest.mark.parametrize("func", STRINGIFYING_FUNCTIONS, ids=_name)
def test_non_string_input_is_stringified(func):
    assert func(123) == "123"


@pytest.mark.parametrize("func", ALL_FUNCTIONS, ids=_name)
def test_always_returns_str(func):
    assert isinstance(func("helloWorld"), str)


# ---------------------------------------------------------------------------
# lowercase / uppercase / trimcase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("HELLO", "hello"),
        ("Hello World", "hello world"),
        ("already lower", "already lower"),
        ("MiXeD123", "mixed123"),
    ],
)
def test_lowercase(value, expected):
    assert lowercase(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("hello", "HELLO"),
        ("Hello World", "HELLO WORLD"),
        ("ALREADY UPPER", "ALREADY UPPER"),
        ("mixed123", "MIXED123"),
    ],
)
def test_uppercase(value, expected):
    assert uppercase(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("  hi  ", "hi"),
        ("\t\nhi\n", "hi"),
        ("hi there", "hi there"),
        ("   ", ""),
    ],
)
def test_trimcase(value, expected):
    assert trimcase(value) == expected


# ---------------------------------------------------------------------------
# capitalcase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("hello", "Hello"),
        ("hello world", "Hello world"),
        ("helloWorld", "HelloWorld"),
        ("HELLO", "HELLO"),
        ("1abc", "1abc"),
        ("_x", "_x"),
    ],
)
def test_capitalcase(value, expected):
    assert capitalcase(value) == expected


def test_capitalcase_is_idempotent():
    once = capitalcase("hello world")
    assert capitalcase(once) == once


# ---------------------------------------------------------------------------
# snakecase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("hello", "hello"),
        ("helloWorld", "hello_world"),
        ("HelloWorld", "hello_world"),
        ("hello_world", "hello_world"),
        ("hello-world", "hello_world"),
        ("hello.world", "hello_world"),
        ("hello world", "hello_world"),
        ("helloWorldFoo", "hello_world_foo"),
        ("hello_world_foo", "hello_world_foo"),
    ],
)
def test_snakecase(value, expected):
    assert snakecase(value) == expected


@pytest.mark.parametrize("value", SAMPLES)
def test_snakecase_is_idempotent(value):
    once = snakecase(value)
    assert snakecase(once) == once


@pytest.mark.xfail(
    strict=True,
    reason="Known defect: a space before a capital letter yields a double underscore",
)
def test_snakecase_space_before_capital_has_single_underscore():
    assert snakecase("Hello World") == "hello_world"


@pytest.mark.xfail(
    strict=True,
    reason="Known defect: consecutive capitals (acronyms) are split letter by letter",
)
def test_snakecase_acronym_is_not_split_per_letter():
    assert snakecase("getHTTPResponse") == "get_http_response"


# ---------------------------------------------------------------------------
# camelcase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("hello", "hello"),
        ("Hello", "hello"),
        ("HelloWorld", "helloWorld"),
        ("helloWorld", "helloWorld"),
        ("hello_world", "helloWorld"),
        ("hello_world_foo", "helloWorldFoo"),
        ("123", "123"),
    ],
)
def test_camelcase(value, expected):
    assert camelcase(value) == expected


@pytest.mark.parametrize("value", ["helloWorld", "hello_world", "HelloWorld"])
def test_camelcase_is_idempotent(value):
    once = camelcase(value)
    assert camelcase(once) == once


@pytest.mark.parametrize(
    "value, expected",
    [
        pytest.param(
            "hello-world",
            "helloWorld",
            marks=pytest.mark.xfail(
                strict=True,
                reason="Known defect: first regex deletes characters around hyphens",
            ),
        ),
        pytest.param(
            "hello world",
            "helloWorld",
            marks=pytest.mark.xfail(
                strict=True,
                reason="Known defect: first regex deletes characters around spaces",
            ),
        ),
        pytest.param(
            "hello.world",
            "helloWorld",
            marks=pytest.mark.xfail(
                strict=True,
                reason="Known defect: first regex deletes characters around dots",
            ),
        ),
    ],
)
def test_camelcase_joins_punctuated_words(value, expected):
    assert camelcase(value) == expected


# ---------------------------------------------------------------------------
# pascalcase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("hello", "Hello"),
        ("hello_world", "HelloWorld"),
        ("helloWorld", "HelloWorld"),
        ("HelloWorld", "HelloWorld"),
    ],
)
def test_pascalcase(value, expected):
    assert pascalcase(value) == expected


@pytest.mark.parametrize("value", SAMPLES)
def test_pascalcase_equals_capitalcase_of_camelcase(value):
    assert pascalcase(value) == capitalcase(camelcase(value))


@pytest.mark.xfail(
    strict=True,
    reason="Known defect: inherits camelcase's hyphen-deletion bug",
)
def test_pascalcase_hyphenated_input():
    assert pascalcase("hello-world") == "HelloWorld"


# ---------------------------------------------------------------------------
# constcase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("hello", "HELLO"),
        ("helloWorld", "HELLO_WORLD"),
        ("hello world", "HELLO_WORLD"),
        ("hello-world", "HELLO_WORLD"),
    ],
)
def test_constcase(value, expected):
    assert constcase(value) == expected


@pytest.mark.parametrize("value", SAMPLES)
def test_constcase_equals_uppercase_of_snakecase(value):
    assert constcase(value) == uppercase(snakecase(value))


# ---------------------------------------------------------------------------
# spinalcase / dotcase / pathcase / backslashcase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("helloWorld", "hello-world"),
        ("hello_world", "hello-world"),
        ("hello world", "hello-world"),
        ("hello.world", "hello-world"),
    ],
)
def test_spinalcase(value, expected):
    assert spinalcase(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("helloWorld", "hello.world"),
        ("hello_world", "hello.world"),
        ("hello world", "hello.world"),
        ("hello-world", "hello.world"),
    ],
)
def test_dotcase(value, expected):
    assert dotcase(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("helloWorld", "hello/world"),
        ("hello_world", "hello/world"),
        ("hello-world", "hello/world"),
    ],
)
def test_pathcase(value, expected):
    assert pathcase(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("helloWorld", "hello\\world"),
        ("hello_world", "hello\\world"),
        ("hello-world", "hello\\world"),
    ],
)
def test_backslashcase(value, expected):
    assert backslashcase(value) == expected


@pytest.mark.parametrize("value", SAMPLES)
def test_spinalcase_equals_snakecase_with_hyphens(value):
    assert spinalcase(value) == snakecase(value).replace("_", "-")


@pytest.mark.parametrize("value", SAMPLES)
def test_dotcase_equals_snakecase_with_dots(value):
    assert dotcase(value) == snakecase(value).replace("_", ".")


@pytest.mark.parametrize("value", SAMPLES)
def test_pathcase_equals_snakecase_with_slashes(value):
    assert pathcase(value) == snakecase(value).replace("_", "/")


@pytest.mark.parametrize("value", SAMPLES)
def test_backslashcase_equals_snakecase_with_backslashes(value):
    assert backslashcase(value) == snakecase(value).replace("_", "\\")


# ---------------------------------------------------------------------------
# sentencecase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("helloWorld", "Hello world"),
        ("HelloWorld", "Hello world"),
        ("hello_world", "Hello world"),
        ("hello-world", "Hello world"),
        ("hello world", "Hello world"),
        ("hello_world_foo", "Hello world foo"),
        ("  hello  ", "Hello"),
    ],
)
def test_sentencecase(value, expected):
    assert sentencecase(value) == expected


# ---------------------------------------------------------------------------
# titlecase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("hello", "Hello"),
        ("helloWorld", "Hello World"),
        ("hello_world", "Hello World"),
        ("hello world", "Hello World"),
        ("hello-world", "Hello World"),
    ],
)
def test_titlecase(value, expected):
    assert titlecase(value) == expected


# ---------------------------------------------------------------------------
# alphanumcase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("abc123", "abc123"),
        ("hello world!", "helloworld"),
        ("a-b c.d", "abcd"),
        ("ABC-xyz-789", "ABCxyz789"),
    ],
)
def test_alphanumcase(value, expected):
    assert alphanumcase(value) == expected


@pytest.mark.parametrize("value", ["a-b c.d!", "hello, world?", "x-y z 1"])
def test_alphanumcase_output_is_alphanumeric(value):
    assert alphanumcase(value).isalnum()


@pytest.mark.xfail(
    strict=True,
    reason="Known defect: \\W keeps underscore, but the docstring says only 0-9, a-z, A-Z are kept",
)
def test_alphanumcase_removes_underscore():
    assert alphanumcase("snake_case") == "snakecase"


# ---------------------------------------------------------------------------
# Cross-function consistency
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("value", SAMPLES)
def test_every_snake_style_output_has_no_spaces(value):
    for func in (constcase, spinalcase, dotcase, pathcase, backslashcase):
        assert " " not in func(value)


@pytest.mark.parametrize("value", SAMPLES)
def test_conversions_preserve_word_count_for_titlecase(value):
    words = snakecase(value).split("_")
    assert titlecase(value).split(" ") == [w.capitalize() for w in words]
