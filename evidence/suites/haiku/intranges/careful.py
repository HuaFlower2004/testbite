import random

import pytest

from intranges import (
    _decode_range,
    _encode_range,
    intranges_contain,
    intranges_from_list,
)


def _reference_runs(values):
    """Maximal runs of consecutive distinct integers, as (start, end_exclusive)."""
    runs = []
    for v in sorted(set(values)):
        if runs and runs[-1][1] == v:
            runs[-1][1] = v + 1
        else:
            runs.append([v, v + 1])
    return [(start, end) for start, end in runs]


def _encoded(runs):
    return tuple(_encode_range(start, end) for start, end in runs)


# ---------------------------------------------------------------------------
# Encoding helpers
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "start, end",
    [
        (0, 0),
        (0, 1),
        (1, 5),
        (100, 200),
        (2**31, 2**31 + 3),
        (-4, 2),
        (-1, 0),
    ],
)
def test_encode_decode_roundtrip(start, end):
    assert _decode_range(_encode_range(start, end)) == (start, end)


def test_encode_layout_is_start_shifted_by_32_or_end():
    assert _encode_range(3, 7) == (3 << 32) | 7


def test_decode_splits_start_and_end_fields():
    encoded = (42 << 32) | 99
    assert _decode_range(encoded) == (42, 99)


# ---------------------------------------------------------------------------
# intranges_from_list: representation
# ---------------------------------------------------------------------------

def test_empty_list_gives_empty_tuple():
    assert intranges_from_list([]) == ()


def test_result_is_a_tuple():
    assert isinstance(intranges_from_list([1, 2, 3]), tuple)


def test_single_element_is_a_one_element_range():
    assert intranges_from_list([7]) == (_encode_range(7, 8),)


def test_consecutive_run_collapses_to_one_range():
    assert intranges_from_list([3, 4, 5, 6]) == (_encode_range(3, 7),)


def test_separate_runs_produce_separate_ranges():
    values = [1, 2, 3, 5, 6, 9]
    expected = (
        _encode_range(1, 4),
        _encode_range(5, 7),
        _encode_range(9, 10),
    )
    assert intranges_from_list(values) == expected


def test_unsorted_input_gives_same_result_as_sorted_input():
    assert intranges_from_list([9, 5, 1, 3, 6, 2]) == intranges_from_list(
        [1, 2, 3, 5, 6, 9]
    )


def test_input_list_is_not_mutated():
    values = [5, 1, 3, 2, 4]
    snapshot = list(values)
    intranges_from_list(values)
    assert values == snapshot


def test_ranges_are_strictly_increasing_for_distinct_input():
    # intranges_contain relies on the encoded ranges being sorted.
    ranges = intranges_from_list([10, 2, 3, 7, 8, 1, 20])
    assert list(ranges) == sorted(ranges)
    assert len(set(ranges)) == len(ranges)


def test_each_maximal_run_gets_exactly_one_range():
    values = [1, 2, 3, 5, 7, 8, 20]
    ranges = intranges_from_list(values)
    assert len(ranges) == len(_reference_runs(values))


def test_end_is_exclusive_in_encoding():
    # Range for {4} must end at 5, not 4.
    ranges = intranges_from_list([4])
    assert _decode_range(ranges[0]) == (4, 5)


def test_gap_of_one_creates_two_ranges():
    ranges = intranges_from_list([1, 3])
    assert ranges == (_encode_range(1, 2), _encode_range(3, 4))


# ---------------------------------------------------------------------------
# intranges_from_list + intranges_contain: membership
# ---------------------------------------------------------------------------

def test_contains_on_empty_ranges_is_false():
    ranges = intranges_from_list([])
    for x in (-1, 0, 1, 10**6):
        assert intranges_contain(x, ranges) is False


def test_contain_returns_bool():
    ranges = intranges_from_list([1, 2, 3])
    assert intranges_contain(2, ranges) is True
    assert intranges_contain(0, ranges) is False


def test_single_element_membership():
    ranges = intranges_from_list([7])
    assert intranges_contain(7, ranges)
    assert not intranges_contain(6, ranges)
    assert not intranges_contain(8, ranges)


def test_end_of_range_is_not_contained():
    # [1, 2, 3] -> range [1, 4); 4 must not be contained.
    ranges = intranges_from_list([1, 2, 3])
    assert not intranges_contain(4, ranges)
    assert not intranges_contain(0, ranges)


@pytest.mark.parametrize("x", [10, 11, 12])
def test_every_value_in_run_is_contained(x):
    ranges = intranges_from_list([10, 11, 12])
    assert intranges_contain(x, ranges)


@pytest.mark.parametrize("x", [9, 13, 0, 100])
def test_values_outside_run_are_not_contained(x):
    ranges = intranges_from_list([10, 11, 12])
    assert not intranges_contain(x, ranges)


def test_gap_value_is_not_contained():
    ranges = intranges_from_list([1, 3])
    assert intranges_contain(1, ranges)
    assert not intranges_contain(2, ranges)
    assert intranges_contain(3, ranges)


def test_membership_across_multiple_ranges_and_boundaries():
    values = [1, 2, 3, 5, 6, 9]
    ranges = intranges_from_list(values)
    for x in range(-2, 12):
        assert intranges_contain(x, ranges) == (x in values), x


def test_membership_for_value_before_first_range():
    ranges = intranges_from_list([5, 6, 7])
    assert not intranges_contain(4, ranges)


def test_membership_for_value_after_last_range():
    ranges = intranges_from_list([5, 6, 7])
    assert not intranges_contain(8, ranges)
    assert not intranges_contain(10**9, ranges)


def test_duplicates_do_not_change_membership():
    values = [1, 1, 2, 2, 3, 3, 3]
    ranges = intranges_from_list(values)
    for x in range(-1, 6):
        assert intranges_contain(x, ranges) == (x in set(values)), x


def test_unsorted_input_membership():
    values = [9, 1, 5, 3, 6, 2]
    ranges = intranges_from_list(values)
    for x in range(0, 11):
        assert intranges_contain(x, ranges) == (x in values), x


# ---------------------------------------------------------------------------
# Edge values
# ---------------------------------------------------------------------------

def test_zero_is_handled():
    ranges = intranges_from_list([0, 1])
    assert intranges_contain(0, ranges)
    assert not intranges_contain(2, ranges)


def test_negative_starts_with_nonnegative_ends():
    values = [-3, -2, -1, 0, 2]
    ranges = intranges_from_list(values)
    assert len(ranges) == 2
    for x in range(-5, 5):
        assert intranges_contain(x, ranges) == (x in values), x


def test_single_negative_value_at_minus_one():
    # Range [-1, 0) has end 0, which is representable.
    ranges = intranges_from_list([-1])
    assert intranges_contain(-1, ranges)
    assert not intranges_contain(0, ranges)
    assert not intranges_contain(-2, ranges)


def test_large_values_within_32_bit_end_field():
    values = [2**31, 2**31 + 1, 2**32 - 2]
    ranges = intranges_from_list(values)
    assert intranges_contain(2**31, ranges)
    assert intranges_contain(2**31 + 1, ranges)
    assert intranges_contain(2**32 - 2, ranges)
    assert not intranges_contain(2**31 + 2, ranges)
    assert not intranges_contain(2**32 - 1, ranges)


@pytest.mark.xfail(
    strict=True,
    reason="Known limitation: a negative range end corrupts the start field "
    "when encoded with bitwise OR.",
)
def test_negative_range_end_is_supported():
    ranges = intranges_from_list([-5, -4])
    assert intranges_contain(-5, ranges)
    assert intranges_contain(-4, ranges)


# ---------------------------------------------------------------------------
# Randomized checks against a reference implementation
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("seed", range(30))
def test_random_distinct_sets_match_reference(seed):
    rng = random.Random(seed)
    k = rng.randrange(0, 60)
    values = rng.sample(range(0, 60), k)

    ranges = intranges_from_list(values)

    assert ranges == _encoded(_reference_runs(values))

    members = set(values)
    for x in range(-2, 62):
        assert intranges_contain(x, ranges) == (x in members), (seed, x)


@pytest.mark.parametrize("seed", range(20))
def test_random_multisets_match_reference_membership(seed):
    rng = random.Random(1000 + seed)
    values = [rng.randrange(0, 40) for _ in range(rng.randrange(0, 120))]

    ranges = intranges_from_list(values)

    members = set(values)
    for x in range(-2, 42):
        assert intranges_contain(x, ranges) == (x in members), (seed, x)
