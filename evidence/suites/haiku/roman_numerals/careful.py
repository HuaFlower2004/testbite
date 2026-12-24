"""Pytest suite for the ``roman_numerals`` module."""

from __future__ import annotations

import re

import pytest

import roman_numerals
from roman_numerals import (
    MAX,
    MIN,
    InvalidRomanNumeralError,
    OutOfRangeError,
    RomanNumeral,
)

# Matches only canonical (well-formed) roman numeral strings, uppercase.
CANONICAL_UPPER = re.compile(
    r'M{0,3}(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})'
)

KNOWN_VALUES = [
    (1, 'I', 'i'),
    (4, 'IV', 'iv'),
    (9, 'IX', 'ix'),
    (14, 'XIV', 'xiv'),
    (40, 'XL', 'xl'),
    (42, 'XLII', 'xlii'),
    (49, 'XLIX', 'xlix'),
    (58, 'LVIII', 'lviii'),
    (90, 'XC', 'xc'),
    (400, 'CD', 'cd'),
    (444, 'CDXLIV', 'cdxliv'),
    (900, 'CM', 'cm'),
    (1994, 'MCMXCIV', 'mcmxciv'),
    (2024, 'MMXXIV', 'mmxxiv'),
    (3888, 'MMMDCCCLXXXVIII', 'mmmdccclxxxviii'),
    (3999, 'MMMCMXCIX', 'mmmcmxcix'),
]

INVALID_NUMERALS = [
    # Repeated characters beyond their allowed count.
    'IIII',
    'VV',
    'LL',
    'DD',
    'XXXX',
    'CCCC',
    'MMMMM',
    'VIIII',
    # Subtractive pairs that are not allowed.
    'IC',
    'IL',
    'IM',
    'VX',
    'LC',
    'XM',
    'DM',
    'VL',
    # Wrong ordering.
    'IIX',
    'IXI',
    'IVI',
    'XLX',
    'XLIIX',
    'CMCM',
    'DCM',
    'LX' 'L',
    'VC',
    'IXIX',
]

NON_ASCII_NUMERALS = [
    '\u216b',  # ROMAN NUMERAL TWELVE
    '\u2169',  # ROMAN NUMERAL TEN
    'XLI\u00cd',  # I with acute accent
    '\uff38\uff2c\uff29\uff29',  # Fullwidth XLII
]

MIXED_CASE_NUMERALS = ['Xlii', 'xLII', 'XLii', 'mCm']


# ---------------------------------------------------------------------------
# Module-level constants and exports
# ---------------------------------------------------------------------------


def test_range_constants():
    assert MIN == 1
    assert MAX == 3999


def test_version_info_matches_version_string():
    assert '.'.join(str(part) for part in roman_numerals.version_info) == (
        roman_numerals.__version__
    )


def test_all_exports_exist():
    for name in roman_numerals.__all__:
        assert hasattr(roman_numerals, name)
    assert set(roman_numerals.__all__) == {
        'MAX',
        'MIN',
        'InvalidRomanNumeralError',
        'OutOfRangeError',
        'RomanNumeral',
    }


def test_exception_hierarchy():
    assert issubclass(InvalidRomanNumeralError, ValueError)
    assert issubclass(OutOfRangeError, TypeError)


# ---------------------------------------------------------------------------
# Construction from integers
# ---------------------------------------------------------------------------


@pytest.mark.parametrize('value', [MIN, 2, 42, 500, 1994, MAX])
def test_valid_integers_are_accepted(value):
    numeral = RomanNumeral(value)
    assert isinstance(numeral, RomanNumeral)
    assert int(numeral) == value


@pytest.mark.parametrize('value', [0, -1, -3999, MAX + 1, 4000, 10**6, -(10**6)])
def test_out_of_range_integers_are_rejected(value):
    with pytest.raises(OutOfRangeError):
        RomanNumeral(value)


@pytest.mark.parametrize('value', ['5', '', 5.0, 4.5, None, b'5', [5], (5,), 5 + 0j])
def test_non_integer_types_are_rejected_with_type_error(value):
    with pytest.raises(TypeError) as excinfo:
        RomanNumeral(value)
    assert not isinstance(excinfo.value, OutOfRangeError)


def test_bool_is_rejected_with_type_error():
    with pytest.raises(TypeError) as excinfo:
        RomanNumeral(True)
    assert not isinstance(excinfo.value, OutOfRangeError)

    with pytest.raises(TypeError) as excinfo:
        RomanNumeral(False)
    assert not isinstance(excinfo.value, OutOfRangeError)


def test_int_subclass_is_rejected_with_type_error():
    class SneakyInt(int):
        pass

    with pytest.raises(TypeError) as excinfo:
        RomanNumeral(SneakyInt(5))
    assert not isinstance(excinfo.value, OutOfRangeError)


def test_value_is_positional_only():
    with pytest.raises(TypeError):
        RomanNumeral(value=5)  # type: ignore[call-arg]


def test_no_argument_raises_type_error():
    with pytest.raises(TypeError):
        RomanNumeral()  # type: ignore[call-arg]


def test_out_of_range_message_mentions_value():
    with pytest.raises(OutOfRangeError, match='4000'):
        RomanNumeral(4000)


# ---------------------------------------------------------------------------
# Conversion to strings
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(('value', 'upper', 'lower'), KNOWN_VALUES)
def test_to_uppercase_known_values(value, upper, lower):
    assert RomanNumeral(value).to_uppercase() == upper


@pytest.mark.parametrize(('value', 'upper', 'lower'), KNOWN_VALUES)
def test_to_lowercase_known_values(value, upper, lower):
    assert RomanNumeral(value).to_lowercase() == lower


@pytest.mark.parametrize(('value', 'upper', 'lower'), KNOWN_VALUES)
def test_str_is_uppercase(value, upper, lower):
    assert str(RomanNumeral(value)) == upper


def test_repr_form():
    assert repr(RomanNumeral(42)) == 'RomanNumeral(42)'


def test_int_conversion():
    assert int(RomanNumeral(1994)) == 1994


def test_every_value_produces_canonical_uppercase():
    for n in range(MIN, MAX + 1):
        text = RomanNumeral(n).to_uppercase()
        assert CANONICAL_UPPER.fullmatch(text), (n, text)


def test_every_value_lowercase_matches_uppercase():
    for n in range(MIN, MAX + 1):
        numeral = RomanNumeral(n)
        assert numeral.to_lowercase() == numeral.to_uppercase().lower(), n


# ---------------------------------------------------------------------------
# Parsing from strings
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(('value', 'upper', 'lower'), KNOWN_VALUES)
def test_from_string_uppercase(value, upper, lower):
    numeral = RomanNumeral.from_string(upper)
    assert isinstance(numeral, RomanNumeral)
    assert int(numeral) == value


@pytest.mark.parametrize(('value', 'upper', 'lower'), KNOWN_VALUES)
def test_from_string_lowercase(value, upper, lower):
    assert int(RomanNumeral.from_string(lower)) == value


def test_from_string_returns_roman_numeral_type():
    assert type(RomanNumeral.from_string('XLII')) is RomanNumeral


def test_round_trip_all_values_uppercase():
    for n in range(MIN, MAX + 1):
        text = RomanNumeral(n).to_uppercase()
        assert int(RomanNumeral.from_string(text)) == n, (n, text)


def test_round_trip_all_values_lowercase():
    for n in range(MIN, MAX + 1):
        text = RomanNumeral(n).to_lowercase()
        assert int(RomanNumeral.from_string(text)) == n, (n, text)


def test_round_trip_through_str_and_int():
    for n in range(MIN, MAX + 1):
        numeral = RomanNumeral(n)
        assert int(RomanNumeral.from_string(str(numeral))) == int(numeral)


@pytest.mark.parametrize('text', INVALID_NUMERALS)
def test_invalid_numerals_are_rejected(text):
    with pytest.raises(InvalidRomanNumeralError):
        RomanNumeral.from_string(text)


@pytest.mark.parametrize('text', NON_ASCII_NUMERALS)
def test_non_ascii_numerals_are_rejected(text):
    with pytest.raises(InvalidRomanNumeralError):
        RomanNumeral.from_string(text)


@pytest.mark.parametrize('text', MIXED_CASE_NUMERALS)
def test_mixed_case_numerals_are_rejected(text):
    with pytest.raises(InvalidRomanNumeralError):
        RomanNumeral.from_string(text)


@pytest.mark.parametrize(
    'text',
    [' XLII', 'XLII ', 'XL II', '\tXLII', 'XLII\n', ' ', 'X L I I'],
)
def test_whitespace_is_rejected(text):
    with pytest.raises(InvalidRomanNumeralError):
        RomanNumeral.from_string(text)


@pytest.mark.parametrize('text', ['ABC', '12', 'X1', 'XLII!', 'XLII.', '-XLII'])
def test_non_roman_characters_are_rejected(text):
    with pytest.raises(InvalidRomanNumeralError):
        RomanNumeral.from_string(text)


def test_empty_string_is_rejected():
    with pytest.raises(InvalidRomanNumeralError):
        RomanNumeral.from_string('')


@pytest.mark.parametrize('value', [None, 42, 4.2, b'XLII', ['X', 'L', 'I', 'I']])
def test_non_string_arguments_are_rejected(value):
    with pytest.raises(InvalidRomanNumeralError):
        RomanNumeral.from_string(value)  # type: ignore[arg-type]


def test_from_string_is_positional_only():
    with pytest.raises(TypeError):
        RomanNumeral.from_string(string='XLII')  # type: ignore[call-arg]


def test_too_large_numeral_raises_out_of_range():
    # Four M's is well-formed in shape but exceeds MAX.
    with pytest.raises(OutOfRangeError):
        RomanNumeral.from_string('MMMM')


def test_invalid_numeral_error_message_contains_input():
    with pytest.raises(InvalidRomanNumeralError, match='IIII'):
        RomanNumeral.from_string('IIII')


def test_out_of_range_message_mentions_value():
    with pytest.raises(OutOfRangeError, match='4000'):
        RomanNumeral(4000)


# ---------------------------------------------------------------------------
# Equality, ordering, and hashing
# ---------------------------------------------------------------------------


def test_equal_values_are_equal():
    assert RomanNumeral(42) == RomanNumeral(42)
    assert RomanNumeral(42) == RomanNumeral.from_string('XLII')
    assert RomanNumeral(42) == RomanNumeral.from_string('xlii')


def test_different_values_are_not_equal():
    assert RomanNumeral(42) != RomanNumeral(43)
    assert not (RomanNumeral(42) == RomanNumeral(43))


def test_numeral_is_not_equal_to_plain_int():
    assert RomanNumeral(5) != 5
    assert not (RomanNumeral(5) == 5)


def test_numeral_is_not_equal_to_string():
    assert RomanNumeral(5) != 'V'


def test_ordering_less_than():
    assert RomanNumeral(1) < RomanNumeral(2)
    assert RomanNumeral(999) < RomanNumeral(1000)
    assert not (RomanNumeral(2) < RomanNumeral(1))
    assert not (RomanNumeral(5) < RomanNumeral(5))


def test_ordering_greater_than_via_reflection():
    # Only __lt__ is defined; '>' works by reflecting to the other operand's '<'.
    small, large = RomanNumeral(3), RomanNumeral(7)
    assert large > small
    assert not (small > large)


def test_ordering_non_reflected_operators_are_unsupported():
    # Only __lt__ is defined, so '<=' and '>=' have no implementation.
    small, large = RomanNumeral(3), RomanNumeral(7)
    with pytest.raises(TypeError):
        small <= large  # type: ignore[operator]
    with pytest.raises(TypeError):
        large >= small  # type: ignore[operator]


def test_ordering_against_int_is_unsupported():
    with pytest.raises(TypeError):
        RomanNumeral(1) < 2  # type: ignore[operator]


def test_sorting_matches_integer_order():
    values = [1994, 4, 3999, 42, 900, 1]
    numerals = [RomanNumeral(v) for v in values]
    assert [int(n) for n in sorted(numerals)] == sorted(values)


def test_equal_numerals_hash_equal():
    assert hash(RomanNumeral(5)) == hash(RomanNumeral.from_string('V'))


def test_numerals_deduplicate_in_set():
    numerals = {RomanNumeral(5), RomanNumeral.from_string('V'), RomanNumeral(6)}
    assert len(numerals) == 2


def test_numerals_work_as_dict_keys():
    table = {RomanNumeral(10): 'X'}
    assert table[RomanNumeral.from_string('x')] == 'X'


# ---------------------------------------------------------------------------
# Immutability
# ---------------------------------------------------------------------------


def test_value_cannot_be_reassigned():
    numeral = RomanNumeral(10)
    with pytest.raises(AttributeError):
        numeral._value = 20  # type: ignore[misc]
    assert int(numeral) == 10


def test_value_cannot_be_deleted():
    numeral = RomanNumeral(10)
    with pytest.raises(AttributeError):
        del numeral._value
    assert int(numeral) == 10


def test_new_attributes_cannot_be_added():
    numeral = RomanNumeral(10)
    with pytest.raises(AttributeError):
        numeral.extra = 1  # type: ignore[attr-defined]


def test_setattr_builtin_cannot_change_value():
    numeral = RomanNumeral(10)
    with pytest.raises(AttributeError):
        setattr(numeral, '_value', 11)
    assert int(numeral) == 10


def test_delattr_builtin_cannot_remove_value():
    numeral = RomanNumeral(10)
    with pytest.raises(AttributeError):
        delattr(numeral, '_value')
    assert int(numeral) == 10
