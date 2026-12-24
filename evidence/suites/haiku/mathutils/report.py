import math

import pytest

from mathutils import Bits, ceil, clamp, floor


# ---------------------------------------------------------------------------
# clamp
# ---------------------------------------------------------------------------

class TestClamp:
    def test_value_within_range_is_unchanged(self):
        assert clamp(1.0, 0, 5) == 1.0

    def test_value_below_lower_returns_lower(self):
        assert clamp(-1.0, 0, 5) == 0

    def test_value_above_upper_returns_upper(self):
        assert clamp(101.0, 0, 5) == 5

    def test_default_bounds_are_unbounded(self):
        assert clamp(123) == 123
        assert clamp(-123) == -123

    def test_only_upper_bound_given(self):
        assert clamp(123, upper=5) == 5
        assert clamp(-123, upper=5) == -123

    def test_only_lower_bound_given(self):
        assert clamp(-123, lower=5) == 5
        assert clamp(123, lower=5) == 123

    def test_value_equal_to_bounds(self):
        assert clamp(0, 0, 5) == 0
        assert clamp(5, 0, 5) == 5

    def test_equal_lower_and_upper_is_allowed(self):
        assert clamp(3, 2, 2) == 2
        assert clamp(1, 2, 2) == 2

    def test_upper_less_than_lower_raises(self):
        with pytest.raises(ValueError):
            clamp(1, 5, 0)

    def test_mixed_numeric_types(self):
        assert clamp(5, 0.0, 2.5) == 2.5
        assert clamp(-0.5, 0, 5) == 0

    def test_comparable_non_numeric_types(self):
        assert clamp('m', 'a', 'f') == 'f'
        assert clamp('b', 'a', 'f') == 'b'


# ---------------------------------------------------------------------------
# ceil
# ---------------------------------------------------------------------------

VALID_CABLE_CSA = [1.5, 2.5, 4, 6, 10, 25, 35, 50]


class TestCeilWithoutOptions:
    @pytest.mark.parametrize(
        "x, expected",
        [(3.5, 4), (3.0, 3), (-3.5, -3), (0, 0), (-0.5, 0), (7, 7)],
    )
    def test_matches_math_ceil(self, x, expected):
        assert ceil(x) == expected
        assert ceil(x) == math.ceil(x)


class TestCeilWithOptions:
    def test_rounds_up_to_next_option(self):
        assert ceil(3.5, options=VALID_CABLE_CSA) == 4

    def test_exact_option_returns_itself(self):
        assert ceil(4, options=VALID_CABLE_CSA) == 4

    def test_value_below_smallest_option_returns_smallest(self):
        assert ceil(0, options=VALID_CABLE_CSA) == 1.5

    def test_value_equal_to_largest_option(self):
        assert ceil(50, options=VALID_CABLE_CSA) == 50

    def test_value_between_options_returns_next_greater(self):
        assert ceil(1.6, options=VALID_CABLE_CSA) == 2.5
        assert ceil(35.1, options=VALID_CABLE_CSA) == 50

    def test_value_above_largest_option_raises(self):
        with pytest.raises(ValueError):
            ceil(50.1, options=VALID_CABLE_CSA)

    def test_unsorted_options_are_handled(self):
        assert ceil(3.5, options=[50, 4, 1.5, 25]) == 4

    def test_unsorted_options_pick_true_smallest_greater(self):
        unsorted = [50, 4, 1.5, 25, 2.5]
        assert ceil(7, options=unsorted) == 25
        assert ceil(3, options=unsorted) == 4
        assert ceil(2, options=unsorted) == 2.5

    def test_options_can_be_any_iterable(self):
        assert ceil(3.5, options=(x for x in [1, 4, 9])) == 4

    def test_empty_options_raises(self):
        with pytest.raises(ValueError):
            ceil(1, options=[])


# ---------------------------------------------------------------------------
# floor
# ---------------------------------------------------------------------------

class TestFloorWithoutOptions:
    @pytest.mark.parametrize(
        "x, expected",
        [(3.5, 3), (3.0, 3), (-3.5, -4), (0, 0), (0.5, 0), (7, 7)],
    )
    def test_matches_math_floor(self, x, expected):
        assert floor(x) == expected
        assert floor(x) == math.floor(x)


class TestFloorWithOptions:
    def test_rounds_down_to_previous_option(self):
        assert floor(3.5, options=VALID_CABLE_CSA) == 2.5

    def test_exact_option_returns_itself(self):
        assert floor(2.5, options=VALID_CABLE_CSA) == 2.5
        assert floor(4, options=VALID_CABLE_CSA) == 4

    def test_value_equal_to_smallest_option(self):
        assert floor(1.5, options=VALID_CABLE_CSA) == 1.5

    def test_value_below_smallest_option_raises(self):
        with pytest.raises(ValueError):
            floor(0, options=VALID_CABLE_CSA)

    def test_value_above_largest_option_returns_largest(self):
        assert floor(100, options=VALID_CABLE_CSA) == 50

    def test_value_between_options_returns_previous(self):
        assert floor(34.9, options=VALID_CABLE_CSA) == 25

    def test_unsorted_options_are_handled(self):
        assert floor(3.5, options=[50, 4, 1.5, 25, 2.5]) == 2.5

    def test_unsorted_options_pick_true_largest_lower(self):
        unsorted = [50, 4, 1.5, 25, 2.5]
        assert floor(7, options=unsorted) == 4
        assert floor(3, options=unsorted) == 2.5
        assert floor(30, options=unsorted) == 25

    def test_options_can_be_any_iterable(self):
        assert floor(5, options=(x for x in [1, 4, 9])) == 4

    def test_empty_options_raises(self):
        with pytest.raises(ValueError):
            floor(1, options=[])


# ---------------------------------------------------------------------------
# Bits: construction
# ---------------------------------------------------------------------------

# Note: the guard `if type(val) is not int:` in Bits.__init__ can be replaced
# by `if True:` without changing behaviour. For int input, every nested check
# (list, bytes, str, and the final non-int check) is false, so the block is a
# no-op, and for all other input types the block runs in both versions. No
# input can tell the two apart, so no test is added for that mutant.

class TestBitsConstruction:
    def test_default_is_single_zero_bit(self):
        b = Bits()
        assert b.as_int() == 0
        assert len(b) == 1
        assert b.as_bin() == '0'

    def test_int_length_inferred_from_bit_width(self):
        b = Bits(5)
        assert b.as_int() == 5
        assert len(b) == 3
        assert b.as_bin() == '101'

    def test_explicit_length_pads(self):
        b = Bits(5, 8)
        assert len(b) == 8
        assert b.as_bin() == '00000101'

    def test_explicit_length_at_max_value(self):
        assert Bits(255, 8).as_int() == 255

    def test_value_too_large_for_length_raises(self):
        with pytest.raises(ValueError):
            Bits(256, 8)

    def test_zero_length_accepts_zero(self):
        b = Bits(0, 0)
        assert len(b) == 0
        assert b.as_bin() == ''

    def test_negative_int_raises(self):
        with pytest.raises(ValueError):
            Bits(-1)

    def test_negative_int_with_length_raises(self):
        with pytest.raises(ValueError):
            Bits(-1, 8)

    def test_from_binary_string(self):
        b = Bits('0101')
        assert b.as_int() == 5
        assert len(b) == 4

    def test_from_binary_string_with_leading_zeros(self):
        b = Bits('0010')
        assert b.as_int() == 2
        assert len(b) == 4

    def test_from_single_zero_string(self):
        b = Bits('0')
        assert b.as_int() == 0
        assert len(b) == 1

    def test_from_empty_string(self):
        b = Bits('')
        assert b.as_int() == 0
        assert len(b) == 0
        assert b.as_bin() == ''

    def test_from_hex_string_with_prefix(self):
        b = Bits('0x1F')
        assert b.as_int() == 0x1F
        assert len(b) == 8

    def test_from_hex_string_with_leading_zero_nibble(self):
        b = Bits('0x0F')
        assert b.as_int() == 0x0F
        assert len(b) == 8

    def test_invalid_binary_string_raises(self):
        with pytest.raises(ValueError):
            Bits('102')

    def test_from_bytes_input_decodes_as_text(self):
        assert Bits(b'101') == Bits('101')

    def test_from_bytes_hex_prefix(self):
        b = Bits(b'0x1F')
        assert b.as_int() == 0x1F
        assert len(b) == 8

    def test_from_list_of_bools(self):
        b = Bits([True, False, True])
        assert b.as_int() == 5
        assert len(b) == 3

    def test_from_empty_list(self):
        b = Bits([])
        assert len(b) == 0
        assert b.as_int() == 0

    def test_from_list_with_explicit_length(self):
        b = Bits([True, False], 4)
        assert len(b) == 4
        assert b.as_bin() == '0010'

    def test_list_too_long_for_length_raises(self):
        with pytest.raises(ValueError):
            Bits([True] * 9, 8)

    @pytest.mark.parametrize(
        "bad, type_name",
        [(1.5, "float"), (None, "NoneType"), (1 + 0j, "complex"), (object(), "object")],
    )
    def test_bad_type_raises_type_error(self, bad, type_name):
        with pytest.raises(TypeError, match=f"^initialized with bad type: {type_name}$"):
            Bits(bad)


# ---------------------------------------------------------------------------
# Bits: indexing, slicing, length
# ---------------------------------------------------------------------------

class TestBitsAccess:
    def test_positive_index_is_msb_first(self):
        b = Bits(5)  # '101'
        assert b[0] is True
        assert b[1] is False
        assert b[2] is True

    def test_negative_index_counts_from_end(self):
        b = Bits(5)  # '101'
        assert b[-1] is True
        assert b[-2] is False
        assert b[-3] is True

    def test_padded_index(self):
        b = Bits(5, 8)  # '00000101'
        assert b[0] is False
        assert b[5] is True
        assert b[7] is True

    def test_index_out_of_range_raises(self):
        b = Bits(5)
        with pytest.raises(IndexError):
            b[3]

    def test_negative_index_out_of_range_raises(self):
        b = Bits(5)
        with pytest.raises(IndexError):
            b[-4]

    def test_non_int_key_raises_type_error(self):
        b = Bits(5)
        with pytest.raises(TypeError):
            b['a']
        with pytest.raises(TypeError):
            b[1.0]

    def test_slice_returns_bits(self):
        b = Bits(5)  # '101'
        assert b[0:2] == Bits('10')

    def test_slice_preserves_length(self):
        b = Bits(5, 8)  # '00000101'
        sliced = b[4:8]
        assert isinstance(sliced, Bits)
        assert sliced.as_bin() == '0101'

    def test_len(self):
        assert len(Bits(5)) == 3
        assert len(Bits(5, 8)) == 8
        assert len(Bits('')) == 0


# ---------------------------------------------------------------------------
# Bits: equality, hashing, bitwise ops, shifts
# ---------------------------------------------------------------------------

class TestBitsComparison:
    def test_equal_when_value_and_length_match(self):
        assert Bits(5) == Bits('101')
        assert Bits(5, 8) == Bits('00000101')

    def test_not_equal_when_length_differs(self):
        assert Bits(5) != Bits(5, 8)

    def test_not_equal_when_value_differs(self):
        assert Bits(5) != Bits(6)

    def test_not_equal_to_plain_int(self):
        assert Bits(5) != 5

    def test_not_equal_to_subclass_instance(self):
        class Sub(Bits):
            pass

        assert not (Sub(5) == Bits(5))

    def test_equal_objects_have_equal_hashes(self):
        assert hash(Bits(5)) == hash(Bits('101'))

    def test_hash_is_hash_of_value(self):
        assert hash(Bits(5)) == hash(5)

    def test_usable_in_set(self):
        s = {Bits(5), Bits('101'), Bits(6)}
        assert len(s) == 2


class TestBitsBitwise:
    def test_or(self):
        assert Bits(0b1010, 4) | Bits(0b0101, 4) == Bits(0b1111, 4)

    def test_or_uses_max_length(self):
        result = Bits(1, 1) | Bits(2, 2)
        assert result == Bits(3, 2)
        assert result.as_bin() == '11'

    def test_and(self):
        assert Bits(0b1100, 4) & Bits(0b1010, 4) == Bits(0b1000, 4)

    def test_and_uses_max_length(self):
        result = Bits(0b1111, 4) & Bits(0b11, 8)
        assert result == Bits(0b11, 8)
        assert len(result) == 8

    def test_or_with_non_bits_raises(self):
        with pytest.raises(TypeError):
            Bits(1) | 1

    def test_and_with_non_bits_raises(self):
        with pytest.raises(TypeError):
            Bits(1) & 1

    def test_left_shift_extends_length(self):
        result = Bits(5) << 2
        assert result == Bits(20, 5)
        assert result.as_bin() == '10100'

    def test_left_shift_from_single_bit(self):
        assert (Bits(1) << 3).as_bin() == '1000'

    def test_right_shift_reduces_length(self):
        result = Bits(0b1010, 4) >> 2
        assert result == Bits(2, 2)
        assert result.as_bin() == '10'

    def test_right_shift_by_one(self):
        assert Bits(5) >> 1 == Bits(2, 2)


# ---------------------------------------------------------------------------
# Bits: conversions
# ---------------------------------------------------------------------------

class TestBitsConversions:
    def test_as_list(self):
        assert Bits(5).as_list() == [True, False, True]

    def test_as_list_padded(self):
        assert Bits(5, 8).as_list() == [
            False, False, False, False, False, True, False, True
        ]

    def test_as_list_zero(self):
        assert Bits(0).as_list() == [False]

    def test_as_list_empty(self):
        assert Bits('').as_list() == []

    def test_as_bin(self):
        assert Bits(5).as_bin() == '101'
        assert Bits(5, 8).as_bin() == '00000101'

    def test_as_bin_empty(self):
        assert Bits('').as_bin() == ''
        assert Bits(0, 0).as_bin() == ''

    def test_as_hex_single_byte(self):
        assert Bits(255, 8).as_hex() == 'FF'
        assert Bits(5, 8).as_hex() == '05'

    def test_as_hex_two_bytes(self):
        assert Bits(0x1234, 16).as_hex() == '1234'

    def test_as_hex_pads_partial_byte_to_full_byte(self):
        assert Bits(5, 4).as_hex() == '05'

    def test_as_hex_rounds_up_to_whole_bytes(self):
        assert Bits(1, 9).as_hex() == '0001'
        assert Bits(0x1F, 12).as_hex() == '001F'

    def test_as_hex_zero(self):
        assert Bits(0).as_hex() == '00'

    def test_as_hex_empty(self):
        assert Bits('').as_hex() == ''

    def test_as_int(self):
        assert Bits(5).as_int() == 5
        assert Bits(0, 8).as_int() == 0

    def test_as_bytes(self):
        assert Bits(0x1234, 16).as_bytes() == b'\x12\x34'

    def test_as_bytes_single_byte(self):
        assert Bits(5, 8).as_bytes() == b'\x05'
        assert Bits(255, 8).as_bytes() == b'\xff'

    def test_as_bytes_partial_byte_rounds_up(self):
        assert Bits(1, 9).as_bytes() == b'\x00\x01'

    def test_as_bytes_empty(self):
        assert Bits('').as_bytes() == b''


# ---------------------------------------------------------------------------
# Bits: classmethod constructors
# ---------------------------------------------------------------------------

class TestBitsFactories:
    def test_from_list(self):
        assert Bits.from_list([True, False, True]) == Bits(5)

    def test_from_bin(self):
        b = Bits.from_bin('0101')
        assert b == Bits(5, 4)
        assert len(b) == 4

    def test_from_hex_without_prefix(self):
        b = Bits.from_hex('FF')
        assert b == Bits(255, 8)
        assert len(b) == 8

    def test_from_hex_with_prefix(self):
        assert Bits.from_hex('0xFF') == Bits(255, 8)

    def test_from_hex_bytes_input(self):
        assert Bits.from_hex(b'FF') == Bits(255, 8)

    def test_from_hex_empty(self):
        b = Bits.from_hex('')
        assert len(b) == 0
        assert b == Bits('')

    def test_from_hex_odd_digit_count(self):
        b = Bits.from_hex('abc')
        assert b.as_int() == 0xABC
        assert len(b) == 12
        assert b.as_hex() == '0ABC'

    def test_from_int(self):
        assert Bits.from_int(5) == Bits(5)

    def test_from_int_with_length(self):
        b = Bits.from_int(5, 8)
        assert len(b) == 8
        assert b == Bits(5, 8)

    def test_from_bytes(self):
        assert Bits.from_bytes(b'\x12\x34') == Bits(0x1234, 16)

    def test_from_bytes_single_zero_byte(self):
        b = Bits.from_bytes(b'\x00')
        assert len(b) == 8
        assert b.as_bytes() == b'\x00'

    @pytest.mark.parametrize("raw", [b'\x00', b'\x12\x34', b'\xff\x00\xab'])
    def test_bytes_round_trip(self, raw):
        assert Bits.from_bytes(raw).as_bytes() == raw

    @pytest.mark.parametrize("value, length", [(5, 3), (5, 8), (255, 8), (0, 1)])
    def test_int_round_trip(self, value, length):
        assert Bits.from_int(value, length).as_int() == value


# ---------------------------------------------------------------------------
# Bits: repr and slots
# ---------------------------------------------------------------------------

class TestBitsMisc:
    def test_repr(self):
        assert repr(Bits(5)) == "Bits('101')"

    def test_repr_padded(self):
        assert repr(Bits(5, 8)) == "Bits('00000101')"

    def test_repr_empty(self):
        assert repr(Bits('')) == "Bits('')"

    def test_repr_uses_subclass_name(self):
        class Sub(Bits):
            pass

        assert repr(Sub(5)) == "Sub('101')"

    def test_unknown_attribute_assignment_raises(self):
        b = Bits(5)
        with pytest.raises(AttributeError):
            b.extra = 1
