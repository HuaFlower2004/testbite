import copy
from collections import Counter, UserDict

import pytest

from mergedeep import Strategy, merge

ALL_STRATEGIES = list(Strategy)
TYPESAFE_STRATEGIES = [
    Strategy.TYPESAFE,
    Strategy.TYPESAFE_REPLACE,
    Strategy.TYPESAFE_ADDITIVE,
]


# --- Strategy enum -----------------------------------------------------------

def test_strategy_enum_members_and_values():
    assert {s.name: s.value for s in Strategy} == {
        "REPLACE": 0,
        "ADDITIVE": 1,
        "TYPESAFE": 2,
        "TYPESAFE_REPLACE": 3,
        "TYPESAFE_ADDITIVE": 4,
    }


# --- Basic behaviour ---------------------------------------------------------

def test_merge_returns_the_destination_object():
    dst = {"a": 1}
    result = merge(dst, {"b": 2})
    assert result is dst
    assert dst == {"a": 1, "b": 2}


def test_merge_without_sources_returns_destination_unchanged():
    dst = {"a": [1]}
    result = merge(dst)
    assert result is dst
    assert dst == {"a": [1]}


def test_empty_source_is_a_noop():
    dst = {"a": {"b": 1}}
    merge(dst, {})
    assert dst == {"a": {"b": 1}}


def test_destination_only_keys_are_preserved():
    dst = {"keep": [1], "nested": {"x": 1}}
    merge(dst, {"other": 2})
    assert dst == {"keep": [1], "nested": {"x": 1}, "other": 2}


def test_source_only_keys_are_added():
    dst = {"a": 1}
    merge(dst, {"b": {"c": 2}})
    assert dst == {"a": 1, "b": {"c": 2}}


def test_default_strategy_is_replace():
    dst = {"a": [1, 2]}
    merge(dst, {"a": [3]})
    assert dst == {"a": [3]}


def test_multiple_sources_are_applied_left_to_right_for_replace():
    dst = {}
    merge(dst, {"a": 1, "b": 1}, {"a": 2}, {"a": 3})
    assert dst == {"a": 3, "b": 1}


def test_multiple_sources_are_applied_left_to_right_for_additive():
    dst = {"a": [0]}
    merge(dst, {"a": [1]}, {"a": [2]}, strategy=Strategy.ADDITIVE)
    assert dst == {"a": [0, 1, 2]}


# --- Recursion into mappings -------------------------------------------------

def test_nested_mappings_are_merged_recursively():
    dst = {"a": {"b": {"c": 1, "keep": True}, "x": 0}}
    src = {"a": {"b": {"c": 2, "new": 3}}}
    merge(dst, src)
    assert dst == {"a": {"b": {"c": 2, "keep": True, "new": 3}, "x": 0}}


def test_existing_empty_mapping_is_merged_in_place_not_replaced():
    inner = {}
    dst = {"a": inner}
    merge(dst, {"a": {"x": 1}})
    assert dst["a"] is inner
    assert inner == {"x": 1}


def test_none_existing_value_is_replaced_not_merged():
    dst = {"a": None}
    merge(dst, {"a": {"x": 1}})
    assert dst == {"a": {"x": 1}}


def test_mapping_replaced_by_scalar_under_replace():
    dst = {"a": {"x": 1}}
    merge(dst, {"a": 5})
    assert dst == {"a": 5}


def test_scalar_replaced_by_mapping_is_a_deep_copy():
    src = {"a": {"x": [1]}}
    dst = {"a": 1}
    merge(dst, src)
    assert dst == {"a": {"x": [1]}}
    assert dst["a"] is not src["a"]
    assert dst["a"]["x"] is not src["a"]["x"]


def test_any_mutable_mapping_is_supported_as_destination_and_source():
    dst = UserDict({"a": UserDict({"x": 1})})
    merge(dst, UserDict({"a": {"y": 2}}))
    assert dict(dst["a"]) == {"x": 1, "y": 2}


@pytest.mark.parametrize("falsy", [None, 0, "", [], False])
def test_falsy_source_values_replace_existing_values(falsy):
    dst = {"a": "value"}
    merge(dst, {"a": falsy})
    assert type(dst["a"]) is type(falsy)
    assert dst["a"] == falsy


def test_copied_values_are_independent_of_source():
    src = {"new": {"inner": [1, 2]}, "a": {"b": [3]}}
    dst = {"a": {"b": [0]}}
    merge(dst, src)
    src["new"]["inner"].append(99)
    src["a"]["b"].append(99)
    assert dst == {"new": {"inner": [1, 2]}, "a": {"b": [3]}}


# --- REPLACE -----------------------------------------------------------------

@pytest.mark.parametrize("dst_val, src_val", [
    ([1, 2], [3]),
    ((1, 2), (3,)),
    ({1, 2}, {3}),
])
def test_replace_swaps_collections_instead_of_combining(dst_val, src_val):
    dst = {"a": dst_val}
    merge(dst, {"a": src_val}, strategy=Strategy.REPLACE)
    assert dst == {"a": src_val}
    assert type(dst["a"]) is type(src_val)


def test_replace_merges_counters_key_by_key_without_summing():
    dst = {"c": Counter(a=1, b=2)}
    merge(dst, {"c": Counter(a=5, c=4)}, strategy=Strategy.REPLACE)
    assert dst == {"c": Counter(a=5, b=2, c=4)}


# --- Behaviour shared by every strategy --------------------------------------

@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_scalar_conflict_takes_source_value(strategy):
    dst = {"a": 1}
    merge(dst, {"a": 2}, strategy=strategy)
    assert dst == {"a": 2}


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_identical_objects_are_left_untouched(strategy):
    shared = [1, 2]
    dst = {"a": shared}
    merge(dst, {"a": shared}, strategy=strategy)
    assert dst["a"] is shared
    assert dst["a"] == [1, 2]


@pytest.mark.parametrize("strategy", ALL_STRATEGIES)
def test_sources_are_not_mutated(strategy):
    src = {"a": [2], "n": 2, "c": Counter(x=2), "t": (2,), "s": {2}, "m": {"k": 2}}
    snapshot = copy.deepcopy(src)
    dst = {"a": [1], "n": 1, "c": Counter(x=1), "t": (1,), "s": {1}, "m": {"k": 1}}
    merge(dst, src, strategy=strategy)
    assert src == snapshot


# --- ADDITIVE ----------------------------------------------------------------

def test_additive_concatenates_lists_in_order():
    dst = {"a": [1, 2]}
    merge(dst, {"a": [3, 4]}, strategy=Strategy.ADDITIVE)
    assert dst == {"a": [1, 2, 3, 4]}


def test_additive_list_items_are_deep_copied():
    item = {"x": 1}
    dst = {"a": []}
    merge(dst, {"a": [item]}, strategy=Strategy.ADDITIVE)
    assert dst == {"a": [{"x": 1}]}
    assert dst["a"][0] is not item


def test_additive_unions_sets():
    dst = {"a": {1, 2}}
    merge(dst, {"a": {2, 3}}, strategy=Strategy.ADDITIVE)
    assert dst == {"a": {1, 2, 3}}


def test_additive_concatenates_tuples():
    dst = {"a": (1, 2)}
    merge(dst, {"a": (3,)}, strategy=Strategy.ADDITIVE)
    assert dst == {"a": (1, 2, 3)}
    assert type(dst["a"]) is tuple


def test_additive_sums_counters_key_by_key():
    dst = {"c": Counter(a=1, b=2)}
    merge(dst, {"c": Counter(a=3, c=4)}, strategy=Strategy.ADDITIVE)
    assert dst == {"c": Counter(a=4, b=2, c=4)}
    assert isinstance(dst["c"], Counter)


def test_additive_applies_inside_nested_mappings():
    dst = {"outer": {"items": [1], "name": "a"}}
    merge(dst, {"outer": {"items": [2], "name": "b"}}, strategy=Strategy.ADDITIVE)
    assert dst == {"outer": {"items": [1, 2], "name": "b"}}


@pytest.mark.parametrize("dst_val, src_val", [
    ([1], (2,)),
    ((1,), [2]),
    ([1], {2}),
    ({2}, [1]),
    (1, [2]),
    ([1], "ab"),
    (None, [2]),
])
def test_additive_falls_back_to_replace_for_mismatched_types(dst_val, src_val):
    dst = {"a": dst_val}
    merge(dst, {"a": src_val}, strategy=Strategy.ADDITIVE)
    assert dst == {"a": src_val}
    assert type(dst["a"]) is type(src_val)


# --- TYPESAFE family ---------------------------------------------------------

@pytest.mark.parametrize("strategy", TYPESAFE_STRATEGIES)
@pytest.mark.parametrize("dst_val, src_val", [
    (1, "x"),
    ("x", 1),
    (1, 1.0),
    (True, 1),
    (1, None),
    (None, 0),
    ({"x": 1}, 1),
    ([1], (1,)),
    ((1,), [1]),
])
def test_typesafe_raises_on_type_mismatch(strategy, dst_val, src_val):
    dst = {"a": dst_val}
    with pytest.raises(TypeError, match='for key: "a"'):
        merge(dst, {"a": src_val}, strategy=strategy)


@pytest.mark.parametrize("strategy", TYPESAFE_STRATEGIES)
def test_typesafe_is_enforced_inside_nested_mappings(strategy):
    with pytest.raises(TypeError, match='for key: "b"'):
        merge({"a": {"b": "x"}}, {"a": {"b": 1}}, strategy=strategy)


@pytest.mark.parametrize("strategy", TYPESAFE_STRATEGIES)
def test_typesafe_allows_new_keys_of_any_type(strategy):
    dst = {"a": 1}
    merge(dst, {"b": "x", "c": None}, strategy=strategy)
    assert dst == {"a": 1, "b": "x", "c": None}


@pytest.mark.parametrize("strategy", [Strategy.TYPESAFE, Strategy.TYPESAFE_REPLACE])
def test_typesafe_replace_replaces_same_type_values(strategy):
    dst = {"l": [1, 2], "n": 1, "s": "x", "m": {"k": 1}}
    merge(dst, {"l": [3], "n": 2, "s": "y", "m": {"k": 5}}, strategy=strategy)
    assert dst == {"l": [3], "n": 2, "s": "y", "m": {"k": 5}}


def test_typesafe_additive_combines_same_type_collections():
    dst = {"l": [1], "c": Counter(a=1), "s": {1}, "t": (1,)}
    merge(
        dst,
        {"l": [2], "c": Counter(a=2), "s": {2}, "t": (2,)},
        strategy=Strategy.TYPESAFE_ADDITIVE,
    )
    assert dst == {"l": [1, 2], "c": Counter(a=3), "s": {1, 2}, "t": (1, 2)}


def test_typesafe_alias_behaves_like_typesafe_replace():
    def run(strategy):
        dst = {"l": [1], "n": 1, "m": {"k": [1]}}
        merge(dst, {"l": [2], "n": 2, "m": {"k": [2]}}, strategy=strategy)
        return dst

    assert run(Strategy.TYPESAFE) == run(Strategy.TYPESAFE_REPLACE)


def test_typesafe_error_message_names_both_types_and_key():
    with pytest.raises(TypeError) as excinfo:
        merge({"key": 1}, {"key": "x"}, strategy=Strategy.TYPESAFE)
    message = str(excinfo.value)
    assert "<class 'int'>" in message
    assert "<class 'str'>" in message
    assert 'for key: "key"' in message
