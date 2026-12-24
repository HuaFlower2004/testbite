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
        assert clamp(float('inf')) == float('inf')
        assert clamp(float('-inf')) == float('-inf')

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

    def test_inverted_bounds_raise_even_when_value_is_between(self):
        with pytest.raises(ValueError, match='upper bound'):
            clamp(2, 5, 0)

    def test_mixed_numeric_types(self):
        assert clamp(5, 0.0, 2.5) == 2.5
        assert clamp(-0.5, 0, 5) == 0

    def test_return_type_comes_from_selected_argument(self):
        assert type(clamp(-1.0, 0, 5)) is int
        assert type(clamp(101.0, 0, 5)) is int
        assert type(clamp(1.0, 0, 5)) is float

    def test_result_always_within_bounds(self):
        for x in range(-20, 21):
            assert -3 <= clamp(x, -3, 7) <= 7

    def test_clamp_is_idempotent(self):
        for x in [-10, -1, 0, 3, 5, 9]:
            once = clamp(x, 0, 5)
            assert clamp(once, 0, 5) == once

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

    @pytest.mark.parametrize("x", [i / 4 for i in range(-20, 21)])
    def test_matches_math_ceil_over_range(self, x):
        assert ceil(x) == math.ceil(x)

    def test_large_values(self):
        assert ceil(10 ** 20) == 10 ** 20
        assert ceil(10 ** 20 + 0.5) == math.ceil(10 ** 20 + 0.5)

    def test_result_is_int_for_float_input(self):
        assert type(ceil(3.5)) is int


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

    def test_options_can_be_any_iterable(self):
        assert ceil(3.5, options=(x for x in [1, 4, 9])) == 4

    def test_empty_options_raises(self):
        with pytest.raises(ValueError):
            ceil(1, options=[])

    def test_options_list_is_not_mutated(self):
        opts = [50, 4, 1.5, 25]
        ceil(3.5, options=opts)
        assert opts == [50, 4, 1.5, 25]

    def test_returns_option_object_with_its_own_type(self):
        result = ceil(3, options=[4.0, 5])
        assert result == 4.0
        assert type(result) is float

    def test_duplicate_options(self):
        assert ceil(3.5, options=[4, 4, 5]) == 4
        assert ceil(4, options=[4, 4, 5]) == 4

    def test_result_is_smallest_qualifying_option(self):
        for x in [0.5, 1.5, 2, 3.5, 49.9]:
            r = ceil(x, options=VALID_CABLE_CSA)
            assert r in VALID_CABLE_CSA
            assert r >= x
            assert not any(x <= o < r for o in VALID_CABLE_CSA)

    def test_single_option(self):
        assert ceil(3, options=[3]) == 3
        with pytest.raises(ValueError):
            ceil(3.1, options=[3])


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

    @pytest.mark.parametrize("x", [i / 4 for i in range(-20, 21)])
    def test_matches_math_floor_over_range(self, x):
        assert floor(x) == math.floor(x)

    def test_large_values(self):
        assert floor(10 ** 20) == 10 ** 20
        assert floor(10 ** 20 + 0.5) == math.floor(10 ** 20 + 0.5)

    def test_result_is_int_for_float_input(self):
        assert type(floor(3.5)) is int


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

    def test_options_can_be_any_iterable(self):
        assert floor(5, options=(x for x in [1, 4, 9])) == 4

    def test_empty_options_raises(self):
        with pytest.raises(ValueError):
            floor(1, options=[])

    def test_options_list_is_not_mutated(self):
        opts = [50, 4, 1.5, 25]
        floor(30, options=opts)
        assert opts == [50, 4, 1.5, 25]

    def test_duplicate_options(self):
        assert floor(4.5, options=[4, 4, 5]) == 4
        assert floor(4, options=[4, 4, 5]) == 4

    def test_result_is_largest_qualifying_option(self):
        for x in [1.5, 2, 3.5, 34.9, 50, 100]:
            r = floor(x, options=VALID_CABLE_CSA)
            assert r in VALID_CABLE_CSA
            assert r <= x
            assert not any(r < o <= x for o in VALID_CABLE_CSA)

    def test_single_option(self):
        assert floor(3, options=[3]) == 3
        with pytest.raises(ValueError):
            floor(2.9, options=[3])


# ---------------------------------------------------------------------------
# Bits: construction
# ---------------------------------------------------------------------------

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

    @pytest.mark.parametrize(
        "value, expected_len",
        [(0, 1), (1, 1), (2, 2), (3, 2), (4, 3), (255, 8), (256, 9), (2 ** 64, 65)],
    )
    def test_inferred_length_is_minimal_bit_width(self, value, expected_len):
        assert len(Bits(value)) == expected_len

    def test_explicit_length_pads(self):
        b = Bits(5, 8)
        assert len(b) == 8
        assert b.as_bin() == '00000101'

    def test_explicit_length_at_max_value(self):
        assert Bits(255, 8).as_int() == 255

    def test_explicit_length_exact_fit_allowed(self):
        assert Bits(7, 3).as_bin() == '111'

    def test_value_too_large_for_length_raises(self):
        with pytest.raises(ValueError):
            Bits(256, 8)

    def test_nonzero_value_with_zero_length_raises(self):
        with pytest.raises(ValueError):
            Bits(1, 0)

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

    def test_double_zero_string_has_length_two(self):
        assert Bits('00') == Bits(0, 2)

    def test_from_empty_string(self):
        b = Bits('')
        assert b.as_int() == 0
        assert len(b) == 0
        assert b.as_bin() == ''

    def test_empty_string_with_explicit_length_is_zero_padded(self):
        assert Bits('', 4).as_bin() == '0000'

    def test_from_hex_string_with_prefix(self):
        b = Bits('0x1F')
        assert b.as_int() == 0x1F
        assert len(b) == 8

    def test_from_hex_string_with_leading_zero_nibble(self):
        b = Bits('0x0F')
        assert b.as_int() == 0x0F
        assert len(b) == 8

    def test_hex_string_with_explicit_length(self):
        b = Bits('0x1F', 8)
        assert len(b) == 8
        assert b.as_bin() == '00011111'

    def test_hex_string_too_wide_for_explicit_length_raises(self):
        with pytest.raises(ValueError):
            Bits('0x1F', 4)

    def test_invalid_binary_string_raises(self):
        with pytest.raises(ValueError):
            Bits('102')

    def test_from_bytes_input_decodes_as_text(self):
        assert Bits(b'101') == Bits('101')

    def test_from_bytes_empty(self):
        assert Bits(b'') == Bits('')

    def test_from_bytes_hex_prefix(self):
        b = Bits(b'0x1F')
        assert b.as_int() == 0x1F
        assert len(b) == 8

    def test_from_list_of_bools(self):
        b = Bits([True, False, True])
        assert b.as_int() == 5
        assert len(b) == 3

    def test_from_list_of_ints(self):
        assert Bits([1, 0, 1]) == Bits(5)

    def test_from_empty_list(self):
        b = Bits([])
        assert len(b) == 0
        assert b.as_int() == 0

    def test_from_empty_list_with_explicit_length(self):
        assert Bits([], 3).as_bin() == '000'

    def test_from_list_with_explicit_length(self):
        b = Bits([True, False], 4)
        assert len(b) == 4
        assert b.as_bin() == '0010'

    def test_list_too_long_for_length_raises(self):
        with pytest.raises(ValueError):
            Bits([True] * 9, 8)

    @pytest.mark.parametrize("bad", [1.5, None, 1 + 0j, object(), True])
    def test_bad_type_raises_type_error(self, bad):
        with pytest.raises(TypeError):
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

    def test_padded_negative_index(self):
        b = Bits(5, 8)
        assert b[-8] is False
        assert b[-1] is True

    def test_index_returns_bool_type(self):
        b = Bits(5)
        assert type(b[0]) is bool
        assert type(b[1]) is bool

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

    def test_slice_keeps_leading_zeros(self):
        assert Bits(5, 8)[0:3].as_bin() == '000'

    def test_full_slice_equals_original(self):
        b = Bits(5, 8)
        assert b[:] == b

    def test_slice_with_step(self):
        assert Bits(5, 8)[1::2].as_bin() == '0011'

    def test_slice_out_of_range_is_empty(self):
        assert len(Bits(5)[5:9]) == 0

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

    def test_reflexive_equality(self):
        b = Bits(9, 8)
        assert b == b

    def test_not_equal_when_length_differs(self):
        assert Bits(5) != Bits(5, 8)
        assert Bits(0, 4) != Bits(0, 8)

    def test_not_equal_when_value_differs(self):
        assert Bits(5) != Bits(6)

    def test_not_equal_to_plain_int(self):
        assert Bits(5) != 5

    def test_not_equal_to_plain_int_reflected(self):
        assert not (5 == Bits(5))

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

    def test_same_value_different_length_is_distinct_in_set(self):
        s = {Bits(5), Bits(5, 8)}
        assert len(s) == 2


class TestBitsBitwise:
    def test_or(self):
        assert Bits(0b1010, 4) | Bits(0b0101, 4) == Bits(0b1111, 4)

    def test_or_uses_max_length(self):
        result = Bits(1, 1) | Bits(2, 2)
        assert result == Bits(3, 2)
        assert result.as_bin() == '11'

    def test_or_zero_extends_shorter_operand(self):
        assert Bits(1, 1) | Bits(0, 8) == Bits(1, 8)

    def test_and(self):
        assert Bits(0b1100, 4) & Bits(0b1010, 4) == Bits(0b1000, 4)

    def test_and_uses_max_length(self):
        result = Bits(0b1111, 4) & Bits(0b11, 8)
        assert result == Bits(0b11, 8)
        assert len(result) == 8

    def test_and_with_zero_keeps_length(self):
        assert (Bits(0b1111, 4) & Bits(0, 4)).as_bin() == '0000'

    def test_or_with_non_bits_raises(self):
        with pytest.raises(TypeError):
            Bits(1) | 1

    def test_reflected_or_with_non_bits_raises(self):
        with pytest.raises(TypeError):
            _ = 1 | Bits(1)

    def test_and_with_non_bits_raises(self):
        with pytest.raises(TypeError):
            Bits(1) & 1

    def test_left_shift_extends_length(self):
        result = Bits(5) << 2
        assert result == Bits(20, 5)
        assert result.as_bin() == '10100'

    def test_left_shift_from_single_bit(self):
        assert (Bits(1) << 3).as_bin() == '1000'

    def test_left_shift_of_zero_grows_length(self):
        result = Bits(0) << 3
        assert len(result) == 4
        assert result.as_bin() == '0000'

    def test_left_shift_by_zero_is_identity(self):
        assert Bits(5) << 0 == Bits(5)

    def test_left_shift_value(self):
        assert (Bits(0b1011, 4) << 2).as_int() == 0b101100

    def test_right_shift_reduces_length(self):
        result = Bits(0b1010, 4) >> 2
        assert result == Bits(2, 2)
        assert result.as_bin() == '10'

    def test_right_shift_by_one(self):
        assert Bits(5) >> 1 == Bits(2, 2)

    def test_right_shift_by_zero_is_identity(self):
        assert Bits(5) >> 0 == Bits(5)

    def test_right_shift_to_zero_length(self):
        result = Bits(1) >> 1
        assert len(result) == 0
        assert result.as_bin() == ''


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

    def test_as_list_length_matches_len(self):
        for value, length in [(0, 1), (5, 8), (0xABC, 12)]:
            assert len(Bits(value, length).as_list()) == length

    def test_as_bin(self):
        assert Bits(5).as_bin() == '101'
        assert Bits(5, 8).as_bin() == '00000101'

    def test_as_bin_length_matches_len(self):
        assert len(Bits(3, 10).as_bin()) == 10

    def test_as_bin_empty(self):
        assert Bits('').as_bin() == ''
        assert Bits(0, 0).as_bin() == ''

    def test_as_hex_single_byte(self):
        assert Bits(255, 8).as_hex() == 'FF'
        assert Bits(5, 8).as_hex() == '05'

    def test_as_hex_uppercase(self):
        assert Bits(0xAB, 8).as_hex() == 'AB'
        assert Bits(0xABCD, 16).as_hex() == 'ABCD'

    def test_as_hex_two_bytes(self):
        assert Bits(0x1234, 16).as_hex() == '1234'

    def test_as_hex_pads_partial_byte_to_full_byte(self):
        assert Bits(5, 4).as_hex() == '05'

    def test_as_hex_rounds_up_to_whole_bytes(self):
        assert Bits(1, 9).as_hex() == '0001'
        assert Bits(0x1F, 12).as_hex() == '001F'

    def test_as_hex_byte_boundaries(self):
        assert Bits(0x1FF, 9).as_hex() == '01FF'
        assert Bits(0, 15).as_hex() == '0000'
        assert Bits(0, 16).as_hex() == '0000'
        assert Bits(0xFFFF, 16).as_hex() == 'FFFF'

    def test_as_hex_zero(self):
        assert Bits(0).as_hex() == '00'

    def test_as_hex_empty(self):
        assert Bits('').as_hex() == ''

    def test_as_int(self):
        assert Bits(5).as_int() == 5
        assert Bits(0, 8).as_int() == 0

    def test_as_int_returns_int(self):
        assert type(Bits(5, 8).as_int()) is int

    def test_as_bytes(self):
        assert Bits(0x1234, 16).as_bytes() == b'\x12\x34'

    def test_as_bytes_single_byte(self):
        assert Bits(5, 8).as_bytes() == b'\x05'
        assert Bits(255, 8).as_bytes() == b'\xff'

    def test_as_bytes_partial_byte_rounds_up(self):
        assert Bits(1, 9).as_bytes() == b'\x00\x01'

    def test_as_bytes_multi_byte_partial(self):
        assert Bits(0x1FF, 9).as_bytes() == b'\x01\xff'

    def test_as_bytes_length_is_whole_bytes(self):
        assert len(Bits(0, 16).as_bytes()) == 2
        assert len(Bits(0, 9).as_bytes()) == 2

    def test_as_bytes_empty(self):
        assert Bits('').as_bytes() == b''


# ---------------------------------------------------------------------------
# Bits: classmethod constructors
# ---------------------------------------------------------------------------

class TestBitsFactories:
    def test_from_list(self):
        assert Bits.from_list([True, False, True]) == Bits(5)

    def test_list_round_trip(self):
        for bits in [[], [True], [False, False], [False, True, False, False]]:
            assert Bits.from_list(bits).as_list() == bits

    def test_from_bin(self):
        b = Bits.from_bin('0101')
        assert b == Bits(5, 4)
        assert len(b) == 4

    def test_from_bin_preserves_leading_zeros(self):
        b = Bits.from_bin('0001')
        assert len(b) == 4
        assert b.as_int() == 1

    def test_from_bin_empty(self):
        assert Bits.from_bin('') == Bits('')

    def test_from_hex_without_prefix(self):
        b = Bits.from_hex('FF')
        assert b == Bits(255, 8)
        assert len(b) == 8

    def test_from_hex_with_prefix(self):
        assert Bits.from_hex('0xFF') == Bits(255, 8)

    def test_from_hex_lowercase(self):
        assert Bits.from_hex('ff') == Bits(255, 8)

    def test_from_hex_bytes_input(self):
        assert Bits.from_hex(b'FF') == Bits(255, 8)

    def test_from_hex_bytes_with_prefix(self):
        assert Bits.from_hex(b'0xFF') == Bits(255, 8)

    def test_from_hex_empty(self):
        b = Bits.from_hex('')
        assert len(b) == 0
        assert b == Bits('')

    def test_from_hex_empty_bytes(self):
        assert Bits.from_hex(b'') == Bits('')

    def test_from_hex_odd_digit_count(self):
        b = Bits.from_hex('abc')
        assert b.as_int() == 0xABC
        assert len(b) == 12
        assert b.as_hex() == '0ABC'

    def test_from_hex_single_digit_is_one_nibble(self):
        b = Bits.from_hex('F')
        assert len(b) == 4
        assert b.as_int() == 15

    def test_from_int(self):
        assert Bits.from_int(5) == Bits(5)

    def test_from_int_with_length(self):
        b = Bits.from_int(5, 8)
        assert len(b) == 8
        assert b == Bits(5, 8)

    def test_from_int_infers_length(self):
        assert len(Bits.from_int(0)) == 1
        assert len(Bits.from_int(256)) == 9

    def test_from_int_negative_raises(self):
        with pytest.raises(ValueError):
            Bits.from_int(-5)

    def test_from_int_too_wide_raises(self):
        with pytest.raises(ValueError):
            Bits.from_int(16, 4)

    def test_from_bytes(self):
        assert Bits.from_bytes(b'\x12\x34') == Bits(0x1234, 16)

    def test_from_bytes_single_zero_byte(self):
        b = Bits.from_bytes(b'\x00')
        assert len(b) == 8
        assert b.as_bytes() == b'\x00'

    def test_from_bytes_length_is_eight_bits_per_byte(self):
        assert len(Bits.from_bytes(b'\x00\x00')) == 16
        assert len(Bits.from_bytes(b'\x12\x34\x56')) == 24

    def test_from_bytes_preserves_leading_zero_bytes(self):
        assert Bits.from_bytes(b'\x00\x01') == Bits(1, 16)

    def test_from_bytes_empty(self):
        b = Bits.from_bytes(b'')
        assert len(b) == 0
        assert b.as_bytes() == b''

    @pytest.mark.parametrize("raw", [b'\x00', b'\x12\x34', b'\xff\x00\xab'])
    def test_bytes_round_trip(self, raw):
        assert Bits.from_bytes(raw).as_bytes() == raw

    @pytest.mark.parametrize("value, length", [(5, 3), (5, 8), (255, 8), (0, 1)])
    def test_int_round_trip(self, value, length):
        assert Bits.from_int(value, length).as_int() == value

    def test_factories_return_subclass_instances(self):
        class Sub(Bits):
            pass

        assert type(Sub.from_bin('101')) is Sub
        assert type(Sub.from_int(5)) is Sub
        assert type(Sub.from_hex('FF')) is Sub
        assert type(Sub.from_list([True])) is Sub
        assert type(Sub.from_bytes(b'\x01')) is Sub

    def test_operations_return_base_bits(self):
        class Sub(Bits):
            pass

        assert type(Sub(1) | Sub(2)) is Bits


# ---------------------------------------------------------------------------
# Bits: repr and slots
# ---------------------------------------------------------------------------

class TestBitsMisc:
    def test_repr(self):
        assert repr(Bits(5)) == "Bits('101')"

    def test_repr_padded(self):
        assert repr(Bits(5, 8)) == "Bits('00000101')"

    def test_repr_full_byte(self):
        assert repr(Bits(255)) == "Bits('11111111')"

    def test_repr_empty(self):
        assert repr(Bits('')) == "Bits('')"

    def test_repr_uses_subclass_name(self):
        class Sub(Bits):
            pass

        assert repr(Sub(5)) == "Sub('101')"

    def test_repr_round_trip(self):
        b = Bits(5, 8)
        # repr is a valid constructor call for Bits.
        assert eval(repr(b)) == b

    def test_unknown_attribute_assignment_raises(self):
        b = Bits(5)
        with pytest.raises(AttributeError):
            b.extra = 1

    def test_no_instance_dict(self):
        assert not hasattr(Bits(5), '__dict__')
