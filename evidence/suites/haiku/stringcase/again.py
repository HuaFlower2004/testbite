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
        ("HELLO WORLD", "hello world"),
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
        ("already UPPER", "ALREADY UPPER"),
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
        ("   ", ""),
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
        ("Hello", "Hello"),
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
        ("helloWorldAgain", "hello_world_again"),
        ("hello world", "hello_world"),
        ("hello world again", "hello_world_again"),
        ("hello-world", "hello_world"),
        ("hello.world", "hello_world"),
        ("hello_world", "hello_world"),
        ("hello", "hello"),
        ("Hello", "hello"),
        ("a", "a"),
        ("A", "a"),
        ("", ""),
    ],
)
def test_snakecase(value, expected):
    assert stringcase.snakecase(value) == expected


@pytest.mark.parametrize(
    "value",
    ["helloWorld", "hello world", "hello-world", "HelloWorld", "hello.world", "hello_world"],
)
def test_snakecase_is_idempotent(value):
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
        ("Hello", "hello"),
        ("123", "123"),
        ("", ""),
    ],
)
def test_camelcase(value, expected):
    assert stringcase.camelcase(value) == expected


# The reference camelcase implementation strips the character before and
# after each non-word separator run (regex r"\w[\s\W]+\w"), so the expected
# values below pin that actual behaviour rather than an idealised camelCase.
@pytest.mark.parametrize(
    "value, expected",
    [
        ("hello-world", "hellorld"),
        ("hello-world-again", "hellorlgain"),
        ("hello world", "hellorld"),
        ("hello world again", "hellorlgain"),
        ("hello.world", "hellorld"),
        ("hello.world.again", "hellorlgain"),
        ("hello\tworld", "hellorld"),
    ],
)
def test_camelcase_converts_all_separators(value, expected):
    assert stringcase.camelcase(value) == expected


# Leading separators are not removed by the reference implementation; the
# first character is kept as-is (lowercased) and the rest is processed.
@pytest.mark.parametrize(
    "value, expected",
    [
        ("_hello_world", "_helloWorld"),
        ("-hello-world", "-hellorld"),
        (".hello.world", ".hellorld"),
    ],
)
def test_camelcase_keeps_leading_separator(value, expected):
    assert stringcase.camelcase(value) == expected


# ---------------------------------------------------------------------------
# pascalcase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("hello_world", "HelloWorld"),
        ("hello_world_again", "HelloWorldAgain"),
        ("hello-world", "Hellorld"),
        ("hello world", "Hellorld"),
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
        ("HelloWorld", "HELLO_WORLD"),
        ("hello_world", "HELLO_WORLD"),
        ("hello world", "HELLO_WORLD"),
        ("hello-world", "HELLO_WORLD"),
        ("hello.world", "HELLO_WORLD"),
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
        ("HelloWorld", "hello/world"),
        ("hello_world", "hello/world"),
        ("hello-world", "hello/world"),
        ("hello world", "hello/world"),
        ("hello.world", "hello/world"),
        ("", ""),
    ],
)
def test_pathcase(value, expected):
    assert stringcase.pathcase(value) == expected


# ---------------------------------------------------------------------------
# backslashcase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("helloWorld", "hello\\world"),
        ("HelloWorld", "hello\\world"),
        ("hello_world", "hello\\world"),
        ("hello-world", "hello\\world"),
        ("hello world", "hello\\world"),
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
        ("hello world", "Hello world"),
        ("hello_", "Hello"),
        ("__hello__", "Hello"),
        ("", ""),
    ],
)
def test_sentencecase(value, expected):
    assert stringcase.sentencecase(value) == expected


# ---------------------------------------------------------------------------
# spinalcase
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value, expected",
    [
        ("helloWorld", "hello-world"),
        ("HelloWorld", "hello-world"),
        ("hello_world", "hello-world"),
        ("hello world", "hello-world"),
        ("hello.world", "hello-world"),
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
        ("HelloWorld", "hello.world"),
        ("hello_world", "hello.world"),
        ("hello-world", "hello.world"),
        ("hello world", "hello.world"),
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
        ("hello_world_again", "Hello World Again"),
        ("helloWorld", "Hello World"),
        ("HelloWorld", "Hello World"),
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
        ("a!!b@@c", "abc"),
        ("   ", ""),
        ("", ""),
    ],
)
def test_alphanumcase(value, expected):
    assert stringcase.alphanumcase(value) == expected


def test_alphanumcase_keeps_underscore():
    # '_' is a regex word character, so it is preserved, matching the
    # reference implementation (re.sub(r"\W+", "", s)).
    assert stringcase.alphanumcase("abc_def") == "abc_def"


# ---------------------------------------------------------------------------
# Cross-function consistency
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "value",
    ["hello_world", "helloWorld", "HelloWorld", "hello-world", "hello world", "hello.world"],
)
def test_spinalcase_matches_snakecase_with_hyphens(value):
    assert stringcase.spinalcase(value) == stringcase.snakecase(value).replace("_", "-")


@pytest.mark.parametrize(
    "value",
    ["hello_world", "helloWorld", "HelloWorld", "hello-world", "hello world", "hello.world"],
)
def test_dotcase_matches_snakecase_with_dots(value):
    assert stringcase.dotcase(value) == stringcase.snakecase(value).replace("_", ".")


@pytest.mark.parametrize(
    "value",
    ["hello_world", "helloWorld", "HelloWorld", "hello-world", "hello world", "hello.world"],
)
def test_constcase_is_uppercase_snakecase(value):
    assert stringcase.constcase(value) == stringcase.snakecase(value).upper()


@pytest.mark.parametrize(
    "value",
    ["hello_world", "helloWorld", "hello-world", "hello world", "hello.world"],
)
def test_pascalcase_is_capitalcase_of_camelcase(value):
    assert stringcase.pascalcase(value) == stringcase.capitalcase(stringcase.camelcase(value))


@pytest.mark.parametrize(
    "value",
    ["hello_world", "helloWorld", "hello-world", "hello world", "hello.world"],
)
def test_camelcase_is_lowercase_first_letter_of_pascalcase(value):
    pascal = stringcase.pascalcase(value)
    assert stringcase.camelcase(value) == stringcase.lowercase(pascal[0]) + pascal[1:]


@pytest.mark.parametrize(
    "value",
    ["hello_world", "helloWorld", "hello-world", "hello world"],
)
def test_titlecase_words_match_snakecase_words(value):
    words = stringcase.snakecase(value).split("_")
    assert stringcase.titlecase(value) == " ".join(w.capitalize() for w in words)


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
