import itertools
import random
from collections.abc import Sequence

import pytest

import intranges


def pack(*pairs):
    """Build the documented encoding independently of the module's helpers."""
    return tuple((start << 32) | end for start, end in pairs)


def reference_pairs(values):
    """Maximal half-open runs, computed differently from the implementation."""
    present = set(values)
    starts = sorted(x for x in present if x - 1 not in present)
    ends = sorted(x + 1 for x in present if x + 1 not in present)
    return list(zip(starts, ends))


@pytest.mark.parametrize(
    "values, pairs",
    [
        ([], []),
        ([0], [(0, 1)]),
        ([5], [(5, 6)]),
        ([1, 2], [(1, 3)]),
        ([1, 3], [(1, 2), (3, 4)]),
        ([0, 1, 2, 3], [(0, 4)]),
        ([3, 1, 2], [(1, 4)]),
        ([10, 1, 11, 2, 20], [(1, 3), (10, 12), (20, 21)]),
        ([1, 2, 3, 5], [(1, 4), (5, 6)]),
        ([1, 3, 4, 5], [(1, 2), (3, 6)]),
        ([0x10FFFF], [(0x10FFFF, 0x110000)]),
        ([0x7FFFFFFF, 0x80000000], [(0x7FFFFFFF, 0x80000001)]),
        ([0xFFFFFFFD, 0xFFFFFFFE], [(0xFFFFFFFD, 0xFFFFFFFF)]),
    ],
)
def test_from_list_encoding(values, pairs):
    result = intranges.intranges_from_list(values)

    assert isinstance(result, tuple)
    assert result == pack(*pairs)


def test_from_list_does_not_mutate_input():
    values = [5, 1, 4, 2]

    intranges.intranges_from_list(values)

    assert values == [5, 1, 4, 2]


@pytest.mark.parametrize(
    "value, expected",
    [
        (0, False),
        (9, False),
        (10, True),
        (11, True),
        (12, True),
        (13, False),
        (19, False),
        (20, True),
        (21, False),
        (29, False),
        (30, True),
        (31, True),
        (32, False),
        (1000, False),
    ],
)
def test_contain_boundaries(value, expected):
    ranges = pack((10, 13), (20, 21), (30, 32))

    assert intranges.intranges_contain(value, ranges) is expected


@pytest.mark.parametrize("value", [0, 1, 0x10FFFF, 0xFFFFFFFE])
def test_contain_on_empty_ranges(value):
    assert intranges.intranges_contain(value, ()) is False


@pytest.mark.parametrize(
    "value, expected",
    [
        (0, True),
        (1, False),
        (0x7FFFFFFF, True),
        (0x80000000, True),
        (0x80000001, False),
        (0xFFFFFFFD, False),
        (0xFFFFFFFE, True),
        (0xFFFFFFFF, False),
    ],
)
def test_contain_extreme_values(value, expected):
    ranges = intranges.intranges_from_list(
        [0, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFE]
    )

    assert intranges.intranges_contain(value, ranges) is expected


@pytest.mark.parametrize(
    "values",
    [
        [1, 1],
        [1, 1, 2, 3],
        [1, 2, 2, 3],
        [1, 2, 3, 3],
        [7, 5, 7, 5, 6, 9, 9],
    ],
)
def test_duplicates_preserve_membership(values):
    ranges = intranges.intranges_from_list(values)

    for x in range(12):
        assert intranges.intranges_contain(x, ranges) is (x in values)


def test_every_subset_of_small_universe():
    universe = range(9)
    for size in range(len(universe) + 1):
        for subset in itertools.combinations(universe, size):
            values = list(reversed(subset))

            ranges = intranges.intranges_from_list(values)

            assert ranges == pack(*reference_pairs(subset)), subset
            for x in range(11):
                assert intranges.intranges_contain(x, ranges) is (x in subset), (
                    subset,
                    x,
                )


@pytest.mark.parametrize("seed", range(20))
def test_random_sparse_and_dense_lists(seed):
    rng = random.Random(seed)
    base = rng.choice([0, 0xD800, 0x10F000, 0xFFFF0000])
    values = rng.sample(range(base, base + 500), rng.randint(1, 400))

    ranges = intranges.intranges_from_list(values)

    assert ranges == pack(*reference_pairs(values))
    present = set(values)
    for x in range(max(0, base - 2), base + 503):
        assert intranges.intranges_contain(x, ranges) is (x in present), x


class CountingRanges(Sequence):
    def __init__(self, items):
        self.items = items
        self.reads = 0

    def __len__(self):
        return len(self.items)

    def __getitem__(self, index):
        item = self.items[index]
        self.reads += len(item) if isinstance(index, slice) else 1
        return item


@pytest.mark.parametrize("value", [0, 1, 50_000, 50_001, 99_998, 99_999, 200_000])
def test_contain_is_logarithmic(value):
    ranges = CountingRanges(pack(*((i, i + 1) for i in range(0, 100_000, 2))))

    result = intranges.intranges_contain(value, ranges)

    assert result is (value < 100_000 and value % 2 == 0)
    assert ranges.reads <= 40
