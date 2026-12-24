import random

import pytest

from intranges import (
    _decode_range,
    _encode_range,
    intranges_contain,
    intranges_from_list,
)


def decode_all(ranges):
    return [_decode_range(r) for r in ranges]


# ---------------------------------------------------------------------------
# Encoding helpers
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "start, end",
    [(0, 0), (0, 1), (1, 2), (5, 10), (123, 456), (2**31, 2**31 + 5), (2**31 - 1, 2**31)],
)
def test_encode_decode_round_trip(start, end):
    assert _decode_range(_encode_range(start, end)) == (start, end)


def test_encode_orders_by_start_then_end():
    assert _encode_range(1, 100) < _encode_range(2, 0)
    assert _encode_range(3, 4) < _encode_range(3, 5)


# ---------------------------------------------------------------------------
# intranges_from_list: representation
# ---------------------------------------------------------------------------

def test_empty_list_gives_empty_tuple():
    assert intranges_from_list([]) == ()


def test_returns_tuple():
    assert isinstance(intranges_from_list([1, 2, 3]), tuple)


def test_single_element():
    assert decode_all(intranges_from_list([7])) == [(7, 8)]


def test_single_consecutive_run():
    assert decode_all(intranges_from_list([1, 2, 3])) == [(1, 4)]


def test_multiple_separate_runs():
    values = [1, 2, 5, 6, 7, 10]
    assert decode_all(intranges_from_list(values)) == [(1, 3), (5, 8), (10, 11)]


def test_gap_of_one_splits_runs():
    assert decode_all(intranges_from_list([1, 3])) == [(1, 2), (3, 4)]


def test_unsorted_input_is_sorted():
    values = [10, 1, 7, 2, 6, 5]
    assert decode_all(intranges_from_list(values)) == [(1, 3), (5, 8), (10, 11)]


def test_input_list_is_not_mutated():
    values = [5, 1, 3, 2]
    snapshot = list(values)
    intranges_from_list(values)
    assert values == snapshot


def test_ranges_are_ascending():
    values = [9, 1, 4, 2, 8, 20, 3]
    ranges = intranges_from_list(values)
    assert list(ranges) == sorted(ranges)


def test_ranges_are_non_overlapping_and_non_adjacent_for_unique_input():
    values = [1, 2, 3, 5, 6, 9, 11, 12]
    decoded = decode_all(intranges_from_list(values))
    for (s1, e1), (s2, _) in zip(decoded, decoded[1:]):
        assert e1 < s2


def test_large_consecutive_run_is_single_range():
    values = list(range(0, 100_000))
    assert decode_all(intranges_from_list(values)) == [(0, 100_000)]


def test_alternating_values_yield_one_range_per_value():
    values = list(range(0, 100, 2))
    ranges = intranges_from_list(values)
    assert len(ranges) == len(values)


def test_many_runs_count():
    values = []
    for block in range(50):
        base = block * 10
        values.extend([base, base + 1, base + 2])
    ranges = intranges_from_list(values)
    assert len(ranges) == 50


def test_duplicates_do_not_change_membership():
    values = [1, 1, 2, 2, 2, 5]
    ranges = intranges_from_list(values)
    for x in range(-1, 8):
        assert intranges_contain(x, ranges) == (x in set(values))


def test_large_value_near_32_bit_boundary():
    big = 2**31
    ranges = intranges_from_list([big, big + 1])
    assert intranges_contain(big, ranges)
    assert intranges_contain(big + 1, ranges)
    assert not intranges_contain(big + 2, ranges)


# ---------------------------------------------------------------------------
# intranges_contain
# ---------------------------------------------------------------------------

def test_contain_empty_ranges_is_false():
    assert intranges_contain(0, ()) is False
    assert intranges_contain(42, ()) is False


def test_contain_returns_bool():
    ranges = intranges_from_list([1, 2, 3])
    assert isinstance(intranges_contain(2, ranges), bool)
    assert isinstance(intranges_contain(99, ranges), bool)


def test_contain_every_original_element():
    values = [1, 2, 5, 6, 7, 10]
    ranges = intranges_from_list(values)
    for v in values:
        assert intranges_contain(v, ranges) is True


def test_contain_first_and_last_of_run():
    ranges = intranges_from_list([4, 5, 6, 7])
    assert intranges_contain(4, ranges) is True
    assert intranges_contain(7, ranges) is True


def test_end_is_exclusive():
    ranges = intranges_from_list([4, 5, 6])
    assert intranges_contain(7, ranges) is False


def test_value_just_before_run_is_absent():
    ranges = intranges_from_list([4, 5, 6])
    assert intranges_contain(3, ranges) is False


def test_gap_values_are_absent():
    ranges = intranges_from_list([1, 2, 5, 6, 7, 10])
    for x in (0, 3, 4, 8, 9, 11, 100):
        assert intranges_contain(x, ranges) is False


def test_contain_below_and_above_all_ranges():
    ranges = intranges_from_list([10, 11, 12])
    assert intranges_contain(0, ranges) is False
    assert intranges_contain(1000, ranges) is False


def test_contain_single_element_set():
    ranges = intranges_from_list([0])
    assert intranges_contain(0, ranges) is True
    assert intranges_contain(1, ranges) is False


def test_contain_zero_boundary():
    ranges = intranges_from_list([0, 1])
    assert intranges_contain(0, ranges) is True
    assert intranges_contain(1, ranges) is True
    assert intranges_contain(2, ranges) is False


def test_contain_large_range_interior_and_edges():
    ranges = intranges_from_list(list(range(1000, 2000)))
    assert intranges_contain(1000, ranges) is True
    assert intranges_contain(1500, ranges) is True
    assert intranges_contain(1999, ranges) is True
    assert intranges_contain(999, ranges) is False
    assert intranges_contain(2000, ranges) is False


def test_contain_many_runs_each_boundary():
    values = []
    for block in range(30):
        base = block * 100
        values.extend(range(base, base + 5))
    ranges = intranges_from_list(values)
    for block in range(30):
        base = block * 100
        for x in range(base, base + 5):
            assert intranges_contain(x, ranges) is True
        assert intranges_contain(base + 5, ranges) is False
        assert intranges_contain(base + 99, ranges) is False


# ---------------------------------------------------------------------------
# Empty (malformed) ranges
#
# intranges_from_list never emits an empty range, so these tuples are not
# produced by the constructor. The docstring defines membership as
# start <= x < end, which no value satisfies for an empty range (x, x).
#
# The current implementation of intranges_contain tests only `start == x`
# for the entry at `pos`, and never checks `end > start`, so it reports x as
# present. That is a bug in the implementation, recorded here as strict
# xfail: the test fails on the current code and will start to fail (XPASS
# under strict) once the bug is fixed, at which point the marker must be
# removed.
# ---------------------------------------------------------------------------

@pytest.mark.xfail(
    strict=True,
    reason=(
        "Known bug: an empty range (x, x) makes intranges_contain(x) return True, "
        "but the docstring's start <= x < end contains nothing for an empty range."
    ),
)
@pytest.mark.parametrize("x", [0, 3, 7, 2**31])
def test_empty_range_contains_nothing(x):
    ranges = (_encode_range(x, x),)
    assert intranges_contain(x, ranges) is False


# ---------------------------------------------------------------------------
# Property-style checks against a reference set (stdlib random, fixed seed)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("seed", range(20))
def test_random_matches_reference_set(seed):
    rng = random.Random(seed)
    n = rng.randint(0, 60)
    values = [rng.randint(0, 120) for _ in range(n)]
    reference = set(values)
    ranges = intranges_from_list(values)
    for x in range(-2, 125):
        assert intranges_contain(x, ranges) == (x in reference), (
            f"mismatch at {x} for values={values}"
        )


@pytest.mark.parametrize("seed", range(10))
def test_random_ranges_cover_exactly_the_values(seed):
    rng = random.Random(1000 + seed)
    values = [rng.randint(0, 500) for _ in range(rng.randint(1, 200))]
    reference = set(values)
    ranges = intranges_from_list(values)
    covered = set()
    for start, end in decode_all(ranges):
        covered.update(range(start, end))
    assert covered == reference


# ---------------------------------------------------------------------------
# Known limitations
# ---------------------------------------------------------------------------

@pytest.mark.xfail(
    reason="Encoding uses bitwise OR with an unmasked end; negative run ends corrupt the encoding.",
    strict=False,
)
def test_negative_run_ending_below_zero_is_contained():
    ranges = intranges_from_list([-5, -4])
    assert intranges_contain(-5, ranges) is True
    assert intranges_contain(-4, ranges) is True


# ---------------------------------------------------------------------------
# Equivalent mutant: `left <= int_` -> `left < int_` in intranges_contain
#
# No test can kill this change. The left branch only inspects index pos - 1.
# bisect_left guarantees that every element before pos is < encode(int_, 0),
# so ranges[pos - 1] < int_ << 32. For any valid encoding (0 <= end < 2**32)
# that means its start is strictly less than int_, so `left == int_` is
# unreachable there and the comparison's operator cannot change the result.
# The left branch is unchanged, and no test is added for it.
# ---------------------------------------------------------------------------
