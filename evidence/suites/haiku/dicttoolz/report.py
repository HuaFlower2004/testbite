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


# ---------------------------------------------------------------------------
# Module-level sanity
# ---------------------------------------------------------------------------

def test_module_doctests_pass():
    results = doctest.testmod(dicttoolz, verbose=False)
    assert results.failed == 0


def test_all_exports_are_defined():
    for name in dicttoolz.__all__:
        assert hasattr(dicttoolz, name), name


# ---------------------------------------------------------------------------
# merge
# ---------------------------------------------------------------------------

def test_merge_two_dicts():
    assert merge({1: "one"}, {2: "two"}) == {1: "one", 2: "two"}


def test_merge_later_dicts_take_precedence():
    assert merge({1: 2, 3: 4}, {3: 3, 4: 4}) == {1: 2, 3: 3, 4: 4}


def test_merge_single_mapping_returns_copy():
    d = {"a": 1}
    result = merge(d)
    assert result == d
    assert result is not d


def test_merge_single_list_of_dicts():
    assert merge([{"a": 1}, {"b": 2}, {"a": 3}]) == {"a": 3, "b": 2}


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


def test_merge_with_receives_list_of_values():
    seen = {}

    def record(values):
        seen["values"] = list(values)
        return len(values)

    result = merge_with(record, {"k": 1}, {"k": 2}, {"k": 3})
    assert result == {"k": 3}
    assert sorted(seen["values"]) == [1, 2, 3]


def test_merge_with_keys_unique_to_one_dict_get_singleton_lists():
    received = []

    def capture(values):
        received.append(list(values))
        return values[0]

    result = merge_with(capture, {1: "a"}, {2: "b"})
    assert result == {1: "a", 2: "b"}
    assert sorted(received) == [["a"], ["b"]]


def test_merge_with_single_list_of_dicts():
    assert merge_with(sum, [{"a": 1}, {"a": 2}]) == {"a": 3}


def test_merge_with_single_mapping_is_treated_as_one_dict():
    # A lone mapping must be iterated as a mapping, not as a sequence of keys.
    assert merge_with(sum, {"a": 1}) == {"a": 1}
    assert merge_with(sum, {"a": 1, "b": 2}) == {"a": 1, "b": 2}


def test_merge_with_no_arguments_returns_empty_dict():
    assert merge_with(sum) == {}


def test_merge_with_factory():
    result = merge_with(sum, {"a": 1}, {"a": 2}, factory=OrderedDict)
    assert isinstance(result, OrderedDict)
    assert result == OrderedDict([("a", 3)])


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


def test_valmap_on_empty_dict():
    assert valmap(lambda v: v, {}) == {}


def test_valmap_does_not_mutate_input():
    d = {"a": 1}
    valmap(lambda v: v + 1, d)
    assert d == {"a": 1}


def test_valmap_with_factory():
    result = valmap(str, {"a": 1}, factory=OrderedDict)
    assert isinstance(result, OrderedDict)
    assert result == {"a": "1"}


# ---------------------------------------------------------------------------
# keymap
# ---------------------------------------------------------------------------

def test_keymap_applies_function_to_keys():
    assert keymap(str.upper, {"a": 1, "b": 2}) == {"A": 1, "B": 2}


def test_keymap_on_empty_dict():
    assert keymap(str.upper, {}) == {}


def test_keymap_collision_last_key_wins():
    assert keymap(lambda k: "same", {"a": 1, "b": 2}) == {"same": 2}


def test_keymap_with_factory():
    result = keymap(str.upper, {"a": 1}, factory=OrderedDict)
    assert isinstance(result, OrderedDict)


# ---------------------------------------------------------------------------
# itemmap
# ---------------------------------------------------------------------------

def test_itemmap_swaps_keys_and_values():
    d = {"Alice": 10, "Bob": 20}
    assert itemmap(lambda kv: (kv[1], kv[0]), d) == {10: "Alice", 20: "Bob"}


def test_itemmap_transforms_both_keys_and_values():
    assert itemmap(lambda kv: (kv[0] * 2, kv[1] + 1), {1: 1, 2: 2}) == {2: 2, 4: 3}


def test_itemmap_on_empty_dict():
    assert itemmap(lambda kv: kv, {}) == {}


def test_itemmap_with_factory():
    result = itemmap(lambda kv: kv, {"a": 1}, factory=OrderedDict)
    assert isinstance(result, OrderedDict)


# ---------------------------------------------------------------------------
# valfilter
# ---------------------------------------------------------------------------

def test_valfilter_keeps_matching_values():
    iseven = lambda x: x % 2 == 0
    assert valfilter(iseven, {1: 2, 2: 3, 3: 4, 4: 5}) == {1: 2, 3: 4}


def test_valfilter_none_match():
    assert valfilter(lambda v: v > 100, {"a": 1}) == {}


def test_valfilter_all_match():
    d = {"a": 1, "b": 2}
    assert valfilter(lambda v: True, d) == d


def test_valfilter_does_not_mutate_input():
    d = {"a": 1, "b": 2}
    valfilter(lambda v: v > 1, d)
    assert d == {"a": 1, "b": 2}


def test_valfilter_with_factory():
    result = valfilter(lambda v: True, {"a": 1}, factory=OrderedDict)
    assert isinstance(result, OrderedDict)


# ---------------------------------------------------------------------------
# keyfilter
# ---------------------------------------------------------------------------

def test_keyfilter_keeps_matching_keys():
    iseven = lambda x: x % 2 == 0
    assert keyfilter(iseven, {1: 2, 2: 3, 3: 4, 4: 5}) == {2: 3, 4: 5}


def test_keyfilter_none_match():
    assert keyfilter(lambda k: False, {"a": 1}) == {}


def test_keyfilter_does_not_mutate_input():
    d = {"a": 1, "b": 2}
    keyfilter(lambda k: k == "a", d)
    assert d == {"a": 1, "b": 2}


def test_keyfilter_with_factory():
    result = keyfilter(lambda k: True, {"a": 1}, factory=OrderedDict)
    assert isinstance(result, OrderedDict)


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


def test_itemfilter_with_factory():
    result = itemfilter(lambda item: True, {"a": 1}, factory=OrderedDict)
    assert isinstance(result, OrderedDict)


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


def test_assoc_with_factory():
    result = assoc({"x": 1}, "y", 2, factory=OrderedDict)
    assert isinstance(result, OrderedDict)
    assert result == {"x": 1, "y": 2}


# ---------------------------------------------------------------------------
# dissoc
#
# dissoc has two strategies, chosen by `len(keys) < len(d) * .6`:
#   copy-then-delete  (keys below 60% of d's size; keeps insertion order)
#   set-difference    (otherwise; rebuilds from a set)
# The tests below pin down the threshold, the membership check in the copy
# branch, and the contents of each branch.
# ---------------------------------------------------------------------------

_SET_BRANCH_ORDER_BUG = (
    "BUG: dissoc's set-difference branch rebuilds the result from a set, so "
    "key order is lost for ordered factories such as OrderedDict. Remaining "
    "keys come out in set order, not in their original order."
)


def test_dissoc_single_key():
    assert dissoc({"x": 1, "y": 2}, "y") == {"x": 1}


def test_dissoc_multiple_keys():
    assert dissoc({"x": 1, "y": 2}, "y", "x") == {}


def test_dissoc_ignores_missing_keys():
    assert dissoc({"x": 1}, "y") == {"x": 1}


def test_dissoc_missing_key_on_copy_branch_is_ignored():
    # 1 key over a 2-item dict takes the copy-then-delete branch, where the
    # missing key must be skipped rather than deleted.
    assert dissoc({"x": 1, "y": 2}, "z") == {"x": 1, "y": 2}


def test_dissoc_no_keys_returns_copy():
    d = {"x": 1, "y": 2}
    result = dissoc(d)
    assert result == d
    assert result is not d


def test_dissoc_no_keys_preserves_insertion_order():
    # Zero keys takes the copy branch; the result must keep d's order.
    d = {3: "c", 1: "a", 2: "b"}
    result = dissoc(d, factory=OrderedDict)
    assert list(result.items()) == [(3, "c"), (1, "a"), (2, "b")]


def test_dissoc_does_not_mutate_original():
    d = {"x": 1, "y": 2, "z": 3}
    dissoc(d, "x")
    assert d == {"x": 1, "y": 2, "z": 3}


def test_dissoc_small_key_count_branch():
    # 1 key removed from 10-key dict: copy-then-delete branch.
    d = {i: i for i in range(10)}
    result = dissoc(d, 3)
    assert result == {i: i for i in range(10) if i != 3}


def test_dissoc_large_key_count_branch():
    # Removing most keys from a small dict: set-difference branch.
    d = {"a": 1, "b": 2}
    result = dissoc(d, "a", "b")
    assert result == {}


def test_dissoc_large_key_count_branch_keeps_remaining_values():
    d = {"a": 1, "b": 2, "c": 3}
    result = dissoc(d, "a", "b", "missing")
    assert result == {"c": 3}


def test_dissoc_at_sixty_percent_boundary_removes_keys():
    # 3 of 5 keys is exactly 60%. Contents must be right whichever branch runs.
    d = {5: "e", 3: "c", 1: "a", 4: "d", 2: "b"}
    assert dissoc(d, 3, 4, 99) == {5: "e", 1: "a", 2: "b"}


@pytest.mark.xfail(strict=True, reason=_SET_BRANCH_ORDER_BUG)
def test_dissoc_set_branch_preserves_order_of_ordered_factory():
    # 2 keys from a 3-item dict takes the set-difference branch.
    # The correct result keeps the original order of the remaining items.
    # Strict xfail: fails on the current code, and XPASSes (so fails) if the
    # branch choice changes to copy-then-delete.
    d = {3: "c", 1: "a", 2: "b"}
    result = dissoc(d, 2, 99, factory=OrderedDict)
    assert list(result.items()) == [(3, "c"), (1, "a")]


@pytest.mark.xfail(strict=True, reason=_SET_BRANCH_ORDER_BUG)
def test_dissoc_exact_sixty_percent_uses_order_preserving_branch():
    # 3 keys from a 5-item dict is exactly len(d) * .6, which is the boundary.
    # The correct result keeps the original order. The set-difference branch
    # does not, so this is strict xfail. A `<=` threshold would take the
    # copy branch and XPASS, which fails this test.
    d = {5: "e", 3: "c", 1: "a", 4: "d", 2: "b"}
    result = dissoc(d, 3, 4, 99, factory=OrderedDict)
    assert list(result.items()) == [(5, "e"), (1, "a"), (2, "b")]


def test_dissoc_with_factory():
    result = dissoc({"x": 1, "y": 2}, "x", factory=OrderedDict)
    assert isinstance(result, OrderedDict)
    assert result == {"y": 2}


def test_dissoc_rejects_unknown_kwarg():
    with pytest.raises(TypeError, match=r"dissoc\(\) got an unexpected keyword argument 'bad'"):
        dissoc({}, "a", bad=1)


def test_dissoc_empty_dict_with_keys():
    assert dissoc({}, "a") == {}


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


def test_assoc_in_value_none():
    assert assoc_in({}, ["a"], None) == {"a": None}


def test_assoc_in_preserves_sibling_keys():
    d = {"a": {"b": 1, "c": 2}, "z": 9}
    assert assoc_in(d, ["a", "b"], 5) == {"a": {"b": 5, "c": 2}, "z": 9}


# ---------------------------------------------------------------------------
# update_in
# ---------------------------------------------------------------------------

def test_update_in_top_level():
    assert update_in({"a": 0}, ["a"], lambda x: x + 1) == {"a": 1}


def test_update_in_nested():
    d = {"a": {"b": 1}}
    assert update_in(d, ["a", "b"], lambda x: x + 1) == {"a": {"b": 2}}


def test_update_in_does_not_mutate_original_nested():
    d = {"a": {"b": 1}}
    update_in(d, ["a", "b"], lambda x: x + 1)
    assert d == {"a": {"b": 1}}


def test_update_in_missing_top_level_uses_default():
    assert update_in({}, ["a"], lambda x: x * 2, 5) == {"a": 10}


def test_update_in_creates_nested_with_default():
    assert update_in({}, [1, 2, 3], str, default="bar") == {1: {2: {3: "bar"}}}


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


def test_update_in_with_factory():
    result = update_in({"a": {"b": 1}}, ["a", "b"], lambda x: x, factory=OrderedDict)
    assert isinstance(result, OrderedDict)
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


def test_get_in_missing_key_returns_none_by_default(transaction):
    assert get_in(["purchase", "total"], transaction) is None


def test_get_in_missing_key_returns_custom_default(transaction):
    assert get_in(["purchase", "total"], transaction, 0) == 0


def test_get_in_bad_list_index_type_returns_default(transaction):
    assert get_in(["purchase", "items", "apple"], transaction) is None


def test_get_in_out_of_range_index_returns_default(transaction):
    assert get_in(["purchase", "items", 10], transaction, "fallback") == "fallback"


def test_get_in_missing_key_no_default_raises_keyerror():
    with pytest.raises(KeyError) as excinfo:
        get_in(["y"], {}, no_default=True)
    assert excinfo.value.args == ("y",)


def test_get_in_out_of_range_no_default_raises_indexerror():
    with pytest.raises(IndexError):
        get_in([5], [1, 2], no_default=True)


def test_get_in_bad_index_type_no_default_raises_typeerror():
    with pytest.raises(TypeError):
        get_in(["items", "apple"], {"items": [1]}, no_default=True)


def test_get_in_empty_keys_returns_collection():
    coll = {"a": 1}
    assert get_in([], coll) is coll


def test_get_in_tuple_keys(transaction):
    assert get_in(("purchase", "costs", 1), transaction) == 1.25


def test_get_in_returns_stored_none_not_default():
    assert get_in(["a"], {"a": None}, default="x") is None


def test_get_in_does_not_mutate_collection(transaction):
    before = repr(transaction)
    get_in(["purchase", "items", 0], transaction)
    assert repr(transaction) == before
