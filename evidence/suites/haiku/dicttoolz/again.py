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

OrderedDict = collections.OrderedDict

EXPECTED_PUBLIC_API = {
    "merge", "merge_with", "valmap", "keymap", "itemmap",
    "valfilter", "keyfilter", "itemfilter",
    "assoc", "dissoc", "assoc_in", "update_in", "get_in",
}


# ---------------------------------------------------------------------------
# Module-level sanity
# ---------------------------------------------------------------------------

def test_module_doctests_pass():
    results = doctest.testmod(dicttoolz, verbose=False)
    assert results.attempted > 0
    assert results.failed == 0


def test_all_exports_are_defined():
    for name in dicttoolz.__all__:
        assert hasattr(dicttoolz, name), name


def test_all_matches_expected_public_api_exactly():
    assert len(dicttoolz.__all__) == len(set(dicttoolz.__all__))
    assert set(dicttoolz.__all__) == EXPECTED_PUBLIC_API


# ---------------------------------------------------------------------------
# merge
# ---------------------------------------------------------------------------

def test_merge_two_dicts():
    assert merge({1: "one"}, {2: "two"}) == {1: "one", 2: "two"}


def test_merge_later_dicts_take_precedence():
    assert merge({1: 2, 3: 4}, {3: 3, 4: 4}) == {1: 2, 3: 3, 4: 4}


def test_merge_three_dicts_last_wins():
    assert merge({"a": 1}, {"a": 2}, {"a": 3}) == {"a": 3}


def test_merge_single_mapping_returns_copy():
    d = {"a": 1}
    result = merge(d)
    assert result == d
    assert result is not d


def test_merge_single_mapping_is_not_unpacked_into_keys():
    d = {"a": 1, "b": 2}
    assert merge(d) == d


def test_merge_single_list_of_dicts():
    assert merge([{"a": 1}, {"b": 2}, {"a": 3}]) == {"a": 3, "b": 2}


def test_merge_single_empty_list_returns_empty_dict():
    assert merge([]) == {}


def test_merge_single_list_with_factory():
    result = merge([{"a": 1}, {"b": 2}], factory=OrderedDict)
    assert isinstance(result, OrderedDict)
    assert list(result.items()) == [("a", 1), ("b", 2)]


def test_merge_no_arguments_returns_empty_dict():
    assert merge() == {}


def test_merge_does_not_mutate_inputs():
    a = {"x": 1}
    b = {"x": 2, "y": 3}
    merge(a, b)
    assert a == {"x": 1}
    assert b == {"x": 2, "y": 3}


def test_merge_with_factory():
    result = merge({"a": 1}, {"b": 2}, factory=OrderedDict)
    assert isinstance(result, OrderedDict)
    assert list(result.items()) == [("a", 1), ("b", 2)]


def test_merge_rejects_unknown_kwarg():
    with pytest.raises(TypeError, match=r"merge\(\) got an unexpected keyword argument 'bogus'"):
        merge({}, bogus=1)


# ---------------------------------------------------------------------------
# merge_with
# ---------------------------------------------------------------------------

def test_merge_with_sum():
    assert merge_with(sum, {1: 1, 2: 2}, {1: 10, 2: 20}) == {1: 11, 2: 22}


def test_merge_with_passes_values_in_argument_order():
    assert merge_with(list, {"k": 1}, {"k": 2}, {"k": 3}) == {"k": [1, 2, 3]}


def test_merge_with_applies_func_once_per_key_with_all_values():
    calls = []

    def record_max(values):
        calls.append(list(values))
        return max(values)

    result = merge_with(record_max, {"a": 1, "b": 5}, {"a": 4})
    assert result == {"a": 4, "b": 5}
    assert len(calls) == 2
    assert sorted(calls) == [[1, 4], [5]]


def test_merge_with_keys_unique_to_one_dict_get_singleton_lists():
    received = []

    def capture(values):
        received.append(list(values))
        return values[0]

    result = merge_with(capture, {1: "a"}, {2: "b"})
    assert result == {1: "a", 2: "b"}
    assert sorted(received) == [["a"], ["b"]]


def test_merge_with_key_spread_across_three_dicts():
    result = merge_with(sum, {"a": 1}, {"b": 2}, {"a": 10, "c": 3})
    assert result == {"a": 11, "b": 2, "c": 3}


def test_merge_with_single_mapping_wraps_values_in_lists():
    assert merge_with(lambda vs: vs[0] * 10, {"a": 2}) == {"a": 20}


def test_merge_with_no_dicts_returns_empty_dict():
    assert merge_with(sum) == {}


def test_merge_with_single_list_of_dicts():
    assert merge_with(sum, [{"a": 1}, {"a": 2}]) == {"a": 3}


def test_merge_with_factory():
    result = merge_with(sum, {"a": 1}, {"a": 2}, factory=OrderedDict)
    assert isinstance(result, OrderedDict)
    assert result == OrderedDict([("a", 3)])


def test_merge_with_factory_preserves_first_appearance_order():
    result = merge_with(sum, {"b": 1}, {"a": 2}, {"b": 3}, factory=OrderedDict)
    assert list(result.keys()) == ["b", "a"]
    assert result == {"b": 4, "a": 2}


def test_merge_with_does_not_mutate_inputs():
    a = {"k": [1]}
    b = {"k": [2]}
    merge_with(lambda vs: sum(vs, []), a, b)
    assert a == {"k": [1]}
    assert b == {"k": [2]}


def test_merge_with_rejects_unknown_kwarg():
    with pytest.raises(TypeError, match=r"merge_with\(\) got an unexpected keyword argument 'nope'"):
        merge_with(sum, {}, nope=True)


# ---------------------------------------------------------------------------
# valmap
# ---------------------------------------------------------------------------

def test_valmap_applies_function_to_values():
    assert valmap(lambda v: v * 2, {"a": 1, "b": 2}) == {"a": 2, "b": 4}


def test_valmap_applies_function_once_per_value():
    seen = []
    valmap(lambda v: seen.append(v), {"a": 1, "b": 2})
    assert sorted(seen) == [1, 2]


def test_valmap_keeps_keys_unchanged():
    d = {1: "x", (2, 3): "y"}
    assert valmap(str.upper, d) == {1: "X", (2, 3): "Y"}


def test_valmap_on_empty_dict():
    assert valmap(lambda v: v, {}) == {}


def test_valmap_does_not_mutate_input():
    d = {"a": 1}
    valmap(lambda v: v + 1, d)
    assert d == {"a": 1}


def test_valmap_with_factory():
    result = valmap(str, {"b": 1, "a": 2}, factory=OrderedDict)
    assert isinstance(result, OrderedDict)
    assert list(result.items()) == [("b", "1"), ("a", "2")]


def test_valmap_factory_positional():
    result = valmap(str, {"a": 1}, OrderedDict)
    assert isinstance(result, OrderedDict)
    assert result == {"a": "1"}


# ---------------------------------------------------------------------------
# keymap
# ---------------------------------------------------------------------------

def test_keymap_applies_function_to_keys():
    assert keymap(str.upper, {"a": 1, "b": 2}) == {"A": 1, "B": 2}


def test_keymap_leaves_values_unchanged():
    assert keymap(str.upper, {"a": [1]}) == {"A": [1]}


def test_keymap_on_empty_dict():
    assert keymap(str.upper, {}) == {}


def test_keymap_collision_last_key_wins():
    assert keymap(lambda k: "same", {"a": 1, "b": 2}) == {"same": 2}


def test_keymap_does_not_mutate_input():
    d = {"a": 1}
    keymap(str.upper, d)
    assert d == {"a": 1}


def test_keymap_with_factory_preserves_order():
    result = keymap(str.upper, {"b": 1, "a": 2}, factory=OrderedDict)
    assert isinstance(result, OrderedDict)
    assert list(result.items()) == [("B", 1), ("A", 2)]


# ---------------------------------------------------------------------------
# itemmap
# ---------------------------------------------------------------------------

def test_itemmap_swaps_keys_and_values():
    d = {"Alice": 10, "Bob": 20}
    assert itemmap(lambda kv: (kv[1], kv[0]), d) == {10: "Alice", 20: "Bob"}


def test_itemmap_transforms_both_keys_and_values():
    assert itemmap(lambda kv: (kv[0] * 2, kv[1] + 1), {1: 1, 2: 2}) == {2: 2, 4: 3}


def test_itemmap_func_receives_key_value_tuples():
    seen = []

    def record(item):
        seen.append(item)
        return item

    itemmap(record, {"a": 1, "b": 2})
    assert sorted(seen) == [("a", 1), ("b", 2)]


def test_itemmap_on_empty_dict():
    assert itemmap(lambda kv: kv, {}) == {}


def test_itemmap_does_not_mutate_input():
    d = {"a": 1}
    itemmap(lambda kv: (kv[1], kv[0]), d)
    assert d == {"a": 1}


def test_itemmap_with_factory_preserves_order():
    result = itemmap(lambda kv: (kv[1], kv[0]), {"a": 1, "b": 2}, factory=OrderedDict)
    assert isinstance(result, OrderedDict)
    assert list(result.items()) == [(1, "a"), (2, "b")]


# ---------------------------------------------------------------------------
# valfilter
# ---------------------------------------------------------------------------

def test_valfilter_keeps_matching_values():
    iseven = lambda x: x % 2 == 0
    assert valfilter(iseven, {1: 2, 2: 3, 3: 4, 4: 5}) == {1: 2, 3: 4}


def test_valfilter_keeps_falsy_values_when_predicate_accepts_them():
    assert valfilter(lambda v: v == 0 or v == "", {"a": 0, "b": 1, "c": ""}) == {"a": 0, "c": ""}


def test_valfilter_none_match():
    assert valfilter(lambda v: v > 100, {"a": 1}) == {}


def test_valfilter_all_match():
    d = {"a": 1, "b": 2}
    assert valfilter(lambda v: True, d) == d


def test_valfilter_does_not_mutate_input():
    d = {"a": 1, "b": 2}
    valfilter(lambda v: v > 1, d)
    assert d == {"a": 1, "b": 2}


def test_valfilter_with_factory_contents():
    result = valfilter(lambda v: v > 1, {"a": 1, "b": 2}, factory=OrderedDict)
    assert isinstance(result, OrderedDict)
    assert result == OrderedDict([("b", 2)])


# ---------------------------------------------------------------------------
# keyfilter
# ---------------------------------------------------------------------------

def test_keyfilter_keeps_matching_keys():
    iseven = lambda x: x % 2 == 0
    assert keyfilter(iseven, {1: 2, 2: 3, 3: 4, 4: 5}) == {2: 3, 4: 5}


def test_keyfilter_keeps_values_unchanged():
    assert keyfilter(lambda k: True, {"a": None, "b": 0}) == {"a": None, "b": 0}


def test_keyfilter_none_match():
    assert keyfilter(lambda k: False, {"a": 1}) == {}


def test_keyfilter_does_not_mutate_input():
    d = {"a": 1, "b": 2}
    keyfilter(lambda k: k == "a", d)
    assert d == {"a": 1, "b": 2}


def test_keyfilter_with_factory_contents():
    result = keyfilter(lambda k: k == "b", {"a": 1, "b": 2}, factory=OrderedDict)
    assert isinstance(result, OrderedDict)
    assert result == OrderedDict([("b", 2)])


# ---------------------------------------------------------------------------
# itemfilter
# ---------------------------------------------------------------------------

def test_itemfilter_receives_key_value_tuple():
    def isvalid(item):
        k, v = item
        return k % 2 == 0 and v < 4

    d = {1: 2, 2: 3, 3: 4, 4: 5}
    assert itemfilter(isvalid, d) == {2: 3}


def test_itemfilter_none_match():
    assert itemfilter(lambda item: False, {"a": 1}) == {}


def test_itemfilter_does_not_mutate_input():
    d = {"a": 1, "b": 2}
    itemfilter(lambda item: item[1] > 1, d)
    assert d == {"a": 1, "b": 2}


def test_itemfilter_with_factory_contents():
    result = itemfilter(lambda item: item[1] > 1, {"a": 1, "b": 2}, factory=OrderedDict)
    assert isinstance(result, OrderedDict)
    assert result == OrderedDict([("b", 2)])


# ---------------------------------------------------------------------------
# assoc
# ---------------------------------------------------------------------------

def test_assoc_replaces_existing_key():
    assert assoc({"x": 1}, "x", 2) == {"x": 2}


def test_assoc_adds_new_key():
    assert assoc({"x": 1}, "y", 3) == {"x": 1, "y": 3}


def test_assoc_does_not_mutate_original():
    d = {"x": 1}
    result = assoc(d, "x", 2)
    assert d == {"x": 1}
    assert result is not d


def test_assoc_on_empty_dict():
    assert assoc({}, "a", 1) == {"a": 1}


def test_assoc_keeps_other_keys_and_order():
    result = assoc({"a": 1, "b": 2}, "c", 3, factory=OrderedDict)
    assert list(result.items()) == [("a", 1), ("b", 2), ("c", 3)]


def test_assoc_with_factory():
    result = assoc({"x": 1}, "y", 2, factory=OrderedDict)
    assert isinstance(result, OrderedDict)
    assert result == {"x": 1, "y": 2}


# ---------------------------------------------------------------------------
# dissoc
# ---------------------------------------------------------------------------

def test_dissoc_single_key():
    assert dissoc({"x": 1, "y": 2}, "y") == {"x": 1}


def test_dissoc_multiple_keys():
    assert dissoc({"x": 1, "y": 2}, "y", "x") == {}


def test_dissoc_ignores_missing_keys():
    assert dissoc({"x": 1}, "y") == {"x": 1}


def test_dissoc_copy_branch_ignores_missing_keys():
    d = {i: i for i in range(10)}
    assert dissoc(d, 3, 99) == {i: i for i in range(10) if i != 3}


def test_dissoc_copy_branch_removes_value_none():
    assert dissoc({"a": None, "b": 1}, "a") == {"b": 1}


def test_dissoc_no_keys_returns_copy():
    d = {"x": 1, "y": 2}
    result = dissoc(d)
    assert result == d
    assert result is not d


def test_dissoc_does_not_mutate_original_copy_branch():
    d = {"x": 1, "y": 2, "z": 3}
    dissoc(d, "x")
    assert d == {"x": 1, "y": 2, "z": 3}


def test_dissoc_does_not_mutate_original_set_branch():
    d = {"x": 1, "y": 2}
    dissoc(d, "x", "y")
    assert d == {"x": 1, "y": 2}


def test_dissoc_small_key_count_branch():
    d = {i: i for i in range(10)}
    result = dissoc(d, 3)
    assert result == {i: i for i in range(10) if i != 3}


def test_dissoc_large_key_count_branch():
    d = {"a": 1, "b": 2}
    assert dissoc(d, "a", "b") == {}


def test_dissoc_large_key_count_branch_keeps_remaining_values():
    d = {"a": 1, "b": 2, "c": 3}
    assert dissoc(d, "a", "b", "missing") == {"c": 3}


def test_dissoc_large_key_count_branch_removes_many_keys():
    d = {i: str(i) for i in range(10)}
    assert dissoc(d, *range(7)) == {7: "7", 8: "8", 9: "9"}


@pytest.mark.parametrize("n_removed", range(0, 11))
def test_dissoc_correct_for_every_branch_size(n_removed):
    d = {i: i * i for i in range(10)}
    keys = list(range(n_removed))
    expected = {k: v for k, v in d.items() if k not in keys}
    assert dissoc(d, *keys) == expected


@pytest.mark.parametrize("keys", [(0,), (0, 1, 2, 3, 4, 5, 6)])
def test_dissoc_factory_in_both_branches(keys):
    d = {i: i for i in range(10)}
    result = dissoc(d, *keys, factory=OrderedDict)
    assert isinstance(result, OrderedDict)
    assert result == {k: v for k, v in d.items() if k not in keys}


def test_dissoc_empty_dict_with_keys():
    assert dissoc({}, "a") == {}


def test_dissoc_with_factory():
    result = dissoc({"x": 1, "y": 2}, "x", factory=OrderedDict)
    assert isinstance(result, OrderedDict)
    assert result == {"y": 2}


def test_dissoc_rejects_unknown_kwarg():
    with pytest.raises(TypeError, match=r"dissoc\(\) got an unexpected keyword argument 'bad'"):
        dissoc({}, "a", bad=1)


# ---------------------------------------------------------------------------
# assoc_in
# ---------------------------------------------------------------------------

def test_assoc_in_top_level_key():
    assert assoc_in({"a": 1}, ["a"], 2) == {"a": 2}


def test_assoc_in_nested_existing_key():
    d = {"order": {"costs": [0.5, 1.25], "items": ["Apple"]}}
    result = assoc_in(d, ["order", "costs"], [0.25, 1.0])
    assert result == {"order": {"costs": [0.25, 1.0], "items": ["Apple"]}}


def test_assoc_in_creates_missing_path():
    assert assoc_in({}, ["a", "b", "c"], 1) == {"a": {"b": {"c": 1}}}


def test_assoc_in_does_not_mutate_original():
    d = {"a": {"b": 1}}
    result = assoc_in(d, ["a", "b"], 2)
    assert d == {"a": {"b": 1}}
    assert result == {"a": {"b": 2}}


def test_assoc_in_does_not_mutate_deep_original():
    d = {"a": {"b": {"c": 1}}}
    result = assoc_in(d, ["a", "b", "c"], 2)
    assert d == {"a": {"b": {"c": 1}}}
    assert result == {"a": {"b": {"c": 2}}}


def test_assoc_in_value_none():
    assert assoc_in({}, ["a"], None) == {"a": None}


def test_assoc_in_stores_value_object_itself():
    marker = object()
    assert assoc_in({}, ["a", "b"], marker)["a"]["b"] is marker


def test_assoc_in_preserves_sibling_keys():
    d = {"a": {"b": 1, "c": 2}, "z": 9}
    assert assoc_in(d, ["a", "b"], 5) == {"a": {"b": 5, "c": 2}, "z": 9}


def test_assoc_in_preserves_deep_siblings():
    d = {"a": {"b": {"c": 1, "x": 9}}}
    assert assoc_in(d, ["a", "b", "c"], 2) == {"a": {"b": {"c": 2, "x": 9}}}


def test_assoc_in_with_factory_applies_to_all_levels():
    result = assoc_in({"a": {"b": 1}}, ["a", "c"], 2, factory=OrderedDict)
    assert isinstance(result, OrderedDict)
    assert isinstance(result["a"], OrderedDict)
    assert result == {"a": {"b": 1, "c": 2}}


def test_assoc_in_missing_path_with_factory_applies_to_new_levels():
    result = assoc_in({}, ["a", "b"], 1, factory=OrderedDict)
    assert isinstance(result, OrderedDict)
    assert isinstance(result["a"], OrderedDict)
    assert result == {"a": {"b": 1}}


# ---------------------------------------------------------------------------
# update_in
# ---------------------------------------------------------------------------

def test_update_in_top_level():
    assert update_in({"a": 0}, ["a"], lambda x: x + 1) == {"a": 1}


def test_update_in_nested():
    d = {"a": {"b": 1}}
    assert update_in(d, ["a", "b"], lambda x: x + 1) == {"a": {"b": 2}}


def test_update_in_accepts_tuple_keys():
    assert update_in({"a": {"b": 1}}, ("a", "b"), lambda x: x + 1) == {"a": {"b": 2}}


def test_update_in_func_receives_existing_nested_value():
    seen = []

    def record(x):
        seen.append(x)
        return x

    update_in({"a": {"b": 5}}, ["a", "b"], record, default=99)
    assert seen == [5]


def test_update_in_does_not_mutate_original_nested():
    d = {"a": {"b": 1}}
    update_in(d, ["a", "b"], lambda x: x + 1)
    assert d == {"a": {"b": 1}}


def test_update_in_does_not_mutate_deep_original():
    d = {"a": {"b": {"c": 1}}}
    update_in(d, ["a", "b", "c"], lambda x: x + 1)
    assert d == {"a": {"b": {"c": 1}}}


def test_update_in_missing_top_level_uses_default():
    assert update_in({}, ["a"], lambda x: x * 2, 5) == {"a": 10}


def test_update_in_missing_key_without_default_passes_none_to_func():
    assert update_in({}, ["a"], lambda x: x is None) == {"a": True}


def test_update_in_creates_nested_with_default():
    assert update_in({}, [1, 2, 3], str, default="bar") == {1: {2: {3: "bar"}}}


def test_update_in_missing_final_key_under_existing_parent():
    assert update_in({"a": {}}, ["a", "b"], lambda x: x + 1, 0) == {"a": {"b": 1}}


def test_update_in_missing_intermediate_keeps_existing_siblings():
    result = update_in({"a": {"x": 1}}, ["a", "b", "c"], lambda x: x, "D")
    assert result == {"a": {"x": 1, "b": {"c": "D"}}}


def test_update_in_preserves_existing_keys_when_creating_path():
    assert update_in({1: "foo"}, [2, 3, 4], lambda x: x + 1, 0) == {
        1: "foo",
        2: {3: {4: 1}},
    }


def test_update_in_func_not_called_on_default_when_key_exists():
    calls = []

    def f(x):
        calls.append(x)
        return x

    update_in({"a": 10}, ["a"], f, default=99)
    assert calls == [10]


def test_update_in_with_factory_applies_to_all_levels():
    result = update_in({"a": {"b": 1}}, ["a", "b"], lambda x: x, factory=OrderedDict)
    assert isinstance(result, OrderedDict)
    assert isinstance(result["a"], OrderedDict)
    assert result == {"a": {"b": 1}}


# ---------------------------------------------------------------------------
# get_in
# ---------------------------------------------------------------------------

@pytest.fixture
def transaction():
    return {
        "name": "Alice",
        "purchase": {
            "items": ["Apple", "Orange"],
            "costs": [0.50, 1.25],
        },
        "credit card": "5555-1234-1234-1234",
    }


def test_get_in_nested_dict_and_list(transaction):
    assert get_in(["purchase", "items", 0], transaction) == "Apple"


def test_get_in_top_level_key(transaction):
    assert get_in(["name"], transaction) == "Alice"


def test_get_in_existing_key_ignores_default(transaction):
    assert get_in(["name"], transaction, "x") == "Alice"


def test_get_in_missing_key_returns_none_by_default(transaction):
    assert get_in(["purchase", "total"], transaction) is None


def test_get_in_missing_key_returns_custom_default(transaction):
    assert get_in(["purchase", "total"], transaction, 0) == 0


def test_get_in_bad_list_index_type_returns_default(transaction):
    assert get_in(["purchase", "items", "apple"], transaction) is None


def test_get_in_out_of_range_index_returns_default(transaction):
    assert get_in(["purchase", "items", 10], transaction, "fallback") == "fallback"


def test_get_in_non_subscriptable_intermediate_returns_default():
    assert get_in(["a", "b"], {"a": 1}) is None


def test_get_in_negative_list_index():
    assert get_in([-1], [10, 20]) == 20


def test_get_in_missing_key_no_default_raises_keyerror():
    with pytest.raises(KeyError) as excinfo:
        get_in(["y"], {}, no_default=True)
    assert excinfo.value.args == ("y",)


def test_get_in_missing_intermediate_no_default_reports_first_missing_key():
    with pytest.raises(KeyError) as excinfo:
        get_in(["x", "y"], {}, no_default=True)
    assert excinfo.value.args == ("x",)


def test_get_in_missing_leaf_no_default_reports_leaf_key():
    with pytest.raises(KeyError) as excinfo:
        get_in(["a", "z"], {"a": {}}, no_default=True)
    assert excinfo.value.args == ("z",)


def test_get_in_no_default_ignores_supplied_default():
    with pytest.raises(KeyError):
        get_in(["y"], {}, default="d", no_default=True)


def test_get_in_out_of_range_no_default_raises_indexerror():
    with pytest.raises(IndexError):
        get_in([5], [1, 2], no_default=True)


def test_get_in_bad_index_type_no_default_raises_typeerror():
    with pytest.raises(TypeError):
        get_in(["items", "apple"], {"items": [1]}, no_default=True)


def test_get_in_non_subscriptable_no_default_raises_typeerror():
    with pytest.raises(TypeError):
        get_in(["a", "b"], {"a": 1}, no_default=True)


def test_get_in_empty_keys_returns_collection():
    coll = {"a": 1}
    assert get_in([], coll) is coll


def test_get_in_tuple_keys(transaction):
    assert get_in(("purchase", "costs", 1), transaction) == 1.25


def test_get_in_returns_stored_none_not_default():
    assert get_in(["a"], {"a": None}, default="x") is None


def test_get_in_returns_stored_falsy_values_not_default():
    assert get_in(["a"], {"a": 0}, default="x") == 0
    assert get_in(["a", "b"], {"a": {"b": ""}}, default="x") == ""


def test_get_in_does_not_mutate_collection(transaction):
    before = repr(transaction)
    get_in(["purchase", "items", 0], transaction)
    assert repr(transaction) == before
