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


# Characterizes the current encoding of duplicates: a repeated value ends the
# current run, so the resulting ranges may repeat or overlap.
@pytest.mark.parametrize(
    "values, expected",
    [
        ([1, 1], [(1, 2), (1, 2)]),
        ([1, 1, 2], [(1, 2), (1, 3)]),
        ([1, 2, 2, 3], [(1, 3), (2, 4)]),
        ([1, 2, 3, 3], [(1, 4), (3, 4)]),
        ([1000, 1000, 1001], [(1000, 1001), (1000, 1002)]),
    ],
)
def test_from_list_duplicate_representation(values, expected):
    assert decode_all(intranges_from_list(values)) == expected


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


@pytest.mark.parametrize("offset", [0, 1000, 0x10FF00, MAX_VALUE - 199])
@pytest.mark.parametrize("seed", range(50))
def test_random_lists_match_set_membership(seed, offset):
    rng = random.Random(seed)
    values = rng.sample(range(offset, offset + 200), rng.randint(0, 200))
    expected = set(values)

    ranges = intranges_from_list(values)
    decoded = decode_all(ranges)

    assert all(start < end for start, end in decoded)
    assert all(left[1] < right[0] for left, right in zip(decoded, decoded[1:]))
    assert {x for start, end in decoded for x in range(start, end)} == expected
    for candidate in range(offset - 2, offset + 203):
        assert intranges_contain(candidate, ranges) is (candidate in expected)
