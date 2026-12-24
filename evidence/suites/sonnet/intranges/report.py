# Notes on the two surviving mutants. Neither can be caught by a test that uses
# the module as documented, so no assertion was added for them.
#
# 958c38 (`left <= int_` -> `left < int_`): equivalent for every input.
# bisect_left guarantees ranges[pos - 1] < (int_ << 32), so `left < int_`
# always holds in that branch and `left == int_` cannot occur there.
#
# a5d5ea (`_encode_range(int_, 0)` -> `_encode_range(int_, 1)`): equivalent for
# every valid `ranges`. The search position changes only if an encoded range
# equals (int_ << 32), which is a range with end == 0. intranges_from_list
# never produces one, because end > start >= 0. The tool's example, (1, 0), is
# unsorted and contains an empty range, so asserting its result would lock in
# behaviour on malformed input.

import random

import pytest

import intranges
from intranges import intranges_contain, intranges_from_list

# Largest value whose exclusive end still fits in the 32-bit end field.
MAX_VALUE = 2**32 - 2


def encode(start, end):
    return (start << 32) | end


def decode_all(ranges):
    return [(r >> 32, r & 0xFFFFFFFF) for r in ranges]


@pytest.mark.parametrize(
    "values, expected",
    [
        ([], []),
        ([0], [(0, 1)]),
        ([5], [(5, 6)]),
        ([1, 2, 3], [(1, 4)]),
        ([1, 3, 5], [(1, 2), (3, 4), (5, 6)]),
        ([1, 2, 4, 5, 6, 9], [(1, 3), (4, 7), (9, 10)]),
        ([3, 1, 2], [(1, 4)]),
        ([10, 0, 11, 1], [(0, 2), (10, 12)]),
        ([MAX_VALUE], [(MAX_VALUE, MAX_VALUE + 1)]),
        ([MAX_VALUE - 1, MAX_VALUE], [(MAX_VALUE - 1, MAX_VALUE + 1)]),
    ],
)
def test_from_list(values, expected):
    result = intranges_from_list(values)

    assert isinstance(result, tuple)
    assert decode_all(result) == expected


def test_from_list_does_not_mutate_input():
    values = [3, 1, 2]

    intranges_from_list(values)

    assert values == [3, 1, 2]


def test_from_list_long_run_is_a_single_range():
    assert intranges_from_list(list(range(100, 10_100))) == (encode(100, 10_100),)


@pytest.mark.parametrize(
    "start, end",
    [(0, 0), (0, 1), (1, 2), (0x41, 0x5B), (MAX_VALUE, MAX_VALUE + 1)],
)
def test_encode_decode_round_trip(start, end):
    encoded = intranges._encode_range(start, end)

    assert encoded == encode(start, end)
    assert intranges._decode_range(encoded) == (start, end)


@pytest.mark.parametrize(
    "value, expected",
    [
        (-1, False),
        (0, False),
        (9, False),
        (10, True),
        (11, True),
        (19, True),
        (20, False),
        (29, False),
        (30, True),
        (31, False),
        (39, False),
        (40, True),
        (49, True),
        (50, False),
        (2**32, False),
        (2**40, False),
    ],
)
def test_contain_boundaries(value, expected):
    ranges = (encode(10, 20), encode(30, 31), encode(40, 50))

    assert intranges_contain(value, ranges) is expected


@pytest.mark.parametrize("value", [-1, 0, 1, MAX_VALUE])
def test_contain_empty_ranges(value):
    assert intranges_contain(value, ()) is False


@pytest.mark.parametrize(
    "value, expected",
    [
        (0, True),
        (1, False),
        (MAX_VALUE - 1, False),
        (MAX_VALUE, True),
        (MAX_VALUE + 1, False),
    ],
)
def test_contain_extreme_values(value, expected):
    ranges = intranges_from_list([0, MAX_VALUE])

    assert intranges_contain(value, ranges) is expected


@pytest.mark.parametrize(
    "values",
    [
        [1, 1],
        [1, 1, 2],
        [1, 2, 2, 3],
        [1, 2, 3, 3],
        [7, 5, 7, 5, 6, 9, 9],
    ],
)
def test_duplicates_preserve_membership(values):
    ranges = intranges_from_list(values)

    for candidate in range(min(values) - 2, max(values) + 3):
        assert intranges_contain(candidate, ranges) is (candidate in values)


@pytest.mark.parametrize("seed", range(50))
def test_random_lists_match_set_membership(seed):
    rng = random.Random(seed)
    values = rng.sample(range(200), rng.randint(0, 200))
    expected = set(values)

    ranges = intranges_from_list(values)
    decoded = decode_all(ranges)

    assert all(start < end for start, end in decoded)
    assert all(left[1] < right[0] for left, right in zip(decoded, decoded[1:]))
    assert {x for start, end in decoded for x in range(start, end)} == expected
    for candidate in range(-2, 203):
        assert intranges_contain(candidate, ranges) is (candidate in expected)
