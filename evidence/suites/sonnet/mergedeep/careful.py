from collections import Counter, OrderedDict, defaultdict
from types import MappingProxyType

import pytest

from mergedeep import Strategy, merge

TYPESAFE_STRATEGIES = [
    Strategy.TYPESAFE,
    Strategy.TYPESAFE_REPLACE,
    Strategy.TYPESAFE_ADDITIVE,
]
REPLACING_STRATEGIES = [
    Strategy.REPLACE,
    Strategy.TYPESAFE,
    Strategy.TYPESAFE_REPLACE,
]
ADDITIVE_STRATEGIES = [Strategy.ADDITIVE, Strategy.TYPESAFE_ADDITIVE]
ALL_STRATEGIES = list(Strategy)


class Item:
    """Mutable object that is hashable by identity, so copies are detectable."""

    def __init__(self):
        self.data = []


class MyList(list):
    pass


class MyDict(dict):
    pass


def test_strategy_members():
    assert {s.name: s.value for s in Strategy} == {
        "REPLACE": 0,
        "ADDITIVE": 1,
        "TYPESAFE": 2,
        "TYPESAFE_REPLACE": 3,
        "TYPESAFE_ADDITIVE": 4,
    }


# Basic behavior


def test_returns_the_destination_object():
    dst = {"a": 1}
    result = merge(dst, {"b": 2})
    assert result is dst
    assert dst == {"a": 1, "b": 2}


def test_no_sources_leaves_destination_unchanged():
    dst = {"a": [1]}
    assert merge(dst) is dst
    assert dst == {"a": [1]}


def test_empty_source_and_empty_destination():
    assert merge({"a": 1}, {}) == {"a": 1}
    assert merge({}, {"a": 1}) == {"a": 1}


def test_default_strategy_is_replace():
    assert merge({"a": [1], "b": 1}, {"a": [2], "b": "x"}) == {"a": [2], "b": "x"}


def test_sources_are_applied_in_order():
    result = merge({"a": 0}, {"a": 1, "b": 1}, {"a": 2, "c": 2}, {"c": 3})
    assert result == {"a": 2, "b": 1, "c": 3}


def test_strategy_applies_to_every_source():
    result = merge({"a": [0]}, {"a": [1]}, {"a": [2]}, strategy=Strategy.ADDITIVE)
    assert result == {"a": [0, 1, 2]}


def test_strategy_must_be_passed_by_keyword():
    with pytest.raises(TypeError):
        merge({}, {"a": 1}, Strategy.ADDITIVE)


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_nested_mappings_are_merged_recursively(strategy):
    dst = {"a": {"b": {"c": 1, "keep": 2}, "other": 3}}
    inner = dst["a"]["b"]
    merge(dst, {"a": {"b": {"c": 10, "new": 4}}}, strategy=strategy)
    assert dst == {"a": {"b": {"c": 10, "keep": 2, "new": 4}, "other": 3}}
    assert dst["a"]["b"] is inner


@pytest.mark.parametrize(
    "old, new",
    [({"x": 1}, 5), (5, {"x": 1}), ({"x": 1}, [1]), ([1], {"x": 1}), (1, None), (None, 1)],
)
def test_replace_between_different_types(old, new):
    assert merge({"a": old}, {"a": new}) == {"a": new}


def test_non_dict_mappings_as_sources():
    dst = {"a": {"x": 1}}
    merge(dst, MappingProxyType({"a": MappingProxyType({"y": 2})}))
    assert dst == {"a": {"x": 1, "y": 2}}


def test_non_dict_destination():
    dst = OrderedDict(a=defaultdict(int, x=1))
    result = merge(dst, {"a": {"y": 2}})
    assert result is dst
    assert isinstance(dst["a"], defaultdict)
    assert dst == {"a": {"x": 1, "y": 2}}


# Copying and source immutability


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_new_keys_are_deep_copied(strategy):
    src = {"a": [[1]], "n": {"b": {"c": []}}}
    dst = merge({"n": {}}, src, strategy=strategy)
    assert dst == src
    assert dst["a"] is not src["a"]
    assert dst["a"][0] is not src["a"][0]
    assert dst["n"]["b"] is not src["n"]["b"]
    assert dst["n"]["b"]["c"] is not src["n"]["b"]["c"]


@pytest.mark.parametrize("strategy", REPLACING_STRATEGIES)
def test_replaced_values_are_deep_copied(strategy):
    src = {"a": [[2]]}
    dst = merge({"a": [1]}, src, strategy=strategy)
    assert dst == {"a": [[2]]}
    assert dst["a"] is not src["a"]
    assert dst["a"][0] is not src["a"][0]


def test_additive_fallback_replacement_is_deep_copied():
    src = {"a": [[2]]}
    dst = merge({"a": 1}, src, strategy=Strategy.ADDITIVE)
    assert dst["a"] == [[2]]
    assert dst["a"] is not src["a"]
    assert dst["a"][0] is not src["a"][0]


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_later_sources_do_not_mutate_earlier_sources(strategy):
    first = {"a": {"l": [1], "c": Counter(x=1)}}
    second = {"a": {"l": [2], "c": Counter(x=2), "z": 1}}
    merge({}, first, second, strategy=strategy)
    assert first == {"a": {"l": [1], "c": Counter(x=1)}}
    assert second == {"a": {"l": [2], "c": Counter(x=2), "z": 1}}


# Identical objects


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
@pytest.mark.parametrize(
    "value", [[1], {1}, (1,), Counter(a=1), "text", Item()]
)
def test_same_object_is_left_untouched(strategy, value):
    dst = {"k": value}
    before = len(value) if hasattr(value, "__len__") else None
    merge(dst, {"k": value}, strategy=strategy)
    if isinstance(value, Counter):
        # Counters take the same-object path too, so counts must not double.
        assert value == Counter(a=1)
    assert dst["k"] is value
    if before is not None:
        assert len(value) == before


# Counter with replacing strategies


@pytest.mark.parametrize("strategy", REPLACING_STRATEGIES)
def test_counters_are_merged_like_dicts_when_replacing(strategy):
    original = Counter(a=1, b=2)
    src = Counter(a=5, c=3)
    dst = merge({"k": original}, {"k": src}, strategy=strategy)
    assert dst["k"] is original
    assert isinstance(dst["k"], Counter)
    assert dst["k"] == Counter(a=5, b=2, c=3)
    assert src == Counter(a=5, c=3)


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_new_counter_is_copied(strategy):
    src = Counter(a=1)
    dst = merge({}, {"k": src}, strategy=strategy)
    assert isinstance(dst["k"], Counter)
    assert dst["k"] == src
    assert dst["k"] is not src


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_counter_and_dict_are_merged_as_mappings(strategy):
    a = merge({"k": Counter(x=1, y=1)}, {"k": {"x": 5}}, strategy=strategy)
    assert isinstance(a["k"], Counter)
    assert a["k"] == {"x": 5, "y": 1}

    b = merge({"k": {"x": 1, "y": 1}}, {"k": Counter(x=5)}, strategy=strategy)
    assert type(b["k"]) is dict
    assert b["k"] == {"x": 5, "y": 1}


def test_counter_replaces_non_mapping():
    assert merge({"k": 1}, {"k": Counter(a=1)})["k"] == Counter(a=1)
    assert merge({"k": Counter(a=1)}, {"k": 1})["k"] == 1


# Additive strategies


@pytest.mark.parametrize("strategy", ADDITIVE_STRATEGIES)
def test_additive_list_extends_in_place(strategy):
    original = [1, 2]
    src = [2, [3]]
    dst = merge({"k": original}, {"k": src}, strategy=strategy)
    assert dst["k"] is original
    assert original == [1, 2, 2, [3]]
    assert original[3] is not src[1]
    assert src == [2, [3]]


@pytest.mark.parametrize("strategy", ADDITIVE_STRATEGIES)
def test_additive_set_updates_in_place(strategy):
    original = {1, 2}
    src = {2, 3}
    dst = merge({"k": original}, {"k": src}, strategy=strategy)
    assert dst["k"] is original
    assert original == {1, 2, 3}
    assert src == {2, 3}


@pytest.mark.parametrize("strategy", ADDITIVE_STRATEGIES)
def test_additive_set_elements_are_deep_copied(strategy):
    item = Item()
    dst = merge({"k": set()}, {"k": {item}}, strategy=strategy)
    assert len(dst["k"]) == 1
    assert item not in dst["k"]


@pytest.mark.parametrize("strategy", ADDITIVE_STRATEGIES)
def test_additive_tuple_concatenates(strategy):
    original = (1, 2)
    src = (2, [3])
    dst = merge({"k": original}, {"k": src}, strategy=strategy)
    assert dst["k"] == (1, 2, 2, [3])
    assert dst["k"][3] is not src[1]
    assert original == (1, 2)


@pytest.mark.parametrize("strategy", ADDITIVE_STRATEGIES)
def test_additive_counter_adds_counts_in_place(strategy):
    original = Counter(a=1, b=2, c=1)
    src = Counter(a=3, c=-4, d=1)
    dst = merge({"k": original}, {"k": src}, strategy=strategy)
    assert dst["k"] is original
    assert dict(original) == {"a": 4, "b": 2, "c": -3, "d": 1}
    assert dict(src) == {"a": 3, "c": -4, "d": 1}


@pytest.mark.parametrize("strategy", ADDITIVE_STRATEGIES)
def test_additive_counter_keys_are_deep_copied(strategy):
    item = Item()
    dst = merge({"k": Counter()}, {"k": Counter({item: 2})}, strategy=strategy)
    assert list(dst["k"].values()) == [2]
    assert item not in dst["k"]


@pytest.mark.parametrize("strategy", ADDITIVE_STRATEGIES)
def test_additive_works_at_depth(strategy):
    dst = {"a": {"b": {"l": [1], "s": {1}, "t": (1,), "c": Counter(x=1)}}}
    src = {"a": {"b": {"l": [2], "s": {2}, "t": (2,), "c": Counter(x=1)}}}
    merge(dst, src, strategy=strategy)
    assert dst == {"a": {"b": {"l": [1, 2], "s": {1, 2}, "t": (1, 2), "c": Counter(x=2)}}}


@pytest.mark.parametrize(
    "old, new",
    [
        ([1], (2,)),
        ((1,), [2]),
        ([1], {2}),
        ({1}, [2]),
        ((1,), {2}),
        ([1], 2),
        ({1}, 2),
        ((1,), 2),
        (1, 2),
        ("ab", "cd"),
        (frozenset({1}), frozenset({2})),
        (Counter(a=1), 3),
    ],
)
def test_additive_replaces_values_that_cannot_be_combined(old, new):
    dst = merge({"k": old}, {"k": new}, strategy=Strategy.ADDITIVE)
    assert dst["k"] == new
    assert type(dst["k"]) is type(new)


def test_additive_combines_list_subclasses():
    dst = merge({"k": MyList([1])}, {"k": [2]}, strategy=Strategy.ADDITIVE)
    assert type(dst["k"]) is MyList
    assert dst["k"] == [1, 2]


# Typesafe strategies


@pytest.mark.parametrize("strategy", TYPESAFE_STRATEGIES)
@pytest.mark.parametrize(
    "old, new",
    [
        (1, "1"),
        (1, 1.0),
        (1, True),
        (None, 1),
        ([1], (1,)),
        ({1}, frozenset({1})),
        ([1], MyList([1])),
        (MyList([1]), [1]),
        ({"a": 1}, 1),
        (1, {"a": 1}),
        (Counter(), []),
    ],
)
def test_typesafe_raises_on_type_mismatch(strategy, old, new):
    dst = {"k": old}
    with pytest.raises(TypeError) as exc:
        merge(dst, {"k": new}, strategy=strategy)
    assert str(exc.value) == (
        f'destination type: {type(old)} differs from source type: {type(new)} for key: "k"'
    )
    assert dst["k"] is old


@pytest.mark.parametrize("strategy", TYPESAFE_STRATEGIES)
def test_typesafe_raises_at_depth(strategy):
    with pytest.raises(TypeError, match='for key: "c"'):
        merge({"a": {"b": {"c": 1}}}, {"a": {"b": {"c": "x"}}}, strategy=strategy)


@pytest.mark.parametrize("strategy", TYPESAFE_STRATEGIES)
def test_typesafe_checks_every_source(strategy):
    with pytest.raises(TypeError):
        merge({}, {"k": 1}, {"k": "x"}, strategy=strategy)


@pytest.mark.parametrize("strategy", TYPESAFE_STRATEGIES)
def test_typesafe_allows_merging_different_mapping_types(strategy):
    dst = merge({"k": {"a": 1}}, {"k": MyDict(b=2)}, strategy=strategy)
    assert dst == {"k": {"a": 1, "b": 2}}


@pytest.mark.parametrize("strategy", [Strategy.TYPESAFE, Strategy.TYPESAFE_REPLACE])
@pytest.mark.parametrize(
    "old, new", [([1], [2]), ((1,), (2,)), ({1}, {2}), (1, 2), ("a", "b")]
)
def test_typesafe_replace_replaces_matching_types(strategy, old, new):
    assert merge({"k": old}, {"k": new}, strategy=strategy) == {"k": new}
