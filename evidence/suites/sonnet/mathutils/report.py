import math

import pytest

from mathutils import Bits, ceil, clamp, floor

CABLE_SIZES = [1.5, 2.5, 4, 6, 10, 25, 35, 50]


# clamp

@pytest.mark.parametrize(
    "x, lower, upper, expected",
    [
        (3, 0, 5, 3),
        (-1.0, 0, 5, 0),
        (101.0, 0, 5, 5),
        (0, 0, 5, 0),
        (5, 0, 5, 5),
        (7, 2, 2, 2),
        (-7, 2, 2, 2),
        (2.5, 2, 3, 2.5),
        ("m", "a", "k", "k"),
    ],
)
def test_clamp(x, lower, upper, expected):
    assert clamp(x, lower, upper) == expected


def test_clamp_preserves_type_of_in_range_value():
    result = clamp(1.0, 0, 5)
    assert result == 1.0
    assert type(result) is float


def test_clamp_default_bounds():
    assert clamp(123) == 123
    assert clamp(123, upper=5) == 5
    assert clamp(-123, lower=5) == 5
    assert clamp(float("inf")) == float("inf")


def test_clamp_rejects_inverted_bounds():
    with pytest.raises(ValueError, match="upper bound"):
        clamp(1, lower=5, upper=0)


# ceil and floor

@pytest.mark.parametrize("x", [-2.5, -1, 0, 0.1, 3, 3.9])
def test_ceil_and_floor_without_options_match_math(x):
    assert ceil(x) == math.ceil(x)
    assert floor(x) == math.floor(x)


@pytest.mark.parametrize(
    "x, expected",
    [(0, 1.5), (1.5, 1.5), (3.5, 4), (4, 4), (4.1, 6), (50, 50)],
)
def test_ceil_with_options(x, expected):
    assert ceil(x, options=CABLE_SIZES) == expected


@pytest.mark.parametrize(
    "x, expected",
    [(1.5, 1.5), (2.5, 2.5), (3.5, 2.5), (4, 4), (50, 50), (100, 50)],
)
def test_floor_with_options(x, expected):
    assert floor(x, options=CABLE_SIZES) == expected


@pytest.mark.parametrize("func, expected", [(ceil, 5), (floor, 3)])
def test_options_may_be_unsorted_iterable_and_are_not_mutated(func, expected):
    options = [5, 1, 3]
    assert func(4, options=options) == expected
    assert func(4, options=iter(options)) == expected
    assert options == [5, 1, 3]


def test_floor_sorts_unsorted_options():
    assert floor(5, options=[5, 1, 3]) == 5


@pytest.mark.parametrize(
    "func, x, options",
    [
        (ceil, 51, CABLE_SIZES),
        (floor, 1, CABLE_SIZES),
        (ceil, 1, []),
        (floor, 1, []),
    ],
)
def test_no_matching_option_raises(func, x, options):
    with pytest.raises(ValueError, match="options"):
        func(x, options=options)


# Bits construction

# Mutant 1340a1 (`if type(val) is not int:` -> `if True:`) is equivalent:
# for an exact int every conversion inside the branch is skipped and the
# inner type check passes, so no test can tell the two apart.
@pytest.mark.parametrize(
    "value, expected_int, expected_len",
    [
        (0, 0, 1),
        (1, 1, 1),
        (5, 5, 3),
        ("", 0, 0),
        ("0", 0, 1),
        ("0010", 2, 4),
        (b"101", 5, 3),
        ("0x0F", 15, 8),
        (b"0x1f", 31, 8),
        ([], 0, 0),
        ([True, False, True], 5, 3),
        ([0, 1, 1], 3, 3),
    ],
)
def test_construction(value, expected_int, expected_len):
    bits = Bits(value)
    assert bits.as_int() == expected_int
    assert len(bits) == expected_len


def test_default_construction():
    assert Bits() == Bits("0")


@pytest.mark.parametrize("value", [5, "101", "0x5"])
def test_explicit_length(value):
    assert Bits(value, 8).as_bin() == "00000101"


@pytest.mark.parametrize("value", [1.5, None, True, (1, 0), bytearray(b"1")])
def test_bad_type_raises(value):
    with pytest.raises(TypeError, match="bad type"):
        Bits(value)


@pytest.mark.parametrize("value", [-1, "-1"])
def test_negative_value_raises(value):
    with pytest.raises(ValueError, match="negative"):
        Bits(value)


@pytest.mark.parametrize("value, length", [(4, 2), (1, 0), ("111", 2)])
def test_value_too_large_for_length_raises(value, length):
    with pytest.raises(ValueError, match="cannot be represented"):
        Bits(value, length)


@pytest.mark.parametrize("value", ["102", "abc", "0x", "0xZZ"])
def test_malformed_string_raises(value):
    with pytest.raises(ValueError):
        Bits(value)


# Bits sequence behavior

@pytest.mark.parametrize(
    "index, expected",
    [(0, True), (1, False), (2, True), (3, True), (-1, True), (-3, False), (-4, True)],
)
def test_integer_indexing(index, expected):
    assert Bits("1011")[index] is expected


@pytest.mark.parametrize("index", [4, -5])
def test_index_out_of_range(index):
    with pytest.raises(IndexError):
        Bits("1011")[index]


@pytest.mark.parametrize("index", ["0", 1.0, None, True])
def test_bad_index_type(index):
    with pytest.raises(TypeError):
        Bits("1011")[index]


@pytest.mark.parametrize(
    "key, expected",
    [
        (slice(None), "00101"),
        (slice(0, 2), "00"),
        (slice(2, None), "101"),
        (slice(None, None, -1), "10100"),
        (slice(None, None, 2), "011"),
        (slice(3, 3), ""),
    ],
)
def test_slicing(key, expected):
    assert Bits("00101")[key] == Bits(expected)


def test_iteration():
    assert list(Bits("010")) == [False, True, False]


# Bits comparison and operators

def test_equality_and_hash():
    assert Bits("0101") == Bits(5, 4)
    assert hash(Bits("0101")) == hash(Bits(5, 4))
    assert Bits("101") != Bits("0101")
    assert Bits("101") != Bits("100")


@pytest.mark.parametrize("other", [5, "101", [True, False, True], None])
def test_not_equal_to_other_types(other):
    assert Bits("101") != other


def test_or_and_use_longer_length():
    left = Bits("1100")
    right = Bits("001010")
    assert left | right == Bits("001110")
    assert left & right == Bits("001000")
    assert left == Bits("1100")
    assert right == Bits("001010")


def test_or_with_other_type_raises():
    with pytest.raises(TypeError):
        Bits("1") | 1


def test_and_with_other_type_raises():
    with pytest.raises(TypeError):
        Bits("1") & 1


@pytest.mark.parametrize("shift, expected", [(0, "0101"), (2, "010100")])
def test_left_shift(shift, expected):
    assert Bits("0101") << shift == Bits(expected)


@pytest.mark.parametrize("shift, expected", [(0, "0101"), (1, "010"), (4, "")])
def test_right_shift(shift, expected):
    assert Bits("0101") >> shift == Bits(expected)


def test_no_arbitrary_attributes():
    with pytest.raises(AttributeError):
        Bits("1").extra = 1


# Bits conversions

def test_as_list_and_from_list():
    values = [False, True, True, False]
    assert Bits.from_list(values).as_list() == values
    assert Bits("").as_list() == []


def test_as_bin_and_from_bin():
    assert Bits.from_bin("00110").as_bin() == "00110"
    assert Bits("").as_bin() == ""


@pytest.mark.parametrize(
    "bits, expected",
    [
        (Bits(""), ""),
        (Bits("1"), "01"),
        (Bits("11111111"), "FF"),
        (Bits("100000000"), "0100"),
        (Bits(10, 12), "000A"),
        (Bits(10, 16), "000A"),
    ],
)
def test_as_hex_pads_to_whole_bytes(bits, expected):
    assert bits.as_hex() == expected


@pytest.mark.parametrize(
    "value, expected_int, expected_len",
    [
        ("", 0, 0),
        (b"", 0, 0),
        ("0A", 10, 8),
        ("0x0A", 10, 8),
        (b"abc", 0xABC, 12),
    ],
)
def test_from_hex(value, expected_int, expected_len):
    bits = Bits.from_hex(value)
    assert bits.as_int() == expected_int
    assert len(bits) == expected_len


def test_from_int():
    assert Bits.from_int(3) == Bits("11")
    assert Bits.from_int(3, 4) == Bits("0011")


@pytest.mark.parametrize("data", [b"", b"\x00", b"\x00\xff", b"hello"])
def test_bytes_round_trip(data):
    bits = Bits.from_bytes(data)
    assert len(bits) == len(data) * 8
    assert bits.as_bytes() == data


def test_as_bytes_pads_partial_byte():
    assert Bits("101").as_bytes() == b"\x05"


def test_repr():
    assert repr(Bits("0101")) == "Bits('0101')"
    assert repr(Bits("")) == "Bits('')"


def test_subclass_factories_and_repr():
    class MyBits(Bits):
        pass

    bits = MyBits.from_hex("01")
    assert type(bits) is MyBits
    assert repr(bits) == "MyBits('00000001')"
