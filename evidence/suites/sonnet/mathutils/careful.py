import pytest

import mathutils
from mathutils import Bits, ceil, clamp, floor

CABLE_SIZES = [1.5, 2.5, 4, 6, 10, 25, 35, 50]


# ---------------------------------------------------------------------------
# clamp
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "x, lower, upper, expected",
    [
        (3, 0, 5, 3),
        (-1.0, 0, 5, 0),
        (101.0, 0, 5, 5),
        (0, 0, 5, 0),
        (5, 0, 5, 5),
        (-10, -5, -1, -5),
        (0, -5, -1, -1),
        (2.5, 2.6, 3.0, 2.6),
        (7, 4, 4, 4),
        (1, 4, 4, 4),
        ("a", "b", "d", "b"),
        ("z", "b", "d", "d"),
    ],
)
def test_clamp(x, lower, upper, expected):
    assert clamp(x, lower, upper) == expected


def test_clamp_default_bounds():
    assert clamp(10**100) == 10**100
    assert clamp(-10**100) == -10**100
    assert clamp(float("inf")) == float("inf")
    assert clamp(float("-inf")) == float("-inf")


def test_clamp_single_bound():
    assert clamp(123, upper=5) == 5
    assert clamp(-123, upper=5) == -123
    assert clamp(-123, lower=5) == 5
    assert clamp(123, lower=5) == 123


def test_clamp_inverted_bounds_raises():
    with pytest.raises(ValueError, match="upper bound"):
        clamp(1, lower=5, upper=4)


# ---------------------------------------------------------------------------
# ceil / floor
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "x, expected_floor, expected_ceil",
    [
        (3.2, 3, 4),
        (3.8, 3, 4),
        (-3.2, -4, -3),
        (-3.8, -4, -3),
        (5.0, 5, 5),
        (0, 0, 0),
    ],
)
def test_floor_and_ceil_without_options(x, expected_floor, expected_ceil):
    low = floor(x)
    high = ceil(x)
    assert (low, high) == (expected_floor, expected_ceil)
    assert type(low) is int
    assert type(high) is int


@pytest.mark.parametrize(
    "x, expected",
    [
        (-100, 1.5),
        (1.5, 1.5),
        (1.6, 2.5),
        (3.5, 4),
        (4, 4),
        (4.1, 6),
        (49, 50),
        (50, 50),
    ],
)
def test_ceil_with_options(x, expected):
    assert ceil(x, options=CABLE_SIZES) == expected


@pytest.mark.parametrize(
    "x, expected",
    [
        (1.5, 1.5),
        (1.6, 1.5),
        (2.5, 2.5),
        (3.5, 2.5),
        (4, 4),
        (5.9, 4),
        (50, 50),
        (1000, 50),
    ],
)
def test_floor_with_options(x, expected):
    assert floor(x, options=CABLE_SIZES) == expected


@pytest.mark.parametrize("func, expected", [(ceil, 20), (floor, 10)])
def test_options_unsorted_are_handled_and_not_mutated(func, expected):
    options = [30, 10, 20]
    assert func(15, options) == expected
    assert options == [30, 10, 20]


@pytest.mark.parametrize("func, expected", [(ceil, 20), (floor, 10)])
def test_options_accept_any_iterable(func, expected):
    assert func(15, options=(n for n in [30, 10, 20])) == expected


@pytest.mark.parametrize("x, options", [(51, CABLE_SIZES), (1, [])])
def test_ceil_no_suitable_option(x, options):
    with pytest.raises(ValueError, match="no ceil options"):
        ceil(x, options=options)


@pytest.mark.parametrize("x, options", [(1.4, CABLE_SIZES), (1, [])])
def test_floor_no_suitable_option(x, options):
    with pytest.raises(ValueError, match="no floor options"):
        floor(x, options=options)


# ---------------------------------------------------------------------------
# Bits: construction
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "args, value, length",
    [
        ((), 0, 1),
        ((0,), 0, 1),
        ((1,), 1, 1),
        ((5,), 5, 3),
        ((8,), 8, 4),
        ((5, 8), 5, 8),
        ((7, 3), 7, 3),
        ((0, 0), 0, 0),
        (("",), 0, 0),
        (("0",), 0, 1),
        (("00101",), 5, 5),
        (("101", 8), 5, 8),
        (("", 4), 0, 4),
        (("0xff",), 255, 8),
        (("0x000F",), 15, 16),
        (("0xf", 12), 15, 12),
        ((b"0101",), 5, 4),
        ((b"0x0a",), 10, 8),
        (([],), 0, 0),
        (([False, True, False, True],), 5, 4),
        (([1, 0, None, "yes", ""],), 18, 5),
        (([True, False], 6), 2, 6),
    ],
)
def test_bits_construction(args, value, length):
    bits = Bits(*args)
    assert bits.val == value
    assert bits.as_int() == value
    assert bits.len == length
    assert len(bits) == length


@pytest.mark.parametrize("bad", [1.5, None, (1, 0), {1}, bytearray(b"1"), True])
def test_bits_bad_type(bad):
    with pytest.raises(TypeError, match="bad type"):
        Bits(bad)


def test_bits_negative_value():
    with pytest.raises(ValueError, match="negative"):
        Bits(-1)


@pytest.mark.parametrize(
    "args", [(8, 3), (1, 0), (256, 8), ("111", 2), ("0x100", 8)]
)
def test_bits_value_too_large_for_length(args):
    with pytest.raises(ValueError, match="cannot be represented"):
        Bits(*args)


@pytest.mark.parametrize("bad", ["102", "abc", "0xzz"])
def test_bits_malformed_string(bad):
    with pytest.raises(ValueError):
        Bits(bad)


def test_bits_has_no_instance_dict():
    with pytest.raises(AttributeError):
        Bits("1").extra = 1


# ---------------------------------------------------------------------------
# Bits: indexing
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "index, expected",
    [
        (0, False),
        (1, True),
        (2, True),
        (3, False),
        (4, True),
        (-1, True),
        (-2, False),
        (-5, False),
    ],
)
def test_bits_getitem_int(index, expected):
    assert Bits("01101")[index] is expected


@pytest.mark.parametrize("index", [5, 6, -6, -100])
def test_bits_getitem_out_of_range(index):
    with pytest.raises(IndexError):
        Bits("01101")[index]


@pytest.mark.parametrize(
    "key, expected",
    [
        (slice(1, 4), "101"),
        (slice(None, 2), "11"),
        (slice(-2, None), "00"),
        (slice(3, None), "100"),
        (slice(None, None, 2), "100"),
        (slice(None, None, -1), "001011"),
        (slice(None), "110100"),
        (slice(2, 2), ""),
    ],
)
def test_bits_getitem_slice(key, expected):
    result = Bits("110100")[key]
    assert type(result) is Bits
    assert result.as_bin() == expected
    assert len(result) == len(expected)


@pytest.mark.parametrize("key", ["0", 1.0, None, (0, 1), True])
def test_bits_getitem_bad_key(key):
    with pytest.raises(TypeError):
        Bits("11")[key]


def test_bits_iteration():
    assert list(Bits("0110")) == [False, True, True, False]


# ---------------------------------------------------------------------------
# Bits: comparison and hashing
# ---------------------------------------------------------------------------

def test_bits_equality():
    assert Bits("0101") == Bits(5, 4)
    assert not Bits("0101") != Bits(5, 4)
    assert Bits("0101") != Bits("101")
    assert Bits("0101") != Bits("0100")


@pytest.mark.parametrize("other", [5, "101", [True, False, True], None])
def test_bits_not_equal_to_other_types(other):
    bits = Bits("101")
    assert bits != other
    assert not bits == other
    assert bits.__eq__(other) is NotImplemented


def test_bits_not_equal_to_subclass():
    class Sub(Bits):
        pass

    assert Bits("1").__eq__(Sub("1")) is NotImplemented
    assert Bits("1") != Sub("1")


def test_bits_hash():
    assert hash(Bits("0101")) == hash(Bits(5, 4))
    assert len({Bits("0101"), Bits(5, 4), Bits("0110")}) == 2


# ---------------------------------------------------------------------------
# Bits: operators
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "left, right, expected_or, expected_and",
    [
        ("1100", "1010", "1110", "1000"),
        ("11", "0110", "0111", "0010"),
        ("0110", "11", "0111", "0010"),
        ("", "01", "01", "00"),
    ],
)
def test_bits_or_and(left, right, expected_or, expected_and):
    a, b = Bits(left), Bits(right)
    assert a | b == Bits(expected_or)
    assert a & b == Bits(expected_and)
    assert a == Bits(left)
    assert b == Bits(right)


@pytest.mark.parametrize("other", [1, "1", None])
def test_bits_or_and_reject_other_types(other):
    with pytest.raises(TypeError):
        Bits("1") | other
    with pytest.raises(TypeError):
        Bits("1") & other


@pytest.mark.parametrize(
    "shift, expected", [(0, "0101"), (1, "01010"), (3, "0101000")]
)
def test_bits_lshift(shift, expected):
    assert Bits("0101") << shift == Bits(expected)


@pytest.mark.parametrize(
    "shift, expected", [(0, "1101"), (1, "110"), (2, "11"), (4, "")]
)
def test_bits_rshift(shift, expected):
    assert Bits("1101") >> shift == Bits(expected)


# ---------------------------------------------------------------------------
# Bits: conversions
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "binary, hexadecimal, raw",
    [
        ("", "", b""),
        ("0", "00", b"\x00"),
        ("1111", "0F", b"\x0f"),
        ("10101011", "AB", b"\xab"),
        ("100000001", "0101", b"\x01\x01"),
        ("000000000000", "0000", b"\x00\x00"),
        ("0000000010101011", "00AB", b"\x00\xab"),
        ("10000000000000000", "010000", b"\x01\x00\x00"),
    ],
)
def test_bits_representations(binary, hexadecimal, raw):
    bits = Bits(binary)
    assert bits.as_bin() == binary
    assert bits.as_hex() == hexadecimal
    assert bits.as_bytes() == raw


def test_bits_as_list():
    result = Bits("0011").as_list()
    assert result == [False, False, True, True]
    assert all(type(item) is bool for item in result)
    assert Bits("").as_list() == []


def test_bits_from_list():
    assert Bits.from_list([False, True, True]) == Bits("011")


def test_bits_from_bin():
    assert Bits.from_bin("0010") == Bits(2, 4)


@pytest.mark.parametrize(
    "hexadecimal, value, length",
    [
        ("", 0, 0),
        (b"", 0, 0),
        ("0f", 15, 8),
        ("0x0F", 15, 8),
        (b"00ff", 255, 16),
        (b"0xabc", 0xABC, 12),
    ],
)
def test_bits_from_hex(hexadecimal, value, length):
    assert Bits.from_hex(hexadecimal) == Bits(value, length)


def test_bits_from_int():
    assert Bits.from_int(5) == Bits("101")
    assert Bits.from_int(5, 6) == Bits("000101")
    with pytest.raises(ValueError):
        Bits.from_int(5, 2)


@pytest.mark.parametrize(
    "raw, value, length",
    [
        (b"", 0, 0),
        (b"\x00", 0, 8),
        (b"\x00\xff", 255, 16),
        (b"\x12\x34\x56", 0x123456, 24),
    ],
)
def test_bits_from_bytes_round_trip(raw, value, length):
    bits = Bits.from_bytes(raw)
    assert bits == Bits(value, length)
    assert bits.as_bytes() == raw


def test_bits_factories_respect_subclass():
    class Sub(Bits):
        pass

    for result in (
        Sub.from_list([True]),
        Sub.from_bin("1"),
        Sub.from_hex("01"),
        Sub.from_hex(""),
        Sub.from_int(1),
        Sub.from_bytes(b"\x01"),
    ):
        assert type(result) is Sub
    assert repr(Sub("10")) == "Sub('10')"


@pytest.mark.parametrize("binary", ["", "0", "00101"])
def test_bits_repr(binary):
    assert repr(Bits(binary)) == f"Bits('{binary}')"


def test_module_exposes_public_names():
    for name in ("clamp", "ceil", "floor", "Bits"):
        assert callable(getattr(mathutils, name))
