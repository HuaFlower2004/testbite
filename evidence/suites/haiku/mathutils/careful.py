import math

import pytest

from mathutils import Bits, ceil, clamp, floor


VALID_CABLE_CSA = [1.5, 2.5, 4, 6, 10, 25, 35, 50]


# ---------------------------------------------------------------------------
# clamp
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "x, lower, upper, expected",
    [
        (1.0, 0, 5, 1.0),
        (-1.0, 0, 5, 0),
        (101.0, 0, 5, 5),
        (0, 0, 5, 0),
        (5, 0, 5, 5),
        (3, 3, 3, 3),
        (2, 1.5, 3.5, 2),
        (2.5, 1, 3, 2.5),
    ],
)
def test_clamp_with_bounds(x, lower, upper, expected):
    assert clamp(x, lower, upper) == expected


def test_clamp_upper_only_defaults_lower_to_negative_infinity():
    assert clamp(123, upper=5) == 5
    assert clamp(-123, upper=5) == -123


def test_clamp_lower_only_defaults_upper_to_positive_infinity():
    assert clamp(-123, lower=-5) == -5
    assert clamp(123, lower=-5) == 123


def test_clamp_no_bounds_returns_value_unchanged():
    assert clamp(42) == 42
    assert clamp(-3.5) == -3.5
    assert clamp(1e300) == 1e300


def test_clamp_infinite_values_are_handled():
    assert clamp(float("inf"), 0, 5) == 5
    assert clamp(float("-inf"), 0, 5) == 0


def test_clamp_result_always_within_bounds():
    for x in range(-20, 21):
        result = clamp(x, 0, 5)
        assert 0 <= result <= 5


def test_clamp_mixed_numeric_types_are_comparable():
    assert clamp(2, 1.5, 3.5) == 2
    assert clamp(4, 1.5, 3.5) == 3.5


def test_clamp_raises_when_upper_less_than_lower():
    with pytest.raises(ValueError, match="upper bound"):
        clamp(3, 5, 1)


# ---------------------------------------------------------------------------
# ceil
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "x, expected",
    [
        (3.5, 4),
        (-1.5, -1),
        (4, 4),
        (0, 0),
        (-0.5, 0),
    ],
)
def test_ceil_without_options_matches_math_ceil(x, expected):
    assert ceil(x) == expected
    assert ceil(x) == math.ceil(x)


def test_ceil_without_options_returns_int():
    assert isinstance(ceil(3.5), int)


@pytest.mark.parametrize(
    "x, expected",
    [
        (3.5, 4),
        (4, 4),
        (1.0, 1.5),
        (1.5, 1.5),
        (1.51, 2.5),
        (0, 1.5),
        (-100, 1.5),
        (50, 50),
        (49.9, 50),
    ],
)
def test_ceil_with_options_returns_smallest_option_gte_x(x, expected):
    assert ceil(x, options=VALID_CABLE_CSA) == expected


def test_ceil_with_options_raises_when_no_option_is_large_enough():
    with pytest.raises(ValueError, match="no ceil options"):
        ceil(50.0001, options=VALID_CABLE_CSA)
    with pytest.raises(ValueError, match="no ceil options"):
        ceil(100, options=VALID_CABLE_CSA)


def test_ceil_options_are_sorted_before_use():
    shuffled = [50, 1.5, 10, 4, 6, 2.5, 35, 25]
    assert ceil(3.5, options=shuffled) == 4
    assert ceil(0, options=shuffled) == 1.5


def test_ceil_does_not_mutate_options():
    options = [50, 1.5, 10, 4]
    snapshot = list(options)
    ceil(3.5, options=options)
    assert options == snapshot


def test_ceil_accepts_any_iterable_of_options():
    assert ceil(3.5, options=(1.5, 4, 10)) == 4
    assert ceil(3.5, options={1.5, 4, 10}) == 4


def test_ceil_with_empty_options_raises():
    with pytest.raises(ValueError):
        ceil(1, options=[])


# ---------------------------------------------------------------------------
# floor
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "x, expected",
    [
        (3.5, 3),
        (-1.5, -2),
        (4, 4),
        (0, 0),
    ],
)
def test_floor_without_options_matches_math_floor(x, expected):
    assert floor(x) == expected
    assert floor(x) == math.floor(x)


def test_floor_without_options_returns_int():
    assert isinstance(floor(3.5), int)


@pytest.mark.parametrize(
    "x, expected",
    [
        (3.5, 2.5),
        (2.5, 2.5),
        (2.4, 1.5),
        (2.6, 2.5),
        (1.5, 1.5),
        (4, 4),
        (100, 50),
        (50, 50),
    ],
)
def test_floor_with_options_returns_largest_option_lte_x(x, expected):
    assert floor(x, options=VALID_CABLE_CSA) == expected


def test_floor_with_options_raises_when_no_option_is_small_enough():
    with pytest.raises(ValueError, match="no floor options"):
        floor(1.49, options=VALID_CABLE_CSA)
    with pytest.raises(ValueError, match="no floor options"):
        floor(0, options=VALID_CABLE_CSA)


def test_floor_options_are_sorted_before_use():
    shuffled = [50, 1.5, 10, 4, 6, 2.5, 35, 25]
    assert floor(3.5, options=shuffled) == 2.5
    assert floor(100, options=shuffled) == 50


def test_floor_does_not_mutate_options():
    options = [50, 1.5, 10, 4]
    snapshot = list(options)
    floor(3.5, options=options)
    assert options == snapshot


def test_floor_with_empty_options_raises():
    with pytest.raises(ValueError):
        floor(1, options=[])


# ---------------------------------------------------------------------------
# Bits: construction
# ---------------------------------------------------------------------------

def test_bits_default_is_single_zero_bit():
    b = Bits()
    assert b.len == 1
    assert b.as_int() == 0
    assert b.as_bin() == "0"


@pytest.mark.parametrize(
    "value, length, expected_bin",
    [
        (0, 8, "00000000"),
        (5, 8, "00000101"),
        (5, 3, "101"),
        (255, 8, "11111111"),
        (1, 1, "1"),
        (0xABC, 12, "101010111100"),
    ],
)
def test_bits_from_int_with_explicit_length(value, length, expected_bin):
    b = Bits(value, length)
    assert b.len == length
    assert b.as_bin() == expected_bin


@pytest.mark.parametrize(
    "value, expected_len",
    [(1, 1), (5, 3), (8, 4), (255, 8), (256, 9)],
)
def test_bits_from_int_infers_minimal_length(value, expected_len):
    b = Bits(value)
    assert b.len == expected_len
    assert b.as_int() == value


def test_bits_value_too_large_for_length_raises():
    with pytest.raises(ValueError, match="cannot be represented"):
        Bits(8, 3)
    with pytest.raises(ValueError, match="cannot be represented"):
        Bits(1, 0)


def test_bits_negative_value_raises():
    with pytest.raises(ValueError, match="negative"):
        Bits(-1)


@pytest.mark.parametrize("bad", [1.0, None, 3j])
def test_bits_bad_type_raises_type_error(bad):
    with pytest.raises(TypeError):
        Bits(bad)


def test_bits_from_bin_string():
    b = Bits("101")
    assert b.len == 3
    assert b.as_int() == 5
    assert b.as_bin() == "101"


def test_bits_from_bin_string_keeps_leading_zeros():
    b = Bits("0001")
    assert b.len == 4
    assert b.as_int() == 1
    assert b.as_bin() == "0001"


def test_bits_from_empty_string_has_zero_length():
    b = Bits("")
    assert b.len == 0
    assert b.as_int() == 0
    assert b.as_bin() == ""


def test_bits_from_bytes_matches_string():
    assert Bits(b"101") == Bits("101")


def test_bits_from_list_of_bools():
    b = Bits([True, False, True])
    assert b == Bits("101")
    assert b.as_int() == 5


def test_bits_from_list_of_ints():
    assert Bits([1, 0, 1]) == Bits("101")


def test_bits_from_empty_list_has_zero_length():
    assert Bits([]) == Bits("")


def test_bits_from_hex_string_infers_bit_length_from_digits():
    b = Bits("0xff")
    assert b.len == 8
    assert b.as_int() == 255
    assert b.as_bin() == "11111111"


def test_bits_from_hex_string_keeps_leading_zero_nibble():
    b = Bits("0x0f")
    assert b.len == 8
    assert b.as_bin() == "00001111"


def test_bits_from_hex_string_with_explicit_length():
    b = Bits("0xff", 16)
    assert b.len == 16
    assert b.as_bin() == "0000000011111111"


def test_bits_explicit_length_too_small_for_hex_value_raises():
    with pytest.raises(ValueError, match="cannot be represented"):
        Bits("0xff", 4)


def test_bits_invalid_binary_string_raises():
    with pytest.raises(ValueError):
        Bits("12")


# ---------------------------------------------------------------------------
# Bits: indexing, slicing, len
# ---------------------------------------------------------------------------

def test_bits_len():
    assert len(Bits("1010")) == 4
    assert len(Bits(0, 8)) == 8
    assert len(Bits("")) == 0


def test_bits_positive_indexing_is_msb_first():
    b = Bits("1010")
    assert b[0] is True
    assert b[1] is False
    assert b[2] is True
    assert b[3] is False


def test_bits_negative_indexing():
    b = Bits("1010")
    assert b[-1] is False
    assert b[-2] is True
    assert b[-4] is True


def test_bits_index_returns_bool():
    b = Bits("10")
    assert isinstance(b[0], bool)
    assert isinstance(b[1], bool)


@pytest.mark.parametrize("index", [4, 100, -5])
def test_bits_out_of_range_index_raises(index):
    with pytest.raises(IndexError):
        Bits("1010")[index]


def test_bits_index_on_empty_raises():
    with pytest.raises(IndexError):
        Bits("")[0]


@pytest.mark.parametrize("key", ["a", 1.0, None])
def test_bits_bad_key_type_raises_type_error(key):
    with pytest.raises(TypeError):
        Bits("1010")[key]


def test_bits_slice_returns_bits_with_correct_contents():
    b = Bits("1010")
    assert isinstance(b[0:2], Bits)
    assert b[0:2] == Bits("10")
    assert b[1:] == Bits("010")
    assert b[:3] == Bits("101")


def test_bits_slice_preserves_leading_zeros_in_length():
    b = Bits("0001")
    sliced = b[:2]
    assert sliced.len == 2
    assert sliced.as_bin() == "00"


def test_bits_slice_reversal():
    assert Bits("0011")[::-1] == Bits("1100")


def test_bits_empty_slice_is_zero_length():
    b = Bits("1010")
    assert b[2:2].len == 0
    assert b[2:2].as_bin() == ""


# ---------------------------------------------------------------------------
# Bits: equality and hashing
# ---------------------------------------------------------------------------

def test_bits_equal_when_value_and_length_match():
    assert Bits("101") == Bits(5, 3)
    assert Bits("0xff") == Bits(255, 8)


def test_bits_not_equal_when_length_differs_even_if_value_matches():
    assert Bits("0101") != Bits("101")
    assert Bits(0, 8) != Bits(0, 4)


def test_bits_not_equal_when_value_differs():
    assert Bits("101") != Bits("100")


def test_bits_not_equal_to_plain_string_or_int():
    assert not (Bits("101") == "101")
    assert Bits("1") != "1"
    assert not (Bits(1) == 1)


def test_bits_equal_objects_have_equal_hashes():
    assert hash(Bits("101")) == hash(Bits(5, 3))


def test_bits_usable_in_sets_and_dicts():
    s = {Bits("101"), Bits(5, 3), Bits("110")}
    assert len(s) == 2
    assert Bits(5, 3) in s
    d = {Bits("1111"): "flags"}
    assert d[Bits(15, 4)] == "flags"


def test_bits_subclass_is_not_equal_to_base_class():
    class SubBits(Bits):
        pass

    assert not (SubBits("1") == Bits("1"))
    assert not (Bits("1") == SubBits("1"))


# ---------------------------------------------------------------------------
# Bits: bitwise and shift operators
# ---------------------------------------------------------------------------

def test_bits_or():
    assert Bits("1010") | Bits("0110") == Bits("1110")


def test_bits_and():
    assert Bits("101") & Bits("011") == Bits("001")


def test_bits_or_uses_max_length():
    result = Bits("1") | Bits("0000")
    assert result.len == 4
    assert result.as_bin() == "0001"


def test_bits_and_uses_max_length():
    result = Bits("1111") & Bits("11")
    assert result.len == 4
    assert result.as_bin() == "0011"


def test_bits_bitwise_with_non_bits_raises_type_error():
    with pytest.raises(TypeError):
        Bits("1") | 1
    with pytest.raises(TypeError):
        Bits("1") & 1


def test_bits_left_shift_grows_length():
    result = Bits("101") << 2
    assert result.len == 5
    assert result.as_bin() == "10100"


def test_bits_left_shift_by_zero_is_identity():
    assert Bits("1011") << 0 == Bits("1011")


def test_bits_right_shift_shrinks_length():
    result = Bits("1010") >> 1
    assert result.len == 3
    assert result.as_bin() == "101"


def test_bits_right_shift_to_zero_length():
    result = Bits("1010") >> 4
    assert result.len == 0
    assert result.as_bin() == ""


def test_bits_shift_and_mask_combination():
    # Extract the lowest nibble of an 8-bit value.
    value = Bits(0xAB, 8)
    low_nibble = value & Bits(0x0F, 8)
    assert low_nibble.as_int() == 0x0B


# ---------------------------------------------------------------------------
# Bits: conversions
# ---------------------------------------------------------------------------

def test_as_list():
    assert Bits("101").as_list() == [True, False, True]
    assert Bits("0010").as_list() == [False, False, True, False]
    assert Bits().as_list() == [False]
    assert Bits("").as_list() == []


def test_as_bin():
    assert Bits(5, 8).as_bin() == "00000101"
    assert Bits(0, 4).as_bin() == "0000"
    assert Bits("").as_bin() == ""


def test_as_int():
    assert Bits("101").as_int() == 5
    assert Bits(0, 8).as_int() == 0
    assert Bits(255, 8).as_int() == 255


@pytest.mark.parametrize(
    "value, length, expected_hex",
    [
        (255, 8, "FF"),
        (5, 8, "05"),
        (0, 8, "00"),
        (0x1234, 16, "1234"),
        (0xABC, 12, "0ABC"),
        (5, 3, "05"),
        (0, 1, "00"),
    ],
)
def test_as_hex_pads_to_whole_bytes(value, length, expected_hex):
    assert Bits(value, length).as_hex() == expected_hex


def test_as_hex_empty():
    assert Bits("").as_hex() == ""


def test_as_bytes():
    assert Bits(0x1234, 16).as_bytes() == b"\x12\x34"
    assert Bits(255, 8).as_bytes() == b"\xff"
    assert Bits(5, 3).as_bytes() == b"\x05"


def test_as_bytes_empty():
    assert Bits("").as_bytes() == b""


# ---------------------------------------------------------------------------
# Bits: alternate constructors
# ---------------------------------------------------------------------------

def test_from_list():
    assert Bits.from_list([True, False, True]) == Bits("101")
    assert Bits.from_list([1, 0, 1]) == Bits("101")


def test_from_bin():
    b = Bits.from_bin("1010")
    assert b == Bits("1010")
    assert b.as_bin() == "1010"


def test_from_hex_with_and_without_prefix():
    assert Bits.from_hex("ff") == Bits("0xff")
    assert Bits.from_hex("0xff") == Bits("0xff")


def test_from_hex_keeps_full_byte_length():
    b = Bits.from_hex("0f")
    assert b.len == 8
    assert b.as_bin() == "00001111"


def test_from_hex_accepts_bytes():
    assert Bits.from_hex(b"ff") == Bits("0xff")


def test_from_hex_empty_string():
    b = Bits.from_hex("")
    assert b.len == 0
    assert b == Bits("")


def test_from_int():
    assert Bits.from_int(5) == Bits(5)
    b = Bits.from_int(5, 8)
    assert b.len == 8
    assert b.as_bin() == "00000101"


def test_from_bytes():
    b = Bits.from_bytes(b"\x12\x34")
    assert b.len == 16
    assert b.as_bin() == "0001001000110100"


def test_from_bytes_single_zero_byte_keeps_8_bits():
    b = Bits.from_bytes(b"\x00")
    assert b.len == 8
    assert b.as_int() == 0


def test_from_bytes_empty():
    b = Bits.from_bytes(b"")
    assert b.len == 0


# ---------------------------------------------------------------------------
# Bits: round trips
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("value", range(0, 256, 17))
def test_round_trip_int_bin(value):
    b = Bits(value, 8)
    assert Bits.from_bin(b.as_bin()) == b
    assert b.as_int() == value


@pytest.mark.parametrize("value", range(0, 256, 17))
def test_round_trip_bytes(value):
    b = Bits(value, 8)
    assert Bits.from_bytes(b.as_bytes()) == b


@pytest.mark.parametrize("value", range(0, 256, 17))
def test_round_trip_hex(value):
    b = Bits(value, 8)
    assert Bits.from_hex(b.as_hex()) == b


@pytest.mark.parametrize("pattern", ["", "0", "1", "1010", "00001111", "11111111"])
def test_round_trip_list(pattern):
    b = Bits(pattern)
    assert Bits.from_list(b.as_list()) == b


# ---------------------------------------------------------------------------
# Bits: repr
# ---------------------------------------------------------------------------

def test_repr_shows_binary_contents():
    assert repr(Bits("101")) == "Bits('101')"


def test_repr_preserves_leading_zeros():
    assert repr(Bits(5, 8)) == "Bits('00000101')"


def test_repr_empty():
    assert repr(Bits("")) == "Bits('')"
