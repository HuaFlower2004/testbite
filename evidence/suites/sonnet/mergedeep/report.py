from collections import Counter, OrderedDict, defaultdict
from copy import deepcopy
from types import MappingProxyType

import pytest

from mergedeep import Strategy, merge

ALL_STRATEGIES = list(Strategy)
REPLACING = [Strategy.REPLACE, Strategy.TYPESAFE, Strategy.TYPESAFE_REPLACE]
ADDING = [Strategy.ADDITIVE, Strategy.TYPESAFE_ADDITIVE]
TYPESAFE = [Strategy.TYPESAFE, Strategy.TYPESAFE_REPLACE, Strategy.TYPESAFE_ADDITIVE]


class Item:
    """A hashable object whose deep copy is a distinct object."""


def test_returns_the_destination_object():
    destination = {"a": 1}

    result = merge(destination, {"b": 2})

    assert result is destination
    assert destination == {"a": 1, "b": 2}


def test_without_sources_destination_is_unchanged():
    destination = {"a": {"b": 1}}

    result = merge(destination)

    assert result is destination
    assert result == {"a": {"b": 1}}


@pytest.mark.parametrize(
    "destination, source, expected",
    [
        ({}, {}, {}),
        ({}, {"a": 1}, {"a": 1}),
        ({"a": 1}, {}, {"a": 1}),
        ({"a": 1}, {"a": 2}, {"a": 2}),
        ({"a": 1}, {"a": None}, {"a": None}),
        ({"a": None}, {"a": 1}, {"a": 1}),
        ({"a": {"b": 1}}, {"a": 2}, {"a": 2}),
        ({"a": 2}, {"a": {"b": 1}}, {"a": {"b": 1}}),
        ({1: "a", (2, 3): "b"}, {1: "c"}, {1: "c", (2, 3): "b"}),
    ],
)
def test_default_merge(destination, source, expected):
    assert merge(deepcopy(destination), source) == expected


def test_multiple_sources_are_applied_in_order():
    result = merge({"a": 0}, {"a": 1, "b": 1}, {"a": 2, "c": 2}, {"c": 3})

    assert result == {"a": 2, "b": 1, "c": 3}


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_nested_mappings_are_merged_recursively(strategy):
    inner = {"x": 1}
    destination = {"a": {"b": inner}}

    merge(destination, {"a": {"b": {"y": 2}, "c": 3}}, strategy=strategy)

    assert destination == {"a": {"b": {"x": 1, "y": 2}, "c": 3}}
    assert destination["a"]["b"] is inner


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_new_values_are_deep_copied(strategy):
    source = {"a": {"b": [{"c": 1}]}}

    result = merge({}, source, strategy=strategy)

    assert result == source
    assert result["a"] is not source["a"]
    assert result["a"]["b"] is not source["a"]["b"]
    assert result["a"]["b"][0] is not source["a"]["b"][0]


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_conflicting_values_are_not_shared_with_source(strategy):
    source = {"a": [{"n": 2}]}

    result = merge({"a": [{"n": 1}]}, source, strategy=strategy)
    result["a"][-1]["n"] = 99

    assert source == {"a": [{"n": 2}]}


@pytest.mark.parametrize("strategy", ADDING)
def test_added_set_elements_are_deep_copied(strategy):
    old, new = Item(), Item()

    result = merge({"k": {old}}, {"k": {new}}, strategy=strategy)

    assert len(result["k"]) == 2
    assert old in result["k"]
    assert new not in result["k"]


@pytest.mark.parametrize("strategy", ADDING)
def test_added_tuple_elements_are_deep_copied(strategy):
    source = {"k": ([2],)}

    result = merge({"k": ([1],)}, source, strategy=strategy)

    assert result == {"k": ([1], [2])}
    assert result["k"][1] is not source["k"][0]


@pytest.mark.parametrize("strategy", ADDING)
def test_added_counter_keys_are_deep_copied(strategy):
    old, new = Item(), Item()

    result = merge({"k": Counter({old: 1})}, {"k": Counter({new: 2})}, strategy=strategy)

    assert sorted(result["k"].values()) == [1, 2]
    assert old in result["k"]
    assert new not in result["k"]


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_sources_are_not_mutated(strategy):
    first = {"a": {"b": [1]}, "s": {1}, "t": (1,), "c": Counter(x=1)}
    second = {"a": {"b": [2]}, "s": {2}, "t": (2,), "c": Counter(x=2)}
    originals = deepcopy((first, second))

    merge({}, first, second, strategy=strategy)

    assert (first, second) == originals


@pytest.mark.parametrize("strategy", REPLACING)
@pytest.mark.parametrize(
    "old, new",
    [
        ([1, 2], [3]),
        ((1, 2), (3,)),
        ({1, 2}, {3}),
        ("ab", "c"),
    ],
)
def test_replacing_strategies_replace_collections(strategy, old, new):
    result = merge({"k": deepcopy(old)}, {"k": new}, strategy=strategy)

    assert result == {"k": new}


@pytest.mark.parametrize("strategy", ADDING)
@pytest.mark.parametrize(
    "old, new, expected",
    [
        ([1, 2], [2, 3], [1, 2, 2, 3]),
        ((1, 2), (2, 3), (1, 2, 2, 3)),
        ({1, 2}, {2, 3}, {1, 2, 3}),
        (Counter(a=1, b=2), Counter(b=3, c=4), Counter(a=1, b=5, c=4)),
        (Counter(a=1), Counter(a=-3), Counter(a=-2)),
    ],
)
def test_adding_strategies_combine_collections(strategy, old, new, expected):
    result = merge({"outer": {"k": deepcopy(old)}}, {"outer": {"k": new}}, strategy=strategy)

    assert result == {"outer": {"k": expected}}
    assert type(result["outer"]["k"]) is type(expected)


@pytest.mark.parametrize("strategy", ADDING)
@pytest.mark.parametrize("value", [[1], {1}, Counter(a=1)])
def test_adding_mutable_collections_updates_destination_in_place(strategy, value):
    original = deepcopy(value)

    result = merge({"k": original}, {"k": value}, strategy=strategy)

    assert result["k"] is original


def test_additive_accumulates_across_sources():
    result = merge({"k": [1]}, {"k": [2]}, {"k": [3]}, strategy=Strategy.ADDITIVE)

    assert result == {"k": [1, 2, 3]}


@pytest.mark.parametrize(
    "old, new",
    [
        ([1], (2,)),
        ((1,), [2]),
        ({1}, [2]),
        ([1], None),
        (1, 2),
        ("a", "b"),
        (frozenset({1}), frozenset({2})),
        (Counter(a=1), {1}),
        ({1}, Counter(a=1)),
    ],
)
def test_additive_replaces_values_it_cannot_combine(old, new):
    result = merge({"k": deepcopy(old)}, {"k": new}, strategy=Strategy.ADDITIVE)

    assert result == {"k": new}
    assert type(result["k"]) is type(new)


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_identical_object_is_left_alone(strategy):
    shared = [1, 2]

    result = merge({"k": shared}, {"k": shared}, strategy=strategy)

    assert result["k"] is shared
    assert shared == [1, 2]


@pytest.mark.parametrize("strategy", REPLACING)
def test_counters_are_merged_by_key_when_replacing(strategy):
    counter = Counter(a=1, b=2)

    result = merge({"k": counter}, {"k": Counter(b=5, c=3)}, strategy=strategy)

    assert result["k"] is counter
    assert counter == Counter(a=1, b=5, c=3)


@pytest.mark.parametrize("strategy", [Strategy.REPLACE, Strategy.ADDITIVE])
def test_counter_replaced_by_non_mapping(strategy):
    result = merge({"k": Counter(a=1)}, {"k": 5}, strategy=strategy)

    assert result == {"k": 5}


@pytest.mark.parametrize("strategy", [Strategy.REPLACE, Strategy.ADDITIVE])
def test_non_mapping_replaced_by_counter(strategy):
    source = {"k": Counter(a=1)}

    result = merge({"k": 1}, source, strategy=strategy)

    assert result == {"k": Counter(a=1)}
    assert type(result["k"]) is Counter
    assert result["k"] is not source["k"]


@pytest.mark.parametrize("strategy", TYPESAFE)
@pytest.mark.parametrize(
    "old, new",
    [
        (1, "1"),
        (1, 1.0),
        (1, True),
        (None, 0),
        ([1], (1,)),
        ({1}, frozenset({1})),
        ({"a": 1}, [1]),
        (Counter(a=1), 1),
    ],
)
def test_typesafe_strategies_reject_type_changes(strategy, old, new):
    with pytest.raises(TypeError, match='for key: "k"'):
        merge({"outer": {"k": deepcopy(old)}}, {"outer": {"k": new}}, strategy=strategy)


def test_typesafe_error_names_both_types():
    with pytest.raises(TypeError) as error:
        merge({"k": 1}, {"k": "x"}, strategy=Strategy.TYPESAFE)

    assert str(error.value) == (
        "destination type: <class 'int'> differs from source type: <class 'str'> for key: \"k\""
    )


@pytest.mark.parametrize("strategy", TYPESAFE)
def test_typesafe_allows_new_keys_of_any_type(strategy):
    result = merge({"a": 1}, {"b": "two"}, strategy=strategy)

    assert result == {"a": 1, "b": "two"}


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
@pytest.mark.parametrize("mapping_type", [OrderedDict, MappingProxyType])
def test_different_mapping_types_are_merged_recursively(strategy, mapping_type):
    source = {"k": mapping_type({"b": 2})}

    result = merge({"k": {"a": 1}}, source, strategy=strategy)

    assert result == {"k": {"a": 1, "b": 2}}
    assert type(result["k"]) is dict


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_counter_and_dict_are_merged_as_mappings(strategy):
    result = merge({"k": Counter(a=1)}, {"k": {"a": 4, "b": 2}}, strategy=strategy)

    assert result == {"k": Counter(a=4, b=2)}
    assert type(result["k"]) is Counter


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_dict_and_counter_are_merged_as_mappings(strategy):
    destination = {"k": {"b": 1}}
    inner = destination["k"]

    result = merge(destination, {"k": Counter(a=1)}, strategy=strategy)

    assert result == {"k": {"a": 1, "b": 1}}
    assert result["k"] is inner
    assert type(result["k"]) is dict


def test_defaultdict_destination_keeps_its_type_and_factory():
    destination = defaultdict(list, {"a": [1]})

    result = merge(destination, {"b": [2]})

    assert result is destination
    assert result.default_factory is list
    assert result == {"a": [1], "b": [2]}
