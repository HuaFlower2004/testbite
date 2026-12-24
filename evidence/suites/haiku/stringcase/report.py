"""Pytest suite for the stringcase module."""

import pytest

import stringcase


ALL_STRING_FUNCS = [
    "camelcase",
    "capitalcase",
    "constcase",
    "lowercase",
    "pascalcase",
    "pathcase",
    "backslashcase",
    "sentencecase",
    "snakecase",
    "spinalcase",
    "dotcase",
    "titlecase",
    "trimcase",
    "uppercase",
    "alphanumcase",
]


# ---------------------------------------------------------------------------
# Simple helpers
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("HeLLo", "hello"),
        ("hello", "hello"),
        ("", ""),
        (123, "123"),
    ],
)
def test_lowercase(value, expected):
    assert stringcase.lowercase(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("hello", "HELLO"),
        ("Hello World", "HELLO WORLD"),
        ("", ""),
        (42, "42"),
    ],
)
def test_uppercase(value, expected):
    assert stringcase.uppercase(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("  hi  ", "hi"),
        ("\t\nhi\n", "hi"),
        (" a b ", "a b"),
        ("", ""),
        (7, "7"),
    ],
)
def test_trimcase(value, expected):
    assert stringcase.trimcase(value) == expected


@pytest.mark.parametrize(
    "value, expected",
    [
        ("hello", "Hello"),
        ("hELLO", "HELLO"),
        ("hello world", "Hello world"),
        ("", ""),
        (5, "5"),
    ],
)
def test_capitalcase(value, expected):
    assert stringcase.capitalcase(value) == expected


# ---------------------------------------------------------------------------
# snakecase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("helloWorld", "hello_world"),
        ("HelloWorld", "hello_world"),
        ("hello world", "hello_world"),
        ("hello world again", "hello_world_again"),
        ("hello-world", "hello_world"),
        ("hello.world", "hello_world"),
        ("hello_world", "hello_world"),
        ("hello", "hello"),
        ("a", "a"),
        ("", ""),
    ],
)
def test_snakecase(value, expected):
    assert stringcase.snakecase(value) == expected


def test_snakecase_is_idempotent():
    for value in ["helloWorld", "hello world", "hello-world", "HelloWorld"]:
        once = stringcase.snakecase(value)
        assert stringcase.snakecase(once) == once


# ---------------------------------------------------------------------------
# camelcase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("hello_world", "helloWorld"),
        ("hello_world_again", "helloWorldAgain"),
        ("helloWorld", "helloWorld"),
        ("x_y_z", "xYZ"),
        ("hello", "hello"),
        ("123", "123"),
        ("", ""),
    ],
)
def test_camelcase(value, expected):
    assert stringcase.camelcase(value) == expected


@pytest.mark.xfail(
    strict=True,
    reason="Leading-capital input keeps the capital after an underscore",
)
def test_camelcase_capitalised_input_with_underscore():
    assert stringcase.camelcase("Hello_World") == "helloWorld"


@pytest.mark.xfail(
    strict=True,
    reason="Hyphen-separated input is collapsed by the leading re.sub instead of converted",
)
def test_camelcase_hyphen_separator():
    assert stringcase.camelcase("hello-world") == "helloWorld"


@pytest.mark.xfail(
    strict=True,
    reason="Space-separated input is collapsed by the leading re.sub instead of converted",
)
def test_camelcase_space_separator():
    assert stringcase.camelcase("hello world") == "helloWorld"


@pytest.mark.xfail(
    strict=True,
    reason="Dot-separated input is collapsed by the leading re.sub instead of converted",
)
def test_camelcase_dot_separator():
    assert stringcase.camelcase("hello.world") == "helloWorld"


# ---------------------------------------------------------------------------
# pascalcase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("hello_world", "HelloWorld"),
        ("hello_world_again", "HelloWorldAgain"),
        ("helloWorld", "HelloWorld"),
        ("hello", "Hello"),
        ("", ""),
    ],
)
def test_pascalcase(value, expected):
    assert stringcase.pascalcase(value) == expected


# ---------------------------------------------------------------------------
# constcase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("helloWorld", "HELLO_WORLD"),
        ("hello_world", "HELLO_WORLD"),
        ("hello world", "HELLO_WORLD"),
        ("hello-world", "HELLO_WORLD"),
        ("", ""),
    ],
)
def test_constcase(value, expected):
    assert stringcase.constcase(value) == expected


# ---------------------------------------------------------------------------
# pathcase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("helloWorld", "hello/world"),
        ("hello_world", "hello/world"),
        ("hello-world", "hello/world"),
        ("hello world", "hello/world"),
        ("", ""),
    ],
)
def test_pathcase(value, expected):
    assert stringcase.pathcase(value) == expected


# Note on the surviving mutant e65509 (`if not string:` -> `if False:` in
# pathcase): it is behaviourally equivalent to the original. For an empty
# input, snakecase("") returns "", and re.sub(r"_", "/", "") also returns "".
# The guard therefore cannot change any output, so no test can fail on it.
# It is left as is.


# ---------------------------------------------------------------------------
# backslashcase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("helloWorld", "hello\\world"),
        ("hello_world", "hello\\world"),
        ("hello-world", "hello\\world"),
        ("", ""),
    ],
)
def test_backslashcase(value, expected):
    assert stringcase.backslashcase(value) == expected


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
        ("hello.world", "Hello world"),
        ("", ""),
    ],
)
def test_sentencecase(value, expected):
    assert stringcase.sentencecase(value) == expected


# Note on the surviving mutant 89f7d0 (`if not string:` -> `if False:` in
# sentencecase): it is behaviourally equivalent to the original. For an empty
# input, re.sub returns "", trimcase returns "", and capitalcase("") returns "".
# The guard therefore cannot change any output, so no test can fail on it.
# It is left as is.


# ---------------------------------------------------------------------------
# spinalcase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("helloWorld", "hello-world"),
        ("hello_world", "hello-world"),
        ("hello world", "hello-world"),
        ("", ""),
    ],
)
def test_spinalcase(value, expected):
    assert stringcase.spinalcase(value) == expected


# ---------------------------------------------------------------------------
# dotcase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("helloWorld", "hello.world"),
        ("hello_world", "hello.world"),
        ("hello-world", "hello.world"),
        ("", ""),
    ],
)
def test_dotcase(value, expected):
    assert stringcase.dotcase(value) == expected


# ---------------------------------------------------------------------------
# titlecase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("hello_world", "Hello World"),
        ("helloWorld", "Hello World"),
        ("hello world", "Hello World"),
        ("hello-world", "Hello World"),
        ("", ""),
    ],
)
def test_titlecase(value, expected):
    assert stringcase.titlecase(value) == expected


# ---------------------------------------------------------------------------
# alphanumcase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("Hello World!", "HelloWorld"),
        ("abc123", "abc123"),
        ("a-b.c", "abc"),
        ("", ""),
    ],
)
def test_alphanumcase(value, expected):
    assert stringcase.alphanumcase(value) == expected


@pytest.mark.xfail(
    strict=True,
    reason="Docstring says all non-alphanumerics are removed, but '_' is a word character and is kept",
)
def test_alphanumcase_removes_underscore():
    assert stringcase.alphanumcase("abc_def") == "abcdef"


# ---------------------------------------------------------------------------
# Cross-function consistency
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("value", ["hello_world", "helloWorld", "hello-world", "hello world"])
def test_spinalcase_matches_snakecase_with_hyphens(value):
    assert stringcase.spinalcase(value) == stringcase.snakecase(value).replace("_", "-")


@pytest.mark.parametrize("value", ["hello_world", "helloWorld", "hello-world", "hello world"])
def test_constcase_is_uppercase_snakecase(value):
    assert stringcase.constcase(value) == stringcase.snakecase(value).upper()


@pytest.mark.parametrize("value", ["hello_world", "helloWorld", "hello world"])
def test_pascalcase_is_capitalcase_of_camelcase(value):
    assert stringcase.pascalcase(value) == stringcase.capitalcase(stringcase.camelcase(value))


# ---------------------------------------------------------------------------
# Type and edge-case behaviour across all string functions
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", ALL_STRING_FUNCS)
def test_empty_string_returns_empty_string(name):
    func = getattr(stringcase, name)
    assert func("") == ""


@pytest.mark.parametrize("name", [n for n in ALL_STRING_FUNCS if n != "alphanumcase"])
def test_non_string_input_is_coerced_to_string(name):
    func = getattr(stringcase, name)
    result = func(42)
    assert isinstance(result, str)
    assert result == "42"


@pytest.mark.parametrize("name", ALL_STRING_FUNCS)
def test_returns_str_type(name):
    func = getattr(stringcase, name)
    assert isinstance(func("hello_world"), str)
