"""Test suite for the roman_numerals module."""

from __future__ import annotations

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

# ---------------------------------------------------------------------------
# Reference implementation (independent digit-based algorithm) used to verify
# the module's output across the full valid range.
# ---------------------------------------------------------------------------

_ONES = ('', 'I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX')
_TENS = ('', 'X', 'XX', 'XXX', 'XL', 'L', 'LX', 'LXX', 'LXXX', 'XC')
_HUNDREDS = ('', 'C', 'CC', 'CCC', 'CD', 'D', 'DC', 'DCC', 'DCCC', 'CM')
_ALPHABET = 'IVXLCDM'


def _reference_to_roman(n: int) -> str:
    thousands, rest = divmod(n, 1000)
    hundreds, rest = divmod(rest, 100)
    tens, ones = divmod(rest, 10)
    return 'M' * thousands + _HUNDREDS[hundreds] + _TENS[tens] + _ONES[ones]


# ---------------------------------------------------------------------------
# Sanity checks on the reference oracle itself
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ('value', 'expected'),
    [(1, 'I'), (4, 'IV'), (9, 'IX'), (40, 'XL'), (90, 'XC'),
     (400, 'CD'), (900, 'CM'), (1994, 'MCMXCIV'), (MAX, 'MMMCMXCIX')],
)
def test_reference_oracle_known_values(value, expected):
    assert _reference_to_roman(value) == expected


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


def test_version_string_matches_version_info():
    assert roman_numerals.__version__ == '.'.join(
        str(part) for part in roman_numerals.version_info
    )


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


def test_invalid_roman_numeral_error_message_includes_value():
    err = InvalidRomanNumeralError('ABC')
    assert 'Invalid Roman numeral: ABC' in str(err)


def test_invalid_roman_numeral_error_accepts_extra_args():
    err = InvalidRomanNumeralError('ABC', 'extra')
    assert 'extra' in err.args


def test_out_of_range_message_includes_value_and_bounds():
    with pytest.raises(OutOfRangeError, match=r'^4000 is out of range') as exc_info:
        RomanNumeral(4000)
    assert 'between 1 and 3,999' in str(exc_info.value)


def test_type_error_message_names_offending_type():
    with pytest.raises(TypeError, match=r"not 'str'"):
        RomanNumeral('42')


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


@pytest.mark.parametrize('value', ['1', '42', 1.0, 3.5, None, [1], (1,)])
def test_construct_non_int_raises_type_error(value):
    with pytest.raises(TypeError):
        RomanNumeral(value)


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


def test_construct_every_value_in_range_is_accepted():
    for n in range(MIN, MAX + 1):
        assert int(RomanNumeral(n)) == n


# ---------------------------------------------------------------------------
# Dunder methods: int, str, repr
# ---------------------------------------------------------------------------


@pytest.mark.parametrize('value', [1, 4, 42, 1994, MAX])
def test_int_conversion(value):
    result = int(RomanNumeral(value))
    assert result == value
    assert type(result) is int


@pytest.mark.parametrize(
    ('value', 'expected'),
    [(1, 'I'), (42, 'XLII'), (1994, 'MCMXCIV'), (MAX, 'MMMCMXCIX')],
)
def test_str_returns_uppercase_numeral(value, expected):
    assert str(RomanNumeral(value)) == expected


@pytest.mark.parametrize('value', [1, 42, 1994, MAX])
def test_repr_shows_class_and_value(value):
    assert repr(RomanNumeral(value)) == f'RomanNumeral({value})'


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


def test_equality_with_other_types_is_false():
    assert (RomanNumeral(5) == '5') is False
    assert (RomanNumeral(5) == 'V') is False
    assert (RomanNumeral(5) == None) is False  # noqa: E711


def test_less_than():
    assert RomanNumeral(5) < RomanNumeral(6)
    assert not (RomanNumeral(6) < RomanNumeral(5))
    assert not (RomanNumeral(5) < RomanNumeral(5))


def test_greater_than_via_reflection():
    assert RomanNumeral(6) > RomanNumeral(5)
    assert not (RomanNumeral(5) > RomanNumeral(6))
    assert not (RomanNumeral(5) > RomanNumeral(5))


def test_ordering_with_plain_int_raises():
    with pytest.raises(TypeError):
        RomanNumeral(5) < 6  # noqa: B015


def test_ordering_is_consistent_with_int_ordering_for_all_pairs_sample():
    values = list(range(MIN, MAX + 1, 97))
    for a, b in itertools.product(values, repeat=2):
        assert (RomanNumeral(a) < RomanNumeral(b)) == (a < b)
        assert (RomanNumeral(a) == RomanNumeral(b)) == (a == b)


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
# Immutability and storage
# ---------------------------------------------------------------------------


def test_instances_have_no_dict():
    assert not hasattr(RomanNumeral(5), '__dict__')


def test_cannot_set_value_attribute():
    r = RomanNumeral(5)
    with pytest.raises(AttributeError):
        r._value = 10  # type: ignore[misc]


def test_cannot_delete_value_attribute():
    r = RomanNumeral(5)
    with pytest.raises(AttributeError):
        del r._value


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


# ---------------------------------------------------------------------------
# to_uppercase / to_lowercase
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ('value', 'expected'),
    [
        (1, 'I'),
        (4, 'IV'),
        (5, 'V'),
        (9, 'IX'),
        (10, 'X'),
        (14, 'XIV'),
        (40, 'XL'),
        (42, 'XLII'),
        (50, 'L'),
        (90, 'XC'),
        (100, 'C'),
        (400, 'CD'),
        (500, 'D'),
        (900, 'CM'),
        (1000, 'M'),
        (1994, 'MCMXCIV'),
        (2024, 'MMXXIV'),
        (3888, 'MMMDCCCLXXXVIII'),
        (MAX, 'MMMCMXCIX'),
    ],
)
def test_to_uppercase(value, expected):
    result = RomanNumeral(value).to_uppercase()
    assert isinstance(result, str)
    assert result == expected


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
    result = RomanNumeral(value).to_lowercase()
    assert isinstance(result, str)
    assert result == expected


def test_to_lowercase_is_lowercase_of_uppercase_for_all_values():
    for n in range(MIN, MAX + 1):
        r = RomanNumeral(n)
        assert r.to_lowercase() == r.to_uppercase().lower(), n


def test_to_uppercase_matches_reference_for_all_values():
    for n in range(MIN, MAX + 1):
        assert RomanNumeral(n).to_uppercase() == _reference_to_roman(n), n


def test_to_lowercase_matches_reference_for_all_values():
    for n in range(MIN, MAX + 1):
        assert RomanNumeral(n).to_lowercase() == _reference_to_roman(n).lower(), n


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


def test_from_string_equals_constructed_value():
    assert RomanNumeral.from_string('XLII') == RomanNumeral(42)


def test_from_string_result_str_is_uppercase_canonical():
    assert str(RomanNumeral.from_string('xlii')) == 'XLII'


def test_from_string_accepts_all_canonical_numerals():
    for n in range(MIN, MAX + 1):
        text = _reference_to_roman(n)
        assert int(RomanNumeral.from_string(text)) == n, text


def test_from_string_accepts_all_canonical_lowercase_numerals():
    for n in range(MIN, MAX + 1):
        text = _reference_to_roman(n).lower()
        assert int(RomanNumeral.from_string(text)) == n, text


def test_from_string_is_positional_only():
    with pytest.raises(TypeError):
        RomanNumeral.from_string(string='XLII')  # type: ignore[call-arg]


# ---------------------------------------------------------------------------
# from_string: invalid input
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    'text',
    [
        '',
        'IIII',  # non-canonical repetition
        'XXXX',
        'CCCC',
        'VV',
        'LL',
        'DD',
        'VX',
        'VIV',
        'IXI',
        'LXL',
        'XCX',
        'CMC',
        'CDC',
        'VL',
        'LC',
        'IC',  # subtractive pair not allowed
        'IL',
        'IM',
        'XD',
        'LD',
        'VM',
        'XM',
        'DM',  # D cannot precede M
        'CMM',
        'IIX',
        'MCMXCIVI',
        'MMMMM',
        'MDM',
        'DCM',
        'XYZ',
        'N',
        '1',
        'X1',
        '-X',
        'X.',
        ' XLII',
        'XLII ',
        'XL II',
        'XL\n',
        '\tXL',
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


def test_from_string_too_large_raises_out_of_range():
    # Four leading M's form a well-formed prefix but exceed MAX.
    with pytest.raises(OutOfRangeError):
        RomanNumeral.from_string('MMMM')


def test_from_string_invalid_error_message_contains_input():
    with pytest.raises(InvalidRomanNumeralError, match='XYZ'):
        RomanNumeral.from_string('XYZ')


def test_from_string_accepts_only_canonical_forms_exhaustively():
    # Every short string over the numeral alphabet is either rejected, or it
    # is accepted and must be exactly the canonical form of its value.
    for length in range(1, 6):
        for letters in itertools.product(_ALPHABET, repeat=length):
            for text in (''.join(letters), ''.join(letters).lower()):
                try:
                    result = RomanNumeral.from_string(text)
                except (InvalidRomanNumeralError, OutOfRangeError):
                    continue
                assert result.to_uppercase() == text.upper(), text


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
