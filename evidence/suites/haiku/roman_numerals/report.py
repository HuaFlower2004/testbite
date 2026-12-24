"""Test suite for the roman_numerals module."""

from __future__ import annotations

import pytest

import roman_numerals
from roman_numerals import (
    MAX,
    MIN,
    InvalidRomanNumeralError,
    OutOfRangeError,
    RomanNumeral,
)

# Equivalent mutants (no test can distinguish them, so they are left alone):
#   - from_string: removing `not string or` (line ~164). For '' the else branch
#     raises the same InvalidRomanNumeralError.
#   - from_string: replacing the foreign-character check with `if False:`.
#     Every non-numeral character is left unconsumed by the parser, so the
#     final length check raises the same InvalidRomanNumeralError.
#   - from_string: `break` -> `continue` inside the M, C, X and I loops. Once a
#     character does not match, idx does not change, so later iterations fail
#     the same way.
#   - from_string: `if len(chars) == idx:` -> `if False:` at the early-return
#     points. The remaining sections are no-ops when idx == len(chars), and the
#     final check returns the same value.
# Tests for these paths are still kept because they assert correct behaviour.


# ---------------------------------------------------------------------------
# Reference implementation (independent digit-based algorithm) used to verify
# the module's output across the full valid range.
# ---------------------------------------------------------------------------

_ONES = ('', 'I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX')
_TENS = ('', 'X', 'XX', 'XXX', 'XL', 'L', 'LX', 'LXX', 'LXXX', 'XC')
_HUNDREDS = ('', 'C', 'CC', 'CCC', 'CD', 'D', 'DC', 'DCC', 'DCCC', 'CM')


def _reference_to_roman(n: int) -> str:
    thousands, rest = divmod(n, 1000)
    hundreds, rest = divmod(rest, 100)
    tens, ones = divmod(rest, 10)
    return 'M' * thousands + _HUNDREDS[hundreds] + _TENS[tens] + _ONES[ones]


# ---------------------------------------------------------------------------
# Module-level constants and metadata
# ---------------------------------------------------------------------------


def test_min_is_one():
    assert MIN == 1


def test_max_is_3999():
    assert MAX == 3999


def test_version_string():
    assert roman_numerals.__version__ == '4.1.0'


def test_version_info_tuple():
    assert roman_numerals.version_info == (4, 1, 0)


def test_all_contents():
    assert set(roman_numerals.__all__) == {
        'MAX',
        'MIN',
        'InvalidRomanNumeralError',
        'OutOfRangeError',
        'RomanNumeral',
    }


@pytest.mark.parametrize('name', roman_numerals.__all__)
def test_all_names_exist(name):
    assert hasattr(roman_numerals, name)


# ---------------------------------------------------------------------------
# Exception hierarchy and messages
# ---------------------------------------------------------------------------


def test_out_of_range_error_is_type_error():
    assert issubclass(OutOfRangeError, TypeError)


def test_invalid_roman_numeral_error_is_value_error():
    assert issubclass(InvalidRomanNumeralError, ValueError)


def test_invalid_roman_numeral_error_message_is_exact():
    err = InvalidRomanNumeralError('ABC')
    assert str(err) == 'Invalid Roman numeral: ABC'


def test_invalid_roman_numeral_error_accepts_extra_args():
    err = InvalidRomanNumeralError('ABC', 'extra')
    assert 'extra' in err.args
    assert err.args[0] == 'Invalid Roman numeral: ABC'


# ---------------------------------------------------------------------------
# RomanNumeral construction
# ---------------------------------------------------------------------------


def test_construct_returns_roman_numeral_instance():
    assert isinstance(RomanNumeral(42), RomanNumeral)


@pytest.mark.parametrize('value', [MIN, 2, 42, 1994, MAX])
def test_construct_valid_boundaries_and_values(value):
    assert int(RomanNumeral(value)) == value


@pytest.mark.parametrize('value', [0, -1, MAX + 1, 4000, -1000])
def test_construct_out_of_range_raises(value):
    with pytest.raises(OutOfRangeError):
        RomanNumeral(value)


@pytest.mark.parametrize(
    ('value', 'text'),
    [
        (0, '0'),
        (-1, '-1'),
        (4000, '4000'),
        (-1000, '-1000'),
    ],
)
def test_construct_out_of_range_exact_message(value, text):
    with pytest.raises(OutOfRangeError) as exc_info:
        RomanNumeral(value)
    assert str(exc_info.value) == (
        f'{text} is out of range (must be between 1 and 3,999).'
    )


@pytest.mark.parametrize('value', ['1', '42', 1.0, 3.5, None, [1], (1,)])
def test_construct_non_int_raises_type_error(value):
    with pytest.raises(TypeError):
        RomanNumeral(value)


@pytest.mark.parametrize(
    ('value', 'type_name'),
    [
        ('1', 'str'),
        (1.0, 'float'),
        (3.5, 'float'),
        (None, 'NoneType'),
        ([1], 'list'),
        ((1,), 'tuple'),
        (True, 'bool'),
    ],
)
def test_construct_non_int_exact_message(value, type_name):
    with pytest.raises(TypeError) as exc_info:
        RomanNumeral(value)
    assert str(exc_info.value) == (
        f"RomanNumeral() argument must be an integer, not '{type_name}'"
    )


def test_construct_bool_raises_type_error():
    with pytest.raises(TypeError):
        RomanNumeral(True)


def test_construct_int_subclass_raises_type_error():
    class MyInt(int):
        pass

    with pytest.raises(TypeError):
        RomanNumeral(MyInt(5))


def test_construct_keyword_argument_rejected():
    with pytest.raises(TypeError):
        RomanNumeral(value=5)  # type: ignore[call-arg]


def test_construct_no_arguments_rejected():
    with pytest.raises(TypeError):
        RomanNumeral()  # type: ignore[call-arg]


# ---------------------------------------------------------------------------
# Dunder methods: int, str, repr
# ---------------------------------------------------------------------------


@pytest.mark.parametrize('value', [1, 4, 42, 1994, MAX])
def test_int_conversion(value):
    assert int(RomanNumeral(value)) == value


def test_str_returns_uppercase_numeral():
    assert str(RomanNumeral(42)) == 'XLII'


def test_repr_shows_class_and_value():
    assert repr(RomanNumeral(42)) == 'RomanNumeral(42)'


# ---------------------------------------------------------------------------
# Equality, ordering, hashing
# ---------------------------------------------------------------------------


def test_equal_values_are_equal():
    assert RomanNumeral(5) == RomanNumeral(5)


def test_different_values_are_not_equal():
    assert RomanNumeral(5) != RomanNumeral(6)
    assert not (RomanNumeral(5) == RomanNumeral(6))


def test_equality_with_plain_int_is_false():
    assert (RomanNumeral(5) == 5) is False
    assert (RomanNumeral(5) != 5) is True


def test_less_than():
    assert RomanNumeral(5) < RomanNumeral(6)
    assert not (RomanNumeral(6) < RomanNumeral(5))
    assert not (RomanNumeral(5) < RomanNumeral(5))


def test_greater_than_via_reflection():
    assert RomanNumeral(6) > RomanNumeral(5)
    assert not (RomanNumeral(5) > RomanNumeral(6))


def test_ordering_with_plain_int_raises():
    with pytest.raises(TypeError):
        RomanNumeral(5) < 6  # noqa: B015


def test_sorting_roman_numerals():
    values = [RomanNumeral(v) for v in (1994, 4, 42, 1)]
    assert [int(v) for v in sorted(values)] == [1, 4, 42, 1994]


def test_hash_matches_int_hash():
    assert hash(RomanNumeral(42)) == hash(42)


def test_equal_numerals_have_equal_hashes():
    assert hash(RomanNumeral(42)) == hash(RomanNumeral(42))


def test_usable_in_set_and_dict():
    s = {RomanNumeral(5), RomanNumeral(5), RomanNumeral(6)}
    assert len(s) == 2
    d = {RomanNumeral(10): 'ten'}
    assert d[RomanNumeral(10)] == 'ten'


# ---------------------------------------------------------------------------
# Immutability
# ---------------------------------------------------------------------------


def test_cannot_set_value_attribute():
    r = RomanNumeral(5)
    with pytest.raises(AttributeError):
        r._value = 10  # type: ignore[misc]


def test_set_value_attribute_exact_message():
    r = RomanNumeral(5)
    with pytest.raises(AttributeError) as exc_info:
        r._value = 10  # type: ignore[misc]
    assert str(exc_info.value) == "Cannot set the '_value' attribute."


def test_cannot_delete_value_attribute():
    r = RomanNumeral(5)
    with pytest.raises(AttributeError):
        del r._value


def test_delete_value_attribute_exact_message():
    r = RomanNumeral(5)
    with pytest.raises(AttributeError) as exc_info:
        del r._value
    assert str(exc_info.value) == "Cannot delete the '_value' attribute."


def test_cannot_set_arbitrary_attribute():
    r = RomanNumeral(5)
    with pytest.raises(AttributeError):
        r.other = 1  # type: ignore[attr-defined]


def test_cannot_delete_arbitrary_attribute():
    r = RomanNumeral(5)
    with pytest.raises(AttributeError):
        del r.other  # type: ignore[attr-defined]


def test_value_unchanged_after_failed_assignment():
    r = RomanNumeral(5)
    with pytest.raises(AttributeError):
        r._value = 10  # type: ignore[misc]
    assert int(r) == 5


def test_value_unchanged_after_failed_deletion():
    r = RomanNumeral(5)
    with pytest.raises(AttributeError):
        del r._value
    assert int(r) == 5


# ---------------------------------------------------------------------------
# to_uppercase / to_lowercase
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ('value', 'expected'),
    [
        (1, 'I'),
        (4, 'IV'),
        (9, 'IX'),
        (14, 'XIV'),
        (40, 'XL'),
        (42, 'XLII'),
        (90, 'XC'),
        (400, 'CD'),
        (900, 'CM'),
        (1994, 'MCMXCIV'),
        (2024, 'MMXXIV'),
        (3888, 'MMMDCCCLXXXVIII'),
        (MAX, 'MMMCMXCIX'),
    ],
)
def test_to_uppercase(value, expected):
    assert RomanNumeral(value).to_uppercase() == expected


@pytest.mark.parametrize(
    ('value', 'expected'),
    [
        (1, 'i'),
        (42, 'xlii'),
        (1994, 'mcmxciv'),
        (MAX, 'mmmcmxcix'),
    ],
)
def test_to_lowercase(value, expected):
    assert RomanNumeral(value).to_lowercase() == expected


def test_to_lowercase_is_lowercase_of_uppercase_for_all_values():
    for n in range(MIN, MAX + 1):
        r = RomanNumeral(n)
        assert r.to_lowercase() == r.to_uppercase().lower()


def test_to_uppercase_matches_reference_for_all_values():
    for n in range(MIN, MAX + 1):
        assert RomanNumeral(n).to_uppercase() == _reference_to_roman(n), n


# ---------------------------------------------------------------------------
# from_string: valid input
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ('text', 'value'),
    [
        ('I', 1),
        ('IV', 4),
        ('IX', 9),
        ('XIV', 14),
        ('XL', 40),
        ('XLII', 42),
        ('XC', 90),
        ('CD', 400),
        ('CM', 900),
        ('MCMXCIV', 1994),
        ('MMXXIV', 2024),
        ('MMMCMXCIX', MAX),
    ],
)
def test_from_string_uppercase(text, value):
    result = RomanNumeral.from_string(text)
    assert isinstance(result, RomanNumeral)
    assert int(result) == value


@pytest.mark.parametrize(
    ('text', 'value'),
    [
        ('i', 1),
        ('xlii', 42),
        ('mcmxciv', 1994),
        ('mmmcmxcix', MAX),
    ],
)
def test_from_string_lowercase(text, value):
    assert int(RomanNumeral.from_string(text)) == value


@pytest.mark.parametrize(
    ('text', 'value'),
    [
        ('MMMDCCCLXXXVIII', 3888),  # every thousands/hundreds/tens/ones section
        ('MMDCCLXXVII', 2777),  # runs of three in several sections
        ('DCCCXCIX', 899),  # hundreds section ends with XC/IX combinations
        ('CCCXXXIII', 333),  # runs of three in hundreds, tens, ones
        ('LXXXVIII', 88),  # tens run ending in ones run
        ('VIII', 8),  # V followed by three I's
        ('III', 3),  # exactly three I's, no V
        ('XXX', 30),  # exactly three X's, no L
        ('CCC', 300),  # exactly three C's, no D
    ],
)
def test_from_string_runs_and_following_items(text, value):
    assert int(RomanNumeral.from_string(text)) == value


def test_from_string_equals_constructed_value():
    assert RomanNumeral.from_string('XLII') == RomanNumeral(42)


def test_from_string_result_str_is_uppercase_canonical():
    assert str(RomanNumeral.from_string('xlii')) == 'XLII'


def test_from_string_accepts_all_canonical_numerals():
    for n in range(MIN, MAX + 1):
        text = _reference_to_roman(n)
        assert int(RomanNumeral.from_string(text)) == n, text


# ---------------------------------------------------------------------------
# from_string: invalid input
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    'text',
    [
        '',
        'IIII',  # non-canonical repetition
        'VV',
        'LL',
        'DD',
        'VX',
        'IC',  # subtractive pair not allowed
        'XM',
        'DM',  # D cannot precede M
        'CMM',
        'CCCC',
        'XXXX',  # four X's: tens loop must stop at three
        'LXXXX',  # four X's after a valid L prefix
        'MXXXX',  # four X's after a valid M prefix
        'CXXXX',  # four X's after a valid C prefix
        'IIX',
        'MCMXCIVI',  # trailing I after a complete valid numeral
        'MMMMM',
        'MMMMN',  # valid thousands prefix followed by a foreign letter
        'XYZ',
        'ABC',
        'N',
        ' XLII',
        'XLII ',
        'XL II',
        'XLIIX',
    ],
)
def test_from_string_invalid_raises(text):
    with pytest.raises(InvalidRomanNumeralError):
        RomanNumeral.from_string(text)


@pytest.mark.parametrize('text', ['XLii', 'Mcm', 'iV'])
def test_from_string_mixed_case_raises(text):
    with pytest.raises(InvalidRomanNumeralError):
        RomanNumeral.from_string(text)


@pytest.mark.parametrize('text', ['Ⅻ', 'ⅻ', 'XLIIé', 'ÍX'])
def test_from_string_non_ascii_raises(text):
    with pytest.raises(InvalidRomanNumeralError):
        RomanNumeral.from_string(text)


@pytest.mark.parametrize('value', [None, 42, 4.2, ['X'], b'XLII'])
def test_from_string_non_string_raises(value):
    with pytest.raises(InvalidRomanNumeralError):
        RomanNumeral.from_string(value)


def test_from_string_empty_string_raises_with_exact_message():
    with pytest.raises(InvalidRomanNumeralError) as exc_info:
        RomanNumeral.from_string('')
    assert str(exc_info.value) == 'Invalid Roman numeral: '


def test_from_string_too_large_raises_out_of_range():
    # Four leading M's form a well-formed prefix but exceed MAX.
    with pytest.raises(OutOfRangeError):
        RomanNumeral.from_string('MMMM')


def test_from_string_too_large_exact_message():
    with pytest.raises(OutOfRangeError) as exc_info:
        RomanNumeral.from_string('MMMM')
    assert str(exc_info.value) == (
        '4000 is out of range (must be between 1 and 3,999).'
    )


def test_from_string_invalid_error_message_contains_input():
    with pytest.raises(InvalidRomanNumeralError, match='XYZ'):
        RomanNumeral.from_string('XYZ')


def test_from_string_invalid_error_message_is_exact():
    with pytest.raises(InvalidRomanNumeralError) as exc_info:
        RomanNumeral.from_string('XYZ')
    assert str(exc_info.value) == 'Invalid Roman numeral: XYZ'


# ---------------------------------------------------------------------------
# Round trips
# ---------------------------------------------------------------------------


def test_round_trip_uppercase_for_all_values():
    for n in range(MIN, MAX + 1):
        text = RomanNumeral(n).to_uppercase()
        assert int(RomanNumeral.from_string(text)) == n, text


def test_round_trip_lowercase_for_all_values():
    for n in range(MIN, MAX + 1):
        text = RomanNumeral(n).to_lowercase()
        assert int(RomanNumeral.from_string(text)) == n, text


@pytest.mark.parametrize('value', [1, 42, 1994, MAX])
def test_str_round_trip(value):
    r = RomanNumeral(value)
    assert RomanNumeral.from_string(str(r)) == r
