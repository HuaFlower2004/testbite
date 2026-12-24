from collections import Counter, OrderedDict
from copy import deepcopy

import pytest

from mergedeep import Strategy, merge


class Key:
    """Hashable helper whose deepcopy is a new object, so aliasing is observable by identity."""

    def __init__(self, value):
        self.value = value

    def __eq__(self, other):
        return isinstance(other, Key) and self.value == other.value

    def __hash__(self):
        return hash(self.value)


# ---------------------------------------------------------------------------
# General behaviour
# ---------------------------------------------------------------------------

def test_returns_the_destination_object():
    dst = {"a": 1}
    result = merge(dst, {"b": 2})
    assert result is dst


def test_adds_keys_that_only_exist_in_source():
    assert merge({"a": 1}, {"b": 2}) == {"a": 1, "b": 2}


def test_preserves_destination_only_keys():
    assert merge({"a": 1, "b": 2}, {"c": 3}) == {"a": 1, "b": 2, "c": 3}


def test_no_sources_returns_destination_unchanged():
    dst = {"a": {"b": [1]}}
    before = deepcopy(dst)
    result = merge(dst)
    assert result is dst
    assert result == before


def test_empty_source_leaves_destination_unchanged():
    dst = {"a": 1}
    assert merge(dst, {}) == {"a": 1}


def test_empty_destination_receives_source_contents():
    assert merge({}, {"a": {"b": 1}}) == {"a": {"b": 1}}


def test_multiple_sources_applied_left_to_right():
    result = merge({}, {"a": 1}, {"a": 2}, {"b": 3})
    assert result == {"a": 2, "b": 3}


def test_multiple_sources_with_additive_strategy():
    result = merge({"a": [1]}, {"a": [2]}, {"a": [3]}, strategy=Strategy.ADDITIVE)
    assert result == {"a": [1, 2, 3]}


def test_default_strategy_is_replace():
    assert merge({"a": [1]}, {"a": [2]}) == {"a": [2]}


def test_none_value_in_source_replaces_destination_value():
    assert merge({"a": 1}, {"a": None}) == {"a": None}


def test_source_is_not_mutated():
    src = {"a": {"b": [1]}, "c": [2]}
    snapshot = deepcopy(src)
    merge({"a": {"b": [9]}}, src, strategy=Strategy.ADDITIVE)
    assert src == snapshot


def test_values_from_source_are_copied_not_aliased():
    src = {"a": {"b": [1]}}
    dst = merge({}, src)
    assert dst["a"] is not src["a"]
    assert dst["a"]["b"] is not src["a"]["b"]

    dst["a"]["b"].append(2)
    assert src == {"a": {"b": [1]}}


def test_identical_objects_are_not_merged_with_themselves():
    shared = [1]
    dst = {"a": shared}
    result = merge(dst, {"a": shared}, strategy=Strategy.ADDITIVE)
    assert result["a"] == [1]
    assert result["a"] is shared


def test_identical_scalar_objects_keep_destination_value():
    value = object()
    dst = {"a": value}
    result = merge(dst, {"a": value})
    assert result["a"] is value


# ---------------------------------------------------------------------------
# Recursive merging of mappings
# ---------------------------------------------------------------------------

def test_nested_dicts_are_merged_recursively():
    dst = {"a": {"b": {"c": 1, "d": 2}}}
    src = {"a": {"b": {"d": 3, "e": 4}}}
    assert merge(dst, src) == {"a": {"b": {"c": 1, "d": 3, "e": 4}}}


def test_deeply_nested_dicts_are_merged():
    dst = {"l1": {"l2": {"l3": {"l4": "x"}}}}
    src = {"l1": {"l2": {"l3": {"l5": "y"}}}}
    assert merge(dst, src) == {"l1": {"l2": {"l3": {"l4": "x", "l5": "y"}}}}


def test_scalar_destination_replaced_by_dict_source():
    assert merge({"a": 5}, {"a": {"b": 1}}) == {"a": {"b": 1}}


def test_dict_destination_replaced_by_scalar_source():
    assert merge({"a": {"b": 1}}, {"a": 5}) == {"a": 5}


def test_mapping_subclass_in_destination_is_merged_in_place():
    inner = OrderedDict(x=1)
    dst = {"a": inner}
    result = merge(dst, {"a": {"y": 2}})
    assert result["a"] is inner
    assert dict(inner) == {"x": 1, "y": 2}


def test_recursive_merge_respects_strategy_at_depth():
    dst = {"a": {"b": [1]}}
    src = {"a": {"b": [2]}}
    assert merge(dst, src, strategy=Strategy.ADDITIVE) == {"a": {"b": [1, 2]}}


def test_dict_destination_with_counter_source_recurses_into_dict():
    # Counter is a Mapping but the pair is not two Counters, so the merge recurses.
    result = merge({"a": {"x": 1}}, {"a": Counter(y=1)})
    assert isinstance(result["a"], dict)
    assert result["a"] == {"x": 1, "y": 1}


def test_counter_destination_with_dict_source_recurses_into_counter():
    # Counter is a Mapping but the pair is not two Counters, so the merge recurses.
    result = merge({"a": Counter(x=1)}, {"a": {"y": 2}})
    assert isinstance(result["a"], Counter)
    assert result["a"] == Counter(x=1, y=2)


# ---------------------------------------------------------------------------
# REPLACE strategy
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "dst, src, expected",
    [
        ({"a": 1}, {"a": 2}, {"a": 2}),
        ({"a": "x"}, {"a": "y"}, {"a": "y"}),
        ({"a": 1}, {"a": "1"}, {"a": "1"}),
    ],
    ids=["int", "str", "int-to-str"],
)
def test_replace_scalars(dst, src, expected):
    assert merge(dst, src, strategy=Strategy.REPLACE) == expected


def test_replace_does_not_combine_lists():
    assert merge({"a": [1, 2]}, {"a": [3]}, strategy=Strategy.REPLACE) == {"a": [3]}


def test_replace_does_not_combine_sets():
    assert merge({"a": {1, 2}}, {"a": {3}}, strategy=Strategy.REPLACE) == {"a": {3}}


def test_replace_does_not_combine_tuples():
    assert merge({"a": (1,)}, {"a": (2, 3)}, strategy=Strategy.REPLACE) == {"a": (2, 3)}


def test_replace_merges_counters_key_by_key_overwriting_values():
    dst = {"c": Counter(a=1, b=2)}
    src = {"c": Counter(b=5, c=3)}
    result = merge(dst, src, strategy=Strategy.REPLACE)
    assert result == {"c": Counter(a=1, b=5, c=3)}


def test_replace_scalar_destination_with_counter_source_copies_counter():
    # Only the source is a Counter, so this is a plain replacement, not a Counter merge.
    result = merge({"a": 1}, {"a": Counter(x=1)}, strategy=Strategy.REPLACE)
    assert isinstance(result["a"], Counter)
    assert result == {"a": Counter(x=1)}


def test_replace_counter_destination_with_list_source_replaces_value():
    # Only the destination is a Counter, so this is a plain replacement, not a Counter merge.
    result = merge({"a": Counter(a=1)}, {"a": [2]}, strategy=Strategy.REPLACE)
    assert result == {"a": [2]}


def test_replace_copies_incoming_value_over_existing_scalar():
    src = {"a": {"b": [1]}}
    snapshot = deepcopy(src)
    dst = merge({"a": 1}, src)
    assert dst["a"] == {"b": [1]}
    dst["a"]["b"].append(2)
    assert src == snapshot


# ---------------------------------------------------------------------------
# ADDITIVE strategy
# ---------------------------------------------------------------------------

def test_additive_concatenates_lists():
    assert merge({"a": [1, 2]}, {"a": [3]}, strategy=Strategy.ADDITIVE) == {"a": [1, 2, 3]}


def test_additive_unions_sets():
    assert merge({"a": {1, 2}}, {"a": {2, 3}}, strategy=Strategy.ADDITIVE) == {"a": {1, 2, 3}}


def test_additive_set_union_copies_incoming_elements():
    src_key = Key(2)
    src = {"a": {src_key}}
    dst = merge({"a": {Key(1)}}, src, strategy=Strategy.ADDITIVE)
    incoming = next(k for k in dst["a"] if k == Key(2))
    assert incoming is not src_key
    assert any(k is src_key for k in src["a"])


def test_additive_concatenates_tuples():
    assert merge({"a": (1,)}, {"a": (2, 3)}, strategy=Strategy.ADDITIVE) == {"a": (1, 2, 3)}


def test_additive_tuple_concatenation_copies_incoming_items():
    src_item = {"x": 1}
    src = {"a": (src_item,)}
    dst = merge({"a": ({"x": 0},)}, src, strategy=Strategy.ADDITIVE)
    assert dst["a"][1] == {"x": 1}
    assert dst["a"][1] is not src_item
    assert src == {"a": ({"x": 1},)}


def test_additive_sums_counters():
    dst = {"c": Counter(a=1, b=2)}
    src = {"c": Counter(b=3, c=1)}
    result = merge(dst, src, strategy=Strategy.ADDITIVE)
    assert result == {"c": Counter(a=1, b=5, c=1)}


def test_additive_counter_sum_copies_incoming_keys():
    src_key = Key(2)
    src = {"c": Counter({src_key: 1})}
    dst = merge({"c": Counter({Key(1): 1})}, src, strategy=Strategy.ADDITIVE)
    incoming = next(k for k in dst["c"] if k == Key(2))
    assert incoming is not src_key
    assert dst["c"][Key(2)] == 1
    assert any(k is src_key for k in src["c"])


def test_additive_keeps_destination_list_identity():
    dst_list = [1]
    dst = {"a": dst_list}
    merge(dst, {"a": [2]}, strategy=Strategy.ADDITIVE)
    assert dst["a"] is dst_list
    assert dst_list == [1, 2]


def test_additive_adds_new_keys():
    assert merge({"a": [1]}, {"b": [2]}, strategy=Strategy.ADDITIVE) == {"a": [1], "b": [2]}


def test_additive_deep_copies_extended_items():
    src = {"a": [{"x": 1}]}
    dst = merge({"a": []}, src, strategy=Strategy.ADDITIVE)
    assert dst["a"][0] == {"x": 1}
    assert dst["a"][0] is not src["a"][0]


def test_additive_set_destination_with_counter_source_replaces_with_counter():
    result = merge({"a": {1}}, {"a": Counter(a=1)}, strategy=Strategy.ADDITIVE)
    assert isinstance(result["a"], Counter)
    assert result == {"a": Counter(a=1)}


def test_additive_counter_destination_with_list_source_replaces_with_list():
    result = merge({"a": Counter(a=1)}, {"a": [2]}, strategy=Strategy.ADDITIVE)
    assert result == {"a": [2]}


@pytest.mark.parametrize(
    "dst, src, expected",
    [
        ({"a": [1]}, {"a": (2,)}, {"a": (2,)}),
        ({"a": (1,)}, {"a": [2]}, {"a": [2]}),
        ({"a": {1}}, {"a": [2]}, {"a": [2]}),
        ({"a": [1]}, {"a": {2}}, {"a": {2}}),
        ({"a": 1}, {"a": [2]}, {"a": [2]}),
        ({"a": [1]}, {"a": 5}, {"a": 5}),
    ],
    ids=["list-tuple", "tuple-list", "set-list", "list-set", "scalar-list", "list-scalar"],
)
def test_additive_falls_back_to_replace_on_mismatched_types(dst, src, expected):
    assert merge(dst, src, strategy=Strategy.ADDITIVE) == expected


# ---------------------------------------------------------------------------
# TYPESAFE_REPLACE strategy
# ---------------------------------------------------------------------------

def test_typesafe_replace_replaces_same_type_values():
    assert merge({"a": 1}, {"a": 2}, strategy=Strategy.TYPESAFE_REPLACE) == {"a": 2}


def test_typesafe_replace_replaces_same_type_lists_without_combining():
    result = merge({"a": [1]}, {"a": [2]}, strategy=Strategy.TYPESAFE_REPLACE)
    assert result == {"a": [2]}


@pytest.mark.parametrize(
    "dst, src",
    [
        ({"a": 1}, {"a": "1"}),
        ({"a": 1}, {"a": 1.0}),
        ({"a": None}, {"a": 1}),
        ({"a": [1]}, {"a": (1,)}),
        ({"a": {1}}, {"a": [1]}),
    ],
    ids=["int-str", "int-float", "none-int", "list-tuple", "set-list"],
)
def test_typesafe_replace_raises_on_type_mismatch(dst, src):
    with pytest.raises(TypeError, match=r'for key: "a"'):
        merge(dst, src, strategy=Strategy.TYPESAFE_REPLACE)


def test_typesafe_replace_allows_keys_only_in_source_of_any_type():
    assert merge({"a": 1}, {"b": "anything"}, strategy=Strategy.TYPESAFE_REPLACE) == {
        "a": 1,
        "b": "anything",
    }


def test_typesafe_replace_checks_nested_keys():
    with pytest.raises(TypeError, match=r'for key: "b"'):
        merge({"a": {"b": 1}}, {"a": {"b": "x"}}, strategy=Strategy.TYPESAFE_REPLACE)


def test_typesafe_replace_allows_nested_dicts_to_recurse():
    dst = {"a": {"b": 1}}
    src = {"a": {"c": 2}}
    assert merge(dst, src, strategy=Strategy.TYPESAFE_REPLACE) == {"a": {"b": 1, "c": 2}}


# ---------------------------------------------------------------------------
# TYPESAFE alias
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("strategy", [Strategy.TYPESAFE, Strategy.TYPESAFE_REPLACE])
def test_typesafe_alias_replaces_same_type_values(strategy):
    assert merge({"a": [1]}, {"a": [2]}, strategy=strategy) == {"a": [2]}


@pytest.mark.parametrize("strategy", [Strategy.TYPESAFE, Strategy.TYPESAFE_REPLACE])
def test_typesafe_alias_raises_on_type_mismatch(strategy):
    with pytest.raises(TypeError, match=r'for key: "a"'):
        merge({"a": 1}, {"a": "1"}, strategy=strategy)


# ---------------------------------------------------------------------------
# TYPESAFE_ADDITIVE strategy
# ---------------------------------------------------------------------------

def test_typesafe_additive_concatenates_lists():
    result = merge({"a": [1]}, {"a": [2]}, strategy=Strategy.TYPESAFE_ADDITIVE)
    assert result == {"a": [1, 2]}


def test_typesafe_additive_unions_sets():
    result = merge({"a": {1}}, {"a": {2}}, strategy=Strategy.TYPESAFE_ADDITIVE)
    assert result == {"a": {1, 2}}


def test_typesafe_additive_concatenates_tuples():
    result = merge({"a": (1,)}, {"a": (2,)}, strategy=Strategy.TYPESAFE_ADDITIVE)
    assert result == {"a": (1, 2)}


def test_typesafe_additive_sums_counters():
    result = merge(
        {"c": Counter(a=1)},
        {"c": Counter(a=2, b=1)},
        strategy=Strategy.TYPESAFE_ADDITIVE,
    )
    assert result == {"c": Counter(a=3, b=1)}


def test_typesafe_additive_raises_on_type_mismatch():
    with pytest.raises(TypeError, match=r'for key: "a"'):
        merge({"a": [1]}, {"a": (2,)}, strategy=Strategy.TYPESAFE_ADDITIVE)


def test_typesafe_additive_raises_on_nested_type_mismatch():
    with pytest.raises(TypeError, match=r'for key: "b"'):
        merge(
            {"a": {"b": [1]}},
            {"a": {"b": {2}}},
            strategy=Strategy.TYPESAFE_ADDITIVE,
        )


def test_typesafe_additive_allows_keys_only_in_source():
    result = merge({"a": [1]}, {"b": 2}, strategy=Strategy.TYPESAFE_ADDITIVE)
    assert result == {"a": [1], "b": 2}


# ---------------------------------------------------------------------------
# Strategy enum
# ---------------------------------------------------------------------------

def test_strategy_members_are_defined():
    assert {member.name for member in Strategy} == {
        "REPLACE",
        "ADDITIVE",
        "TYPESAFE",
        "TYPESAFE_REPLACE",
        "TYPESAFE_ADDITIVE",
    }


def test_strategy_values_are_stable():
    assert Strategy.REPLACE.value == 0
    assert Strategy.ADDITIVE.value == 1
    assert Strategy.TYPESAFE.value == 2
    assert Strategy.TYPESAFE_REPLACE.value == 3
    assert Strategy.TYPESAFE_ADDITIVE.value == 4
