import itertools

import pytest

import roman_numerals
from roman_numerals import (
    MAX,
    MIN,
    InvalidRomanNumeralError,
    OutOfRangeError,
    RomanNumeral,
)

_THOUSANDS = ("", "M", "MM", "MMM", "MMMM")
_HUNDREDS = ("", "C", "CC", "CCC", "CD", "D", "DC", "DCC", "DCCC", "CM")
_TENS = ("", "X", "XX", "XXX", "XL", "L", "LX", "LXX", "LXXX", "XC")
_ONES = ("", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX")


def _spell(number):
    return (
        _THOUSANDS[number // 1000]
        + _HUNDREDS[number // 100 % 10]
        + _TENS[number // 10 % 10]
        + _ONES[number % 10]
    )


# Includes 4000-4999: these are parsed, then rejected as out of range.
PARSEABLE = {_spell(n): n for n in range(1, 5000)}


def _assert_parses_like_reference(string):
    expected = PARSEABLE.get(string.upper())
    if expected is None:
        error = InvalidRomanNumeralError
    elif expected > 3999:
        error = OutOfRangeError
    else:
        error = None

    try:
        result = RomanNumeral.from_string(string)
    except (InvalidRomanNumeralError, OutOfRangeError) as exc:
        assert type(exc) is error, string
    else:
        assert error is None, string
        assert int(result) == expected, string


def test_public_constants():
    assert MIN == 1
    assert MAX == 3999


def test_version_metadata_is_consistent():
    assert roman_numerals.__version__ == ".".join(
        map(str, roman_numerals.version_info)
    )


def test_public_api():
    assert set(roman_numerals.__all__) == {
        "MAX",
        "MIN",
        "InvalidRomanNumeralError",
        "OutOfRangeError",
        "RomanNumeral",
    }


def test_exception_hierarchy():
    assert issubclass(OutOfRangeError, TypeError)
    assert not issubclass(OutOfRangeError, ValueError)
    assert issubclass(InvalidRomanNumeralError, ValueError)
    assert not issubclass(InvalidRomanNumeralError, TypeError)


def test_invalid_numeral_error_arguments():
    error = InvalidRomanNumeralError("abc", "extra")
    assert error.args == ("Invalid Roman numeral: abc", "extra")


@pytest.mark.parametrize(
    ("number", "text"),
    [
        (1, "I"),
        (4, "IV"),
        (5, "V"),
        (9, "IX"),
        (10, "X"),
        (40, "XL"),
        (42, "XLII"),
        (50, "L"),
        (90, "XC"),
        (100, "C"),
        (400, "CD"),
        (500, "D"),
        (900, "CM"),
        (1000, "M"),
        (1999, "MCMXCIX"),
        (3888, "MMMDCCCLXXXVIII"),
        (3999, "MMMCMXCIX"),
    ],
)
def test_known_values(number, text):
    numeral = RomanNumeral(number)
    assert numeral.to_uppercase() == text
    assert numeral.to_lowercase() == text.lower()
    assert str(numeral) == text
    assert int(RomanNumeral.from_string(text)) == number
    assert int(RomanNumeral.from_string(text.lower())) == number


def test_every_value_formats_and_round_trips():
    for number in range(1, 4000):
        text = _spell(number)
        numeral = RomanNumeral(number)
        assert int(numeral) == number
        assert numeral.to_uppercase() == text
        assert numeral.to_lowercase() == text.lower()
        assert str(numeral) == text
        for source in (text, text.lower()):
            parsed = RomanNumeral.from_string(source)
            assert type(parsed) is RomanNumeral
            assert int(parsed) == number


def test_all_short_letter_combinations():
    for length in range(1, 7):
        for letters in itertools.product("IVXLCDM", repeat=length):
            _assert_parses_like_reference("".join(letters))


def test_single_letter_insertions_into_every_numeral():
    for text in PARSEABLE:
        for letter in "IVXLCDM":
            _assert_parses_like_reference(text + letter)
            _assert_parses_like_reference(letter + text)


@pytest.mark.parametrize(
    "string",
    ["MMMMM", "IIII", "XXXX", "CCCC", "VV", "LL", "DD", "IC", "IL", "XM",
     "IXI", "CMCM", "MMMCMXCIXI"],
)
def test_malformed_numerals_are_rejected(string):
    for source in (string, string.lower()):
        with pytest.raises(InvalidRomanNumeralError):
            RomanNumeral.from_string(source)


@pytest.mark.parametrize(
    "string",
    [
        "",
        " ",
        " X",
        "X ",
        "x\n",
        "X\0",
        "X1",
        "x-i",
        "10",
        "A",
        "XIZ",
        "Xi",
        "xI",
        "Mcm",
        "\u216b",  # Roman numeral twelve character
        "\u217b",  # small Roman numeral twelve character
        "\uff38",  # fullwidth X
        "\u0131",  # dotless i, which uppercases to ASCII I
        "x\u0131",
        "\u0425",  # Cyrillic capital Ha
    ],
)
def test_invalid_text_is_rejected(string):
    with pytest.raises(InvalidRomanNumeralError) as excinfo:
        RomanNumeral.from_string(string)
    assert str(excinfo.value) == f"Invalid Roman numeral: {string}"


@pytest.mark.parametrize(
    "value", [None, 0, 1, 1.5, b"", b"X", b"x", bytearray(b"X"), [], ["X"], object()]
)
def test_from_string_rejects_non_strings(value):
    with pytest.raises(InvalidRomanNumeralError):
        RomanNumeral.from_string(value)


@pytest.mark.parametrize(("string", "number"), [("MMMM", 4000), ("mmmmcmxcix", 4999)])
def test_from_string_out_of_range(string, number):
    with pytest.raises(OutOfRangeError) as excinfo:
        RomanNumeral.from_string(string)
    assert str(excinfo.value) == (
        f"{number} is out of range (must be between 1 and 3,999)."
    )


@pytest.mark.parametrize("number", [-(10**20), -1, 0, 4000, 4001, 10**20])
def test_constructor_out_of_range(number):
    with pytest.raises(OutOfRangeError) as excinfo:
        RomanNumeral(number)
    assert str(excinfo.value) == (
        f"{number} is out of range (must be between 1 and 3,999)."
    )


class _IntSubclass(int):
    pass


@pytest.mark.parametrize(
    "value", [True, False, 1.0, 0.0, "1", None, 1j, _IntSubclass(1)]
)
def test_constructor_requires_exact_int(value):
    with pytest.raises(TypeError) as excinfo:
        RomanNumeral(value)
    assert type(excinfo.value) is TypeError
    assert str(excinfo.value) == (
        "RomanNumeral() argument must be an integer, "
        f"not {type(value).__qualname__!r}"
    )


def test_arguments_are_positional_only():
    with pytest.raises(TypeError):
        RomanNumeral(value=1)
    with pytest.raises(TypeError):
        RomanNumeral.from_string(string="I")


def test_repr():
    assert repr(RomanNumeral(42)) == "RomanNumeral(42)"


def test_equality():
    one = RomanNumeral(1)
    assert one == RomanNumeral(1)
    assert not one != RomanNumeral(1)
    assert one != RomanNumeral(2)
    assert not one == RomanNumeral(2)
    assert one != 1
    assert one != "I"
    assert one.__eq__(1) is NotImplemented


def test_ordering():
    low, high = RomanNumeral(4), RomanNumeral(5)
    assert low < high
    assert high > low
    assert not high < low
    assert not low < RomanNumeral(4)
    assert sorted([high, low]) == [low, high]
    assert low.__lt__(5) is NotImplemented
    with pytest.raises(TypeError):
        low < 5


def test_hashing():
    assert hash(RomanNumeral(42)) == hash(42)
    assert len({RomanNumeral(42), RomanNumeral(42), RomanNumeral(43)}) == 2


def test_value_cannot_be_set():
    numeral = RomanNumeral(42)
    with pytest.raises(AttributeError, match="Cannot set the '_value' attribute"):
        numeral._value = 1
    assert int(numeral) == 42


def test_value_cannot_be_deleted():
    numeral = RomanNumeral(42)
    with pytest.raises(AttributeError, match="Cannot delete the '_value' attribute"):
        del numeral._value
    assert int(numeral) == 42


def test_instances_have_no_dict():
    numeral = RomanNumeral(42)
    assert not hasattr(numeral, "__dict__")
    with pytest.raises(AttributeError):
        numeral.other = 1
    with pytest.raises(AttributeError):
        del numeral.other


def test_subclass_behaviour():
    class Sub(RomanNumeral):
        pass

    numeral = Sub.from_string("XLII")
    assert type(numeral) is Sub
    assert repr(numeral) == "Sub(42)"

    numeral.other = 1
    assert numeral.other == 1
    del numeral.other
    assert not hasattr(numeral, "other")
