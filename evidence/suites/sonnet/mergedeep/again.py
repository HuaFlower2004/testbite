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
    """Hashable by value, but every copy is a distinct object."""

    def __init__(self, name):
        self.name = name

    def __eq__(self, other):
        return isinstance(other, Item) and self.name == other.name

    def __hash__(self):
        return hash(self.name)


def test_strategy_members_and_values():
    assert {name: member.value for name, member in Strategy.__members__.items()} == {
        "REPLACE": 0,
        "ADDITIVE": 1,
        "TYPESAFE": 2,
        "TYPESAFE_REPLACE": 3,
        "TYPESAFE_ADDITIVE": 4,
    }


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


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_conflicting_tuple_contents_are_not_shared_with_source(strategy):
    source = {"a": ([2],)}

    result = merge({"a": ([1],)}, source, strategy=strategy)
    result["a"][-1].append(99)

    assert source == {"a": ([2],)}


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_conflicting_set_elements_are_copied(strategy):
    item = Item("new")

    result = merge({"a": {Item("old")}}, {"a": {item}}, strategy=strategy)

    assert item in result["a"]
    assert all(element is not item for element in result["a"])


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_new_counter_keys(strategy):
    item = Item("new")

    result = merge({"a": Counter()}, {"a": Counter({item: 1})}, strategy=strategy)

    assert result["a"][item] == 1
    key = next(iter(result["a"]))
    # Replacing strategies merge Counters key by key, copying values but not keys.
    # Adding strategies deep copy the whole source Counter.
    assert (key is item) is (strategy in REPLACING)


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
        ([1], [1], [1, 1]),
        # Built at runtime so that the two equal tuples are distinct objects.
        (tuple([1]), tuple([1]), (1, 1)),
        (Counter(a=1), Counter(a=1), Counter(a=2)),
    ],
)
def test_adding_strategies_combine_collections(strategy, old, new, expected):
    result = merge({"outer": {"k": deepcopy(old)}}, {"outer": {"k": deepcopy(new)}}, strategy=strategy)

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
        ([1], {2}),
        ((1,), {2}),
        (1, [2]),
        (1, {2}),
        (1, (2,)),
        (1, Counter(a=1)),
        ([1], Counter(a=1)),
        ({1}, Counter(a=1)),
        (Counter(a=1), [2]),
        ([1], None),
        (1, 2),
        ("a", "b"),
        (frozenset({1}), frozenset({2})),
    ],
)
def test_additive_replaces_values_it_cannot_combine(old, new):
    result = merge({"k": deepcopy(old)}, {"k": new}, strategy=Strategy.ADDITIVE)

    assert result == {"k": new}
    assert type(result["k"]) is type(new)


@pytest.mark.parametrize("strategy", [Strategy.REPLACE, Strategy.ADDITIVE])
@pytest.mark.parametrize("old, new", [(1, True), (1, 1.0), ({1}, frozenset({1}))])
def test_equal_but_distinct_values_are_replaced(strategy, old, new):
    result = merge({"k": old}, {"k": new}, strategy=strategy)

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


@pytest.mark.parametrize("strategy", REPLACING)
@pytest.mark.parametrize("old, new", [([1], [2]), (1, 2.5)])
def test_values_inside_counters_are_plainly_replaced(strategy, old, new):
    result = merge({"k": Counter({"a": old})}, {"k": Counter({"a": new})}, strategy=strategy)

    assert result["k"]["a"] == new


@pytest.mark.parametrize("strategy", [Strategy.REPLACE, Strategy.ADDITIVE])
@pytest.mark.parametrize(
    "old, new",
    [
        (Counter(a=1), 5),
        (5, Counter(a=1)),
    ],
)
def test_counter_and_non_mapping_replace_each_other(strategy, old, new):
    result = merge({"k": old}, {"k": new}, strategy=strategy)

    assert result == {"k": new}
    assert type(result["k"]) is type(new)


@pytest.mark.parametrize("strategy", TYPESAFE)
@pytest.mark.parametrize(
    "old, new",
    [
        (1, "1"),
        (1, 1.0),
        (1, True),
        (True, 1),
        (None, 0),
        ([1], (1,)),
        ({1}, frozenset({1})),
        ({"a": 1}, [1]),
        (Counter(a=1), 1),
        (1, Counter(a=1)),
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
    result = merge({"k": {"a": 1, "b": 2}}, {"k": Counter(a=4)}, strategy=strategy)

    assert result == {"k": {"a": 4, "b": 2}}
    assert type(result["k"]) is dict


def test_defaultdict_destination_keeps_its_type_and_factory():
    destination = defaultdict(list, {"a": [1]})

    result = merge(destination, {"b": [2]})

    assert result is destination
    assert result.default_factory is list
    assert result == {"a": [1], "b": [2]}
