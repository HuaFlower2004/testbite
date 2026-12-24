# Note on the nine survivors in the testbite report: from reading the code (nothing
# was run), none can change behaviour for ordinary ``str`` input, so no test was
# added for them and the tests below are unchanged. The score should stay at 93%.
#
# 612b69 (S1): without ``not string``, an empty string is neither upper nor lower
#     case, so it still raises InvalidRomanNumeralError with the same message.
#     Only a contrived ``str`` subclass with its own truth value could differ,
#     and that is not a documented behaviour worth pinning down.
# c6d0ac (S2): the parser never consumes a character outside IVXLCDM, so such
#     input reaches the final ``raise``, with the same exception and message.
# ea8e8a, d69faa, 4d9095, 9ef8f2 (S3, S5, S7, S9): when a loop reaches ``break``,
#     ``idx`` has not moved. With ``continue``, the remaining iterations test the
#     same character, fail again, and change nothing.
# 970c12, 9e263b, 2ab79d (S4, S6, S8): these early returns are shortcuts. Once all
#     input is consumed, later slices are empty and match nothing, so the final
#     ``return cls(result)`` returns the same value.

import sys

import pytest

import roman_numerals
from roman_numerals import (
    MAX,
    MIN,
    InvalidRomanNumeralError,
    OutOfRangeError,
    RomanNumeral,
)


def _expected_numeral(number):
    """Independent digit-table implementation used as a test oracle."""
    thousands = ('', 'M', 'MM', 'MMM')
    hundreds = ('', 'C', 'CC', 'CCC', 'CD', 'D', 'DC', 'DCC', 'DCCC', 'CM')
    tens = ('', 'X', 'XX', 'XXX', 'XL', 'L', 'LX', 'LXX', 'LXXX', 'XC')
    ones = ('', 'I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX')
    return (
        thousands[number // 1000]
        + hundreds[number // 100 % 10]
        + tens[number // 10 % 10]
        + ones[number % 10]
    )


KNOWN_VALUES = [
    (1, 'I'),
    (3, 'III'),
    (4, 'IV'),
    (5, 'V'),
    (8, 'VIII'),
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
    (1666, 'MDCLXVI'),
    (1994, 'MCMXCIV'),
    (2024, 'MMXXIV'),
    (3000, 'MMM'),
    (3888, 'MMMDCCCLXXXVIII'),
    (3999, 'MMMCMXCIX'),
]


class MySubclass(RomanNumeral):
    pass


class IntSubclass(int):
    pass


def test_module_metadata():
    assert roman_numerals.__version__ == '4.1.0'
    assert roman_numerals.version_info == (4, 1, 0)
    assert set(roman_numerals.__all__) == {
        'MAX',
        'MIN',
        'InvalidRomanNumeralError',
        'OutOfRangeError',
        'RomanNumeral',
    }


def test_limits():
    assert MIN == 1
    assert MAX == 3999


def test_exception_hierarchy():
    assert issubclass(OutOfRangeError, TypeError)
    assert issubclass(InvalidRomanNumeralError, ValueError)


def test_invalid_numeral_error_message_and_extra_args():
    error = InvalidRomanNumeralError('ABC', 'extra')
    assert error.args == ('Invalid Roman numeral: ABC', 'extra')


@pytest.mark.parametrize('value', [MIN, 2, 42, MAX - 1, MAX])
def test_construct_valid(value):
    assert int(RomanNumeral(value)) == value


@pytest.mark.parametrize('value', [-1000, -1, 0, 4000, 10**20])
def test_construct_out_of_range(value):
    with pytest.raises(OutOfRangeError, match='is out of range'):
        RomanNumeral(value)


@pytest.mark.parametrize(
    'value', [1.0, '1', None, True, False, [1], IntSubclass(5)]
)
def test_construct_wrong_type(value):
    with pytest.raises(TypeError, match='argument must be an integer') as exc_info:
        RomanNumeral(value)
    assert exc_info.type is TypeError
    assert repr(type(value).__qualname__) in str(exc_info.value)


def test_constructor_argument_is_positional_only():
    with pytest.raises(TypeError):
        RomanNumeral(value=1)


@pytest.mark.parametrize(('value', 'text'), KNOWN_VALUES)
def test_known_conversions(value, text):
    numeral = RomanNumeral(value)
    assert numeral.to_uppercase() == text
    assert numeral.to_lowercase() == text.lower()
    assert str(numeral) == text
    assert int(RomanNumeral.from_string(text)) == value
    assert int(RomanNumeral.from_string(text.lower())) == value


def test_every_value_converts_and_round_trips():
    for value in range(MIN, MAX + 1):
        text = _expected_numeral(value)
        numeral = RomanNumeral(value)
        assert numeral.to_uppercase() == text
        assert numeral.to_lowercase() == text.lower()
        assert int(RomanNumeral.from_string(text)) == value
        assert int(RomanNumeral.from_string(text.lower())) == value


@pytest.mark.parametrize(
    'text',
    [
        '',
        ' ',
        ' X',
        'X ',
        'X\n',
        'X\0',
        'A',
        'XA',
        'X1',
        '10',
        '-X',
        'Xi',
        'mcM',
        'Ⅻ',
        'ⅹ',
        'Х',  # Cyrillic capital Ha
        'IIII',
        'VV',
        'VX',
        'IL',
        'IC',
        'ID',
        'IM',
        'XXXX',
        'LL',
        'XD',
        'XM',
        'CCCC',
        'DD',
        'IIV',
        'IXI',
        'IVI',
        'XCX',
        'XLX',
        'CMC',
        'CDC',
        'CMCM',
        'IXIX',
        'IM',
        'MMMMM',
        'iiii',
    ],
)
def test_from_string_invalid(text):
    with pytest.raises(InvalidRomanNumeralError) as exc_info:
        RomanNumeral.from_string(text)
    assert str(exc_info.value) == f'Invalid Roman numeral: {text}'


@pytest.mark.parametrize('value', [None, 0, 12, b'X', ['X']])
def test_from_string_non_string(value):
    with pytest.raises(InvalidRomanNumeralError):
        RomanNumeral.from_string(value)


@pytest.mark.parametrize('text', ['MMMM', 'mmmm', 'MMMMI', 'MMMMCMXCIX'])
def test_from_string_above_maximum(text):
    with pytest.raises(OutOfRangeError):
        RomanNumeral.from_string(text)


def test_repr():
    assert repr(RomanNumeral(42)) == 'RomanNumeral(42)'
    assert repr(MySubclass(42)) == 'MySubclass(42)'


def test_subclass_from_string_returns_subclass():
    numeral = MySubclass.from_string('XLII')
    assert type(numeral) is MySubclass
    assert int(numeral) == 42


def test_equality():
    assert RomanNumeral(5) == RomanNumeral(5)
    assert RomanNumeral(5) != RomanNumeral(6)
    assert RomanNumeral(5) == MySubclass(5)


@pytest.mark.parametrize('other', [5, 'V', None])
def test_not_equal_to_other_types(other):
    numeral = RomanNumeral(5)
    assert numeral != other
    assert numeral.__eq__(other) is NotImplemented


def test_ordering():
    assert RomanNumeral(1) < RomanNumeral(2)
    assert RomanNumeral(2) > RomanNumeral(1)
    assert not RomanNumeral(2) < RomanNumeral(2)
    values = [RomanNumeral(n) for n in (10, 1, 5)]
    assert [int(n) for n in sorted(values)] == [1, 5, 10]


def test_ordering_with_other_type():
    numeral = RomanNumeral(5)
    assert numeral.__lt__(6) is NotImplemented
    with pytest.raises(TypeError):
        numeral < 6


def test_hash():
    assert hash(RomanNumeral(42)) == hash(RomanNumeral(42)) == hash(42)
    assert len({RomanNumeral(1), RomanNumeral(1), RomanNumeral(2)}) == 2


def test_value_cannot_be_set():
    numeral = RomanNumeral(5)
    with pytest.raises(AttributeError, match="Cannot set the '_value' attribute"):
        numeral._value = 6
    assert int(numeral) == 5


def test_value_cannot_be_deleted():
    numeral = RomanNumeral(5)
    with pytest.raises(AttributeError, match="Cannot delete the '_value' attribute"):
        del numeral._value
    assert int(numeral) == 5


def test_slots_prevent_new_attributes():
    numeral = RomanNumeral(5)
    with pytest.raises(AttributeError):
        numeral.other = 1
    with pytest.raises(AttributeError):
        del numeral.other


def test_subclass_can_set_and_delete_other_attributes():
    numeral = MySubclass(5)
    numeral.other = 1
    assert numeral.other == 1
    del numeral.other
    assert not hasattr(numeral, 'other')


def test_prefix_strings_are_interned():
    for _, upper, lower in roman_numerals._ROMAN_NUMERAL_PREFIXES:
        assert upper is sys.intern(upper)
        assert lower is sys.intern(lower)
