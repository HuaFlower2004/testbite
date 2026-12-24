import random

import pytest

from intranges import (
    _decode_range,
    _encode_range,
    intranges_contain,
    intranges_from_list,
)

MAX_END = 2**32 - 1  # largest end value that fits in the 32-bit end field


def decode_all(ranges):
    return [_decode_range(r) for r in ranges]


def reference_runs(values):
    """Canonical representation: maximal half-open runs of set(values)."""
    runs = []
    for x in sorted(set(values)):
        if runs and runs[-1][1] == x:
            runs[-1] = (runs[-1][0], x + 1)
        else:
            runs.append((x, x + 1))
    return runs


def assert_canonical(ranges):
    """Every range is non-empty, and ranges are sorted, disjoint and non-adjacent."""
    decoded = decode_all(ranges)
    for start, end in decoded:
        assert start < end, f"empty or inverted range {(start, end)}"
    for (_, e1), (s2, _) in zip(decoded, decoded[1:]):
        assert e1 < s2, "ranges overlap or are adjacent"
    return decoded


# ---------------------------------------------------------------------------
# Encoding helpers
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "start, end",
    [
        (0, 0),
        (0, 1),
        (1, 2),
        (5, 10),
        (123, 456),
        (2**31, 2**31 + 5),
        (2**31 - 1, 2**31),
        (0, MAX_END),
        (MAX_END - 1, MAX_END),
        (2**32 - 10, MAX_END),
    ],
)
def test_encode_decode_round_trip(start, end):
    assert _decode_range(_encode_range(start, end)) == (start, end)


def test_encode_layout_is_start_shifted_32_bits_or_end():
    assert _encode_range(0, 0) == 0
    assert _encode_range(1, 2) == (1 << 32) | 2
    assert _encode_range(3, 5) == (3 << 32) | 5
    assert _encode_range(2**31, 2**31 + 5) == (2**31 << 32) | (2**31 + 5)


def test_decode_returns_pair_of_plain_ints():
    start, end = _decode_range(_encode_range(7, 9))
    assert type(start) is int
    assert type(end) is int


def test_encode_orders_by_start_then_end():
    assert _encode_range(1, 100) < _encode_range(2, 0)
    assert _encode_range(3, 4) < _encode_range(3, 5)
    assert _encode_range(3, 5) < _encode_range(4, 0)


# ---------------------------------------------------------------------------
# intranges_from_list: representation
# ---------------------------------------------------------------------------

def test_empty_list_gives_empty_tuple():
    assert intranges_from_list([]) == ()


def test_returns_tuple_of_plain_ints():
    ranges = intranges_from_list([1, 2, 3, 9])
    assert isinstance(ranges, tuple)
    assert all(type(r) is int for r in ranges)


def test_exact_encoded_values():
    assert intranges_from_list([1, 2, 3]) == ((1 << 32) | 4,)
    assert intranges_from_list([1, 3]) == ((1 << 32) | 2, (3 << 32) | 4)


def test_single_element():
    assert decode_all(intranges_from_list([7])) == [(7, 8)]


def test_single_consecutive_run():
    assert decode_all(intranges_from_list([1, 2, 3])) == [(1, 4)]


def test_run_starting_at_zero():
    assert decode_all(intranges_from_list([0, 1, 2])) == [(0, 3)]


def test_two_element_run():
    assert decode_all(intranges_from_list([5, 6])) == [(5, 7)]


def test_multiple_separate_runs():
    values = [1, 2, 5, 6, 7, 10]
    assert decode_all(intranges_from_list(values)) == [(1, 3), (5, 8), (10, 11)]


def test_gap_of_one_splits_runs():
    assert decode_all(intranges_from_list([1, 3])) == [(1, 2), (3, 4)]


@pytest.mark.parametrize(
    "values, expected",
    [
        ([10, 1, 7, 2, 6, 5], [(1, 3), (5, 8), (10, 11)]),
        ([5, 4, 3], [(3, 6)]),
        ([9, 8, 1], [(1, 2), (8, 10)]),
    ],
)
def test_unsorted_input_is_sorted(values, expected):
    assert decode_all(intranges_from_list(values)) == expected


@pytest.mark.parametrize(
    "values",
    [
        [4, 4, 4, 4],
        [1, 2, 2, 3],
        [1, 1, 2, 2, 2, 5],
        [5, 1, 5, 1, 2],
        [3, 3, 5, 5],
    ],
)
def test_duplicates_do_not_change_membership(values):
    ranges = intranges_from_list(values)
    for start, end in decode_all(ranges):
        assert start < end
    reference = set(values)
    for x in range(-1, 10):
        assert intranges_contain(x, ranges) is (x in reference)


@pytest.mark.parametrize(
    "values, expected",
    [
        ([4, 4, 4, 4], [(4, 5)]),
        ([1, 2, 2, 3], [(1, 4)]),
        ([1, 1, 2, 2, 2, 5], [(1, 3), (5, 6)]),
        ([5, 1, 5, 1, 2], [(1, 3), (5, 6)]),
        ([3, 3, 5, 5], [(3, 4), (5, 6)]),
    ],
)
def test_deduplicated_input_gives_canonical_runs(values, expected):
    unique = sorted(set(values))
    assert decode_all(intranges_from_list(unique)) == expected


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
    assert_canonical(intranges_from_list(values))


def test_large_consecutive_run_is_single_range():
    values = list(range(0, 100_000))
    assert decode_all(intranges_from_list(values)) == [(0, 100_000)]


def test_alternating_values_yield_one_range_per_value():
    values = list(range(0, 100, 2))
    ranges = intranges_from_list(values)
    assert len(ranges) == len(values)
    assert decode_all(ranges) == [(v, v + 1) for v in values]


def test_many_runs_count_and_extents():
    values = []
    for block in range(50):
        base = block * 10
        values.extend([base, base + 1, base + 2])
    ranges = intranges_from_list(values)
    assert len(ranges) == 50
    assert decode_all(ranges) == [(block * 10, block * 10 + 3) for block in range(50)]


@pytest.mark.parametrize("big", [2**31 - 1, 2**31, 2**31 + 1, 2**32 - 3])
def test_values_around_32_bit_boundaries(big):
    ranges = intranges_from_list([big, big + 1])
    assert decode_all(ranges) == [(big, big + 2)]
    assert intranges_contain(big - 1, ranges) is False
    assert intranges_contain(big, ranges) is True
    assert intranges_contain(big + 1, ranges) is True
    assert intranges_contain(big + 2, ranges) is False


def test_value_at_2_pow_32_minus_1_is_contained():
    # The end 2**32 spills into the start bits, so the stored encoding is
    # lossy; the membership query for the single value still succeeds.
    ranges = intranges_from_list([2**32 - 1])
    assert intranges_contain(2**32 - 1, ranges) is True


# ---------------------------------------------------------------------------
# intranges_contain
# ---------------------------------------------------------------------------

def test_contain_empty_ranges_is_false():
    assert intranges_contain(0, ()) is False
    assert intranges_contain(42, ()) is False
    assert intranges_contain(2**31, ()) is False


def test_contain_returns_bool():
    ranges = intranges_from_list([1, 2, 3])
    assert isinstance(intranges_contain(2, ranges), bool)
    assert isinstance(intranges_contain(99, ranges), bool)


def test_contain_every_original_element():
    values = [1, 2, 5, 6, 7, 10]
    ranges = intranges_from_list(values)
    for v in values:
        assert intranges_contain(v, ranges) is True


def test_contain_interior_of_first_range():
    ranges = intranges_from_list([1, 2, 3, 10, 11, 12])
    assert intranges_contain(2, ranges) is True


def test_contain_interior_of_last_range():
    ranges = intranges_from_list([1, 2, 3, 10, 11, 12])
    assert intranges_contain(11, ranges) is True


def test_contain_interior_of_middle_range():
    ranges = intranges_from_list([1, 2, 3, 10, 11, 12, 20, 21, 22])
    assert intranges_contain(21, ranges) is True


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
    assert intranges_contain(9, ranges) is False
    assert intranges_contain(13, ranges) is False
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
    assert intranges_contain(-1, ranges) is False


def test_contain_large_range_interior_and_edges():
    ranges = intranges_from_list(list(range(1000, 2000)))
    assert intranges_contain(1000, ranges) is True
    assert intranges_contain(1500, ranges) is True
    assert intranges_contain(1999, ranges) is True
    assert intranges_contain(999, ranges) is False
    assert intranges_contain(2000, ranges) is False


def test_contain_near_32_bit_boundary():
    big = 2**31
    ranges = intranges_from_list(list(range(big - 2, big + 3)))
    for x in range(big - 2, big + 3):
        assert intranges_contain(x, ranges) is True
    assert intranges_contain(big - 3, ranges) is False
    assert intranges_contain(big + 3, ranges) is False


def test_contain_duplicates_in_input():
    ranges = intranges_from_list([3, 3, 3, 8, 8, 9])
    assert intranges_contain(3, ranges) is True
    assert intranges_contain(4, ranges) is False
    assert intranges_contain(8, ranges) is True
    assert intranges_contain(9, ranges) is True
    assert intranges_contain(10, ranges) is False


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
# Property-style checks against a reference (stdlib random, fixed seeds)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("seed", range(40))
def test_random_small_domain_matches_reference(seed):
    rng = random.Random(seed)
    values = [rng.randint(0, 120) for _ in range(rng.randint(0, 60))]
    reference = set(values)

    # Canonical form is checked on the deduplicated input.
    unique_ranges = intranges_from_list(sorted(reference))
    assert decode_all(unique_ranges) == reference_runs(values)

    # Membership must be exact for the original (possibly duplicated) input.
    ranges = intranges_from_list(values)
    for x in range(-2, 125):
        assert intranges_contain(x, ranges) is (x in reference), (
            f"mismatch at {x} for values={values}"
        )


@pytest.mark.parametrize("seed", range(30))
def test_random_large_domain_is_canonical_and_exact(seed):
    rng = random.Random(1000 + seed)
    limit = 2**32 - 2
    values = []
    for _ in range(rng.randint(1, 40)):
        base = rng.randint(0, limit)
        length = rng.randint(1, 6)
        values.extend(base + i for i in range(length) if base + i <= limit)
    values += [rng.randint(0, limit) for _ in range(rng.randint(0, 20))]
    rng.shuffle(values)

    reference = set(values)

    # Canonical form is checked on the deduplicated input.
    unique = sorted(reference)
    ranges_unique = intranges_from_list(unique)
    decoded = assert_canonical(ranges_unique)
    assert decoded == reference_runs(values)

    # Membership must be exact for the original input.
    ranges = intranges_from_list(values)
    for v in values:
        for probe in (v - 1, v, v + 1):
            assert intranges_contain(probe, ranges) is (probe in reference), (
                f"mismatch at {probe}"
            )


@pytest.mark.parametrize("seed", range(10))
def test_random_ranges_cover_exactly_the_values_without_overlap(seed):
    rng = random.Random(2000 + seed)
    values = [rng.randint(0, 500) for _ in range(rng.randint(1, 200))]
    reference = set(values)
    decoded = assert_canonical(intranges_from_list(sorted(reference)))

    total_length = sum(end - start for start, end in decoded)
    assert total_length == len(reference)

    covered = set()
    for start, end in decoded:
        covered.update(range(start, end))
    assert covered == reference


# ---------------------------------------------------------------------------
# Known limitations
# ---------------------------------------------------------------------------

@pytest.mark.xfail(
    strict=True,
    reason="Encoding uses bitwise OR with an unmasked negative end; negative values corrupt the encoding.",
)
def test_negative_run_ending_below_zero_is_contained():
    ranges = intranges_from_list([-5, -4])
    assert intranges_contain(-5, ranges) is True
    assert intranges_contain(-4, ranges) is True
