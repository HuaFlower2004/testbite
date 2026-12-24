"""Regression tests for the ``dicttoolz`` module."""

import collections
import doctest

import pytest

import dicttoolz
from dicttoolz import (
    assoc,
    assoc_in,
    dissoc,
    get_in,
    itemfilter,
    itemmap,
    keyfilter,
    keymap,
    merge,
    merge_with,
    update_in,
    valfilter,
    valmap,
)


def inc(x):
    return x + 1


# ---------------------------------------------------------------------------
# Module-level contract
# ---------------------------------------------------------------------------

def test_all_exports_are_exactly_the_public_api():
    assert set(dicttoolz.__all__) == {
        "merge", "merge_with", "valmap", "keymap", "itemmap",
        "valfilter", "keyfilter", "itemfilter",
        "assoc", "dissoc", "assoc_in", "update_in", "get_in",
    }


def test_all_exported_names_exist():
    for name in dicttoolz.__all__:
        assert hasattr(dicttoolz, name)


def test_docstring_examples_pass():
    results = doctest.testmod(dicttoolz, verbose=False)
    assert results.attempted > 0
    assert results.failed == 0


# ---------------------------------------------------------------------------
# merge
# ---------------------------------------------------------------------------

def test_merge_combines_disjoint_dicts():
    assert merge({1: "one"}, {2: "two"}) == {1: "one", 2: "two"}


def test_merge_later_dicts_take_precedence():
    assert merge({1: 2, 3: 4}, {3: 3, 4: 4}) == {1: 2, 3: 3, 4: 4}


def test_merge_later_precedence_across_three_dicts():
    assert merge({"k": 1}, {"k": 2}, {"k": 3}) == {"k": 3}


def test_merge_with_no_arguments_returns_empty_dict():
    assert merge() == {}


def test_merge_single_mapping_returns_equal_copy():
    d = {"a": 1}
    result = merge(d)
    assert result == d
    assert result is not d


def test_merge_does_not_mutate_inputs():
    a = {"x": 1}
    b = {"x": 2, "y": 3}
    merge(a, b)
    assert a == {"x": 1}
    assert b == {"x": 2, "y": 3}


def test_merge_accepts_single_iterable_of_dicts():
    assert merge([{"a": 1}, {"b": 2}]) == {"a": 1, "b": 2}


def test_merge_accepts_generator_of_dicts():
    gen = ({"n": i} for i in range(3))
    assert merge(gen) == {"n": 2}


def test_merge_factory_controls_result_type():
    result = merge({"a": 1}, {"b": 2}, factory=collections.OrderedDict)
    assert type(result) is collections.OrderedDict
    assert result == {"a": 1, "b": 2}


def test_merge_rejects_unknown_keyword():
    with pytest.raises(TypeError, match="unexpected keyword argument 'bogus'"):
        merge({"a": 1}, bogus=True)


# ---------------------------------------------------------------------------
# merge_with
# ---------------------------------------------------------------------------

def test_merge_with_applies_func_to_collected_values():
    assert merge_with(sum, {1: 1, 2: 2}, {1: 10, 2: 20}) == {1: 11, 2: 22}


def test_merge_with_passes_values_as_list_in_argument_order():
    result = merge_with(lambda vs: vs, {"a": 1}, {"a": 2}, {"a": 3})
    assert result == {"a": [1, 2, 3]}
    assert isinstance(result["a"], list)


def test_merge_with_key_in_one_dict_gets_single_element_list():
    result = merge_with(lambda vs: vs, {"a": 1}, {"b": 2})
    assert result == {"a": [1], "b": [2]}


def test_merge_with_no_dicts_returns_empty_dict():
    assert merge_with(sum) == {}
    assert merge_with(sum, {}, {}) == {}


def test_merge_with_accepts_single_iterable_of_dicts():
    assert merge_with(sum, [{"a": 1}, {"a": 2}]) == {"a": 3}


def test_merge_with_does_not_mutate_inputs():
    a = {"k": 1}
    b = {"k": 2}
    merge_with(sum, a, b)
    assert a == {"k": 1}
    assert b == {"k": 2}


def test_merge_with_factory_controls_result_type():
    result = merge_with(sum, {"a": 1}, {"a": 2}, factory=collections.OrderedDict)
    assert type(result) is collections.OrderedDict
    assert result == {"a": 3}


def test_merge_with_rejects_unknown_keyword():
    with pytest.raises(TypeError, match="unexpected keyword argument 'nope'"):
        merge_with(sum, {"a": 1}, nope=1)


# ---------------------------------------------------------------------------
# valmap / keymap / itemmap
# ---------------------------------------------------------------------------

def test_valmap_applies_func_to_each_value():
    assert valmap(inc, {"a": 1, "b": 2}) == {"a": 2, "b": 3}


def test_valmap_preserves_keys():
    assert set(valmap(str, {"x": 1, "y": 2})) == {"x", "y"}


def test_valmap_calls_func_exactly_once_per_value():
    calls = []

    def record(v):
        calls.append(v)
        return v

    valmap(record, {"a": 1, "b": 2, "c": 3})
    assert sorted(calls) == [1, 2, 3]


def test_valmap_does_not_mutate_input():
    d = {"a": 1}
    valmap(inc, d)
    assert d == {"a": 1}


def test_valmap_empty_dict():
    assert valmap(inc, {}) == {}


def test_valmap_factory_controls_result_type():
    result = valmap(inc, {"a": 1}, collections.OrderedDict)
    assert type(result) is collections.OrderedDict
    assert result == {"a": 2}


def test_keymap_applies_func_to_keys_and_keeps_values():
    assert keymap(str.upper, {"a": 1, "b": 2}) == {"A": 1, "B": 2}


def test_keymap_key_collision_keeps_last_value():
    assert keymap(lambda k: "same", {"a": 1, "b": 2}) == {"same": 2}


def test_keymap_does_not_mutate_input():
    d = {"a": 1}
    keymap(str.upper, d)
    assert d == {"a": 1}


def test_keymap_factory_controls_result_type():
    result = keymap(str.upper, {"a": 1}, collections.OrderedDict)
    assert type(result) is collections.OrderedDict


def test_itemmap_passes_key_value_pairs_to_func():
    seen = []

    def record(item):
        seen.append(item)
        return item

    itemmap(record, {"a": 1})
    assert seen == [("a", 1)]


def test_itemmap_can_swap_keys_and_values():
    assert itemmap(lambda kv: (kv[1], kv[0]), {"Alice": 10, "Bob": 20}) == {
        10: "Alice",
        20: "Bob",
    }


def test_itemmap_factory_controls_result_type():
    result = itemmap(lambda kv: kv, {"a": 1}, collections.OrderedDict)
    assert type(result) is collections.OrderedDict


# ---------------------------------------------------------------------------
# valfilter / keyfilter / itemfilter
# ---------------------------------------------------------------------------

def test_valfilter_keeps_items_whose_value_matches():
    d = {1: 2, 2: 3, 3: 4, 4: 5}
    assert valfilter(lambda x: x % 2 == 0, d) == {1: 2, 3: 4}


def test_valfilter_predicate_receives_values_not_keys():
    d = {"key": 5}
    assert valfilter(lambda v: v == 5, d) == {"key": 5}
    assert valfilter(lambda v: v == "key", d) == {}


def test_valfilter_does_not_mutate_input():
    d = {1: 2, 2: 3}
    valfilter(lambda x: x > 2, d)
    assert d == {1: 2, 2: 3}


def test_valfilter_factory_controls_result_type():
    result = valfilter(lambda x: True, {1: 1}, collections.OrderedDict)
    assert type(result) is collections.OrderedDict


def test_keyfilter_keeps_items_whose_key_matches():
    d = {1: 2, 2: 3, 3: 4, 4: 5}
    assert keyfilter(lambda k: k % 2 == 0, d) == {2: 3, 4: 5}


def test_keyfilter_predicate_receives_keys_not_values():
    d = {"key": 5}
    assert keyfilter(lambda k: k == "key", d) == {"key": 5}
    assert keyfilter(lambda k: k == 5, d) == {}


def test_keyfilter_factory_controls_result_type():
    result = keyfilter(lambda k: True, {1: 1}, collections.OrderedDict)
    assert type(result) is collections.OrderedDict


def test_itemfilter_predicate_receives_key_value_tuple():
    seen = []

    def record(item):
        seen.append(item)
        return False

    itemfilter(record, {"a": 1, "b": 2})
    assert sorted(seen) == [("a", 1), ("b", 2)]


def test_itemfilter_combines_key_and_value_conditions():
    def is_valid(item):
        k, v = item
        return k % 2 == 0 and v < 4

    d = {1: 2, 2: 3, 3: 4, 4: 5}
    assert itemfilter(is_valid, d) == {2: 3}


def test_itemfilter_factory_controls_result_type():
    result = itemfilter(lambda item: True, {1: 1}, collections.OrderedDict)
    assert type(result) is collections.OrderedDict


def test_filters_return_empty_dict_when_nothing_matches():
    d = {1: 1}
    assert valfilter(lambda x: False, d) == {}
    assert keyfilter(lambda x: False, d) == {}
    assert itemfilter(lambda x: False, d) == {}


# ---------------------------------------------------------------------------
# assoc
# ---------------------------------------------------------------------------

def test_assoc_replaces_existing_key():
    assert assoc({"x": 1}, "x", 2) == {"x": 2}


def test_assoc_adds_new_key():
    assert assoc({"x": 1}, "y", 3) == {"x": 1, "y": 3}


def test_assoc_does_not_mutate_input():
    d = {"x": 1}
    result = assoc(d, "x", 2)
    assert d == {"x": 1}
    assert result is not d


def test_assoc_factory_controls_result_type():
    result = assoc({"x": 1}, "y", 2, collections.OrderedDict)
    assert type(result) is collections.OrderedDict
    assert result == {"x": 1, "y": 2}


# ---------------------------------------------------------------------------
# dissoc
# ---------------------------------------------------------------------------

def test_dissoc_removes_single_key():
    assert dissoc({"x": 1, "y": 2}, "y") == {"x": 1}


def test_dissoc_removes_multiple_keys():
    assert dissoc({"x": 1, "y": 2}, "y", "x") == {}


def test_dissoc_ignores_missing_keys():
    assert dissoc({"x": 1}, "y") == {"x": 1}


def test_dissoc_no_keys_returns_equal_new_dict():
    d = {"x": 1}
    result = dissoc(d)
    assert result == d
    assert result is not d


def test_dissoc_empty_dict():
    assert dissoc({}, "a") == {}


def test_dissoc_duplicate_keys_are_harmless():
    assert dissoc({"a": 1, "b": 2}, "a", "a") == {"b": 2}


def test_dissoc_does_not_mutate_input():
    d = {"x": 1, "y": 2}
    dissoc(d, "x")
    assert d == {"x": 1, "y": 2}


def test_dissoc_factory_controls_result_type():
    result = dissoc({"x": 1, "y": 2}, "x", factory=collections.OrderedDict)
    assert type(result) is collections.OrderedDict
    assert result == {"y": 2}


def test_dissoc_rejects_unknown_keyword():
    with pytest.raises(TypeError, match="unexpected keyword argument 'oops'"):
        dissoc({"x": 1}, "x", oops=True)


@pytest.mark.parametrize("n_remove", [0, 1, 5, 6, 9, 10])
def test_dissoc_both_internal_strategies_agree(n_remove):
    # Crosses the internal threshold (len(keys) < len(d) * 0.6) on a
    # 10-item dict, so both the copy-and-delete and the set-difference
    # code paths are exercised.
    d = {i: str(i) for i in range(10)}
    result = dissoc(d, *range(n_remove))
    assert result == {i: str(i) for i in range(n_remove, 10)}
    assert result is not d
    assert d == {i: str(i) for i in range(10)}


@pytest.mark.parametrize("count", [1, 5, 6, 10])
def test_dissoc_missing_keys_in_both_strategies(count):
    d = {i: i for i in range(10)}
    missing = range(100, 100 + count)
    assert dissoc(d, *missing) == d


# ---------------------------------------------------------------------------
# update_in
# ---------------------------------------------------------------------------

def test_update_in_applies_func_to_existing_value():
    assert update_in({"a": 0}, ["a"], inc) == {"a": 1}


def test_update_in_falsy_existing_value_is_passed_to_func():
    assert update_in({"a": 0}, ["a"], lambda x: x * 10 + 1) == {"a": 1}


def test_update_in_default_ignored_when_key_present():
    assert update_in({"a": 1}, ["a"], inc, default=100) == {"a": 2}


def test_update_in_applies_func_to_default_when_missing():
    assert update_in({}, ["a"], lambda x: x * 2, default=3) == {"a": 6}


def test_update_in_creates_nested_dicts_for_missing_path():
    assert update_in({}, [1, 2, 3], str, default="bar") == {1: {2: {3: "bar"}}}


def test_update_in_creates_only_missing_suffix_of_path():
    assert update_in({1: "foo"}, [2, 3, 4], inc, 0) == {1: "foo", 2: {3: {4: 1}}}


def test_update_in_partial_existing_path_keeps_siblings():
    d = {"a": {"x": 1}}
    result = update_in(d, ["a", "b"], lambda x: x, default=7)
    assert result == {"a": {"x": 1, "b": 7}}


def test_update_in_accepts_tuple_keys():
    assert update_in({"a": {"b": 1}}, ("a", "b"), inc) == {"a": {"b": 2}}


def test_update_in_does_not_mutate_original_at_any_depth():
    original = {"a": {"b": {"c": 1}}}
    result = update_in(original, ["a", "b", "c"], inc)
    assert result == {"a": {"b": {"c": 2}}}
    assert original == {"a": {"b": {"c": 1}}}
    assert result["a"] is not original["a"]
    assert result["a"]["b"] is not original["a"]["b"]


def test_update_in_factory_used_at_every_level():
    d = {"a": {"b": 1}}
    result = update_in(d, ["a", "b"], inc, factory=collections.OrderedDict)
    assert type(result) is collections.OrderedDict
    assert type(result["a"]) is collections.OrderedDict
    assert result == {"a": {"b": 2}}


# ---------------------------------------------------------------------------
# assoc_in
# ---------------------------------------------------------------------------

def test_assoc_in_sets_top_level_key():
    assert assoc_in({"a": 1}, ["a"], 2) == {"a": 2}


def test_assoc_in_replaces_existing_nested_value():
    d = {"order": {"costs": [1, 2], "items": ["x"]}}
    result = assoc_in(d, ["order", "costs"], [9])
    assert result == {"order": {"costs": [9], "items": ["x"]}}


def test_assoc_in_creates_missing_path():
    assert assoc_in({}, ["a", "b"], 1) == {"a": {"b": 1}}


def test_assoc_in_accepts_tuple_keys():
    assert assoc_in({}, ("a", "b"), 1) == {"a": {"b": 1}}


def test_assoc_in_does_not_mutate_original():
    original = {"a": {"b": 1}}
    result = assoc_in(original, ["a", "b"], 2)
    assert result == {"a": {"b": 2}}
    assert original == {"a": {"b": 1}}


def test_assoc_in_factory_controls_result_type():
    result = assoc_in({}, ["a"], 1, collections.OrderedDict)
    assert type(result) is collections.OrderedDict


# ---------------------------------------------------------------------------
# get_in
# ---------------------------------------------------------------------------

@pytest.fixture
def transaction():
    return {
        "name": "Alice",
        "purchase": {"items": ["Apple", "Orange"], "costs": [0.5, 1.25]},
        "credit card": "5555-1234-1234-1234",
    }


def test_get_in_traverses_dicts_and_lists(transaction):
    assert get_in(["purchase", "items", 0], transaction) == "Apple"


def test_get_in_single_key(transaction):
    assert get_in(["name"], transaction) == "Alice"


def test_get_in_accepts_tuple_keys(transaction):
    assert get_in(("purchase", "items", 1), transaction) == "Orange"


def test_get_in_empty_keys_returns_collection(transaction):
    assert get_in([], transaction) is transaction


def test_get_in_missing_key_returns_none_by_default(transaction):
    assert get_in(["purchase", "total"], transaction) is None


def test_get_in_missing_key_returns_custom_default(transaction):
    assert get_in(["purchase", "total"], transaction, 0) == 0


def test_get_in_returns_stored_falsy_values_not_default():
    assert get_in(["a"], {"a": 0}, default=5) == 0
    assert get_in(["a"], {"a": None}, default=5) is None
    assert get_in(["a"], {"a": ""}, default=5) == ""
    assert get_in(["a"], {"a": False}, default=5) is False


def test_get_in_negative_list_index_is_valid():
    assert get_in([-1], [1, 2, 3]) == 3


def test_get_in_index_out_of_range_returns_default():
    assert get_in([10], [1, 2, 3], default="x") == "x"


def test_get_in_string_index_into_list_returns_default():
    assert get_in(["items", "apple"], {"items": ["a"]}, default="d") == "d"


def test_get_in_subscripting_non_container_returns_default():
    assert get_in(["a", "b"], {"a": 5}, default="d") == "d"


@pytest.mark.parametrize(
    "keys, coll, exc",
    [
        (["y"], {}, KeyError),
        ([0], [], IndexError),
        (["a", "b"], {"a": 5}, TypeError),
    ],
)
def test_get_in_no_default_reraises_lookup_errors(keys, coll, exc):
    with pytest.raises(exc):
        get_in(keys, coll, no_default=True)


def test_get_in_no_default_still_returns_found_value():
    assert get_in(["a"], {"a": 1}, no_default=True) == 1


def test_get_in_does_not_mutate_collection(transaction):
    before = {"purchase": {"items": ["Apple", "Orange"], "costs": [0.5, 1.25]},
              "name": "Alice", "credit card": "5555-1234-1234-1234"}
    get_in(["purchase", "items", 0], transaction)
    assert transaction == before
