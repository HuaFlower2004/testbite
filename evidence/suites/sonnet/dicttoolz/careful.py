import types
from collections import OrderedDict, defaultdict

import pytest

import dicttoolz
from dicttoolz import (assoc, assoc_in, dissoc, get_in, itemfilter, itemmap,
                       keyfilter, keymap, merge, merge_with, update_in,
                       valfilter, valmap)


class CustomDict(dict):
    pass


def inc(x):
    return x + 1


def assert_dict(result, expected, cls=dict):
    assert type(result) is cls
    assert result == expected


def test_public_api():
    assert set(dicttoolz.__all__) == {
        "merge", "merge_with", "valmap", "keymap", "itemmap", "valfilter",
        "keyfilter", "itemfilter", "assoc", "dissoc", "assoc_in",
        "update_in", "get_in",
    }


# merge

def test_merge_later_dicts_win_and_inputs_are_unchanged():
    a, b, c = {1: "a", 2: "a"}, {2: "b", 3: "b"}, {3: "c"}
    assert_dict(merge(a, b, c), {1: "a", 2: "b", 3: "c"})
    assert a == {1: "a", 2: "a"}
    assert b == {2: "b", 3: "b"}
    assert c == {3: "c"}


def test_merge_no_arguments():
    assert_dict(merge(), {})


@pytest.mark.parametrize("mapping", [
    {"a": 1},
    OrderedDict(a=1),
    types.MappingProxyType({"a": 1}),
])
def test_merge_single_mapping_returns_new_dict(mapping):
    result = merge(mapping)
    assert_dict(result, {"a": 1})
    assert result is not mapping


@pytest.mark.parametrize("container", [list, tuple, iter])
def test_merge_single_iterable_of_dicts(container):
    dicts = container([{1: 1, 2: 2}, {2: 3}])
    assert_dict(merge(dicts), {1: 1, 2: 3})


def test_merge_factory():
    assert_dict(merge({1: 2}, {3: 4}, factory=CustomDict),
                {1: 2, 3: 4}, CustomDict)
    assert_dict(merge([{1: 2}, {3: 4}], factory=CustomDict),
                {1: 2, 3: 4}, CustomDict)


# merge_with

def test_merge_with_passes_ordered_lists_to_func():
    calls = []

    def record(values):
        calls.append(values)
        return tuple(values)

    a, b, c = {"x": 1, "y": 2}, {"x": 3}, {"x": 1, "z": 4}
    result = merge_with(record, a, b, c)

    assert_dict(result, {"x": (1, 3, 1), "y": (2,), "z": (4,)})
    assert sorted(calls) == [[1, 3, 1], [2], [4]]
    assert all(type(values) is list for values in calls)
    assert a == {"x": 1, "y": 2}
    assert b == {"x": 3}
    assert c == {"x": 1, "z": 4}


def test_merge_with_no_dicts():
    assert_dict(merge_with(sum), {})


def test_merge_with_single_mapping():
    assert_dict(merge_with(sum, types.MappingProxyType({1: 2})), {1: 2})


@pytest.mark.parametrize("container", [list, tuple, iter])
def test_merge_with_single_iterable_of_dicts(container):
    dicts = container([{1: 1}, {1: 10, 2: 2}])
    assert_dict(merge_with(sum, dicts), {1: 11, 2: 2})


def test_merge_with_factory():
    assert_dict(merge_with(sum, {1: 1}, {1: 2}, factory=CustomDict),
                {1: 3}, CustomDict)


@pytest.mark.parametrize("name, call", [
    ("merge", lambda: merge({}, {}, bogus=1)),
    ("merge_with", lambda: merge_with(sum, {}, {}, bogus=1)),
    ("dissoc", lambda: dissoc({}, "a", bogus=1)),
    ("merge", lambda: merge({}, factory=dict, bogus=1)),
])
def test_unexpected_keyword_argument(name, call):
    with pytest.raises(TypeError) as info:
        call()
    assert str(info.value) == (
        "{}() got an unexpected keyword argument 'bogus'".format(name))


# maps and filters

def test_valmap():
    d = {"a": 1, "b": 2}
    result = valmap(inc, d)
    assert_dict(result, {"a": 2, "b": 3})
    assert list(result) == ["a", "b"]
    assert d == {"a": 1, "b": 2}


def test_keymap():
    d = {"a": 1, "b": 2}
    result = keymap(str.upper, d)
    assert_dict(result, {"A": 1, "B": 2})
    assert list(result) == ["A", "B"]
    assert d == {"a": 1, "b": 2}


def test_keymap_colliding_keys_last_wins():
    assert_dict(keymap(abs, {-1: "first", 1: "last"}), {1: "last"})


def test_itemmap():
    d = {"a": 1, "b": 2}
    seen = []

    def swap(item):
        seen.append(item)
        return item[1], item[0]

    assert_dict(itemmap(swap, d), {1: "a", 2: "b"})
    assert seen == [("a", 1), ("b", 2)]
    assert d == {"a": 1, "b": 2}


@pytest.mark.parametrize("func, arg, expected", [
    (valfilter, lambda v: v > 15, {2: 20, 3: 30}),
    (keyfilter, lambda k: k > 1, {2: 20, 3: 30}),
    (itemfilter, lambda kv: kv[0] < 3 and kv[1] > 10, {2: 20}),
])
def test_filters(func, arg, expected):
    d = {1: 10, 2: 20, 3: 30}
    result = func(arg, d)
    assert_dict(result, expected)
    assert list(result) == list(expected)
    assert d == {1: 10, 2: 20, 3: 30}


@pytest.mark.parametrize("func, predicate", [
    (valfilter, lambda v: v),
    (keyfilter, lambda k: k),
    (itemfilter, lambda kv: kv[1]),
])
def test_filters_use_truthiness(func, predicate):
    d = {0: 0, "": "", "a": "a", 2: 2}
    assert_dict(func(predicate, d), {"a": "a", 2: 2})


@pytest.mark.parametrize("func, arg, expected", [
    (valmap, inc, {1: 3}),
    (keymap, inc, {2: 2}),
    (itemmap, lambda kv: (kv[1], kv[0]), {2: 1}),
    (valfilter, lambda v: True, {1: 2}),
    (keyfilter, lambda k: True, {1: 2}),
    (itemfilter, lambda kv: True, {1: 2}),
])
def test_map_and_filter_factory(func, arg, expected):
    assert_dict(func(arg, {1: 2}, factory=CustomDict), expected, CustomDict)
    assert_dict(func(arg, {1: 2}, CustomDict), expected, CustomDict)
    assert_dict(func(arg, {1: 2}), expected)
    assert_dict(func(arg, {}), {})


# assoc

@pytest.mark.parametrize("key, value, expected", [
    ("a", 9, {"a": 9, "b": 2}),
    ("c", 3, {"a": 1, "b": 2, "c": 3}),
    ("a", None, {"a": None, "b": 2}),
])
def test_assoc(key, value, expected):
    d = {"a": 1, "b": 2}
    result = assoc(d, key, value)
    assert_dict(result, expected)
    assert result is not d
    assert d == {"a": 1, "b": 2}


def test_assoc_factory():
    assert_dict(assoc({1: 2}, 3, 4, factory=CustomDict),
                {1: 2, 3: 4}, CustomDict)


# dissoc
# Few keys relative to len(d) and many keys take different code paths.

@pytest.mark.parametrize("keys", [
    (),
    (0,),
    (0, 5),
    (99,),
    (0, 0, 99),
    (0, 1, 2, 3, 4),
    (0, 1, 2, 3, 4, 5),
    (0, 1, 2, 3, 4, 5, 6, 7, 99),
    tuple(range(10)),
    tuple(range(20)),
])
def test_dissoc(keys):
    original = {i: str(i) for i in range(10)}
    d = dict(original)
    result = dissoc(d, *keys)
    assert_dict(result, {k: v for k, v in original.items() if k not in keys})
    assert result is not d
    assert d == original


def test_dissoc_empty_dict():
    assert_dict(dissoc({}), {})
    assert_dict(dissoc({}, "a"), {})


@pytest.mark.parametrize("keys, expected", [
    ((1,), {2: 2, 3: 3, 4: 4}),
    ((1, 2, 3), {4: 4}),
])
def test_dissoc_factory(keys, expected):
    d = {1: 1, 2: 2, 3: 3, 4: 4}
    assert_dict(dissoc(d, *keys, factory=CustomDict), expected, CustomDict)


@pytest.mark.parametrize("keys", [("missing",), ("missing", "a", "b")])
def test_dissoc_missing_keys_with_defaultdict_factory(keys):
    d = {"a": 1, "b": 2, "c": 3}
    result = dissoc(d, *keys, factory=lambda: defaultdict(int))
    assert result == {k: v for k, v in d.items() if k not in keys}


# update_in

def test_update_in_top_level():
    d = {"a": 1, "b": 2}
    assert_dict(update_in(d, ["a"], inc), {"a": 2, "b": 2})
    assert d == {"a": 1, "b": 2}


def test_update_in_nested_does_not_mutate_any_level():
    sibling = {"keep": True}
    leaf = {"c": 1, "d": 2}
    middle = {"b": leaf, "other": 3}
    d = {"a": middle, "s": sibling}

    result = update_in(d, ["a", "b", "c"], inc)

    assert_dict(result, {"a": {"b": {"c": 2, "d": 2}, "other": 3},
                         "s": {"keep": True}})
    assert d == {"a": {"b": {"c": 1, "d": 2}, "other": 3},
                 "s": {"keep": True}}
    assert d["a"] is middle
    assert middle["b"] is leaf
    assert result is not d
    assert result["a"] is not middle
    assert result["a"]["b"] is not leaf
    assert result["s"] is sibling


@pytest.mark.parametrize("default, expected", [(None, None), (7, 7)])
def test_update_in_missing_key_passes_default(default, expected):
    seen = []

    def func(x):
        seen.append(x)
        return x

    result = update_in({}, ["a", "b"], func, default=default)
    assert_dict(result, {"a": {"b": expected}})
    assert seen == [expected]


@pytest.mark.parametrize("value", [None, 0, False, ""])
def test_update_in_existing_falsy_value_is_not_replaced(value):
    result = update_in({"a": value}, ["a"], lambda x: [x], default="default")
    assert result == {"a": [value]}
    assert result["a"][0] is value


def test_update_in_missing_branch_does_not_read_from_parent():
    d = {"a": 5, "b": {"z": 1}}
    result = update_in(d, ["x", "a"], inc, default=0)
    assert result == {"a": 5, "b": {"z": 1}, "x": {"a": 1}}
    result = update_in(d, ["x", "b", "a"], inc, default=0)
    assert result == {"a": 5, "b": {"z": 1}, "x": {"b": {"a": 1}}}
    assert d == {"a": 5, "b": {"z": 1}}


def test_update_in_partially_existing_path():
    d = {"a": {"x": 1}}
    result = update_in(d, ["a", "b", "c"], inc, default=0)
    assert result == {"a": {"x": 1, "b": {"c": 1}}}
    assert d == {"a": {"x": 1}}


@pytest.mark.parametrize("keys", [("a", "b"), iter(["a", "b"])])
def test_update_in_accepts_any_iterable_of_keys(keys):
    assert update_in({"a": {"b": 1}}, keys, inc) == {"a": {"b": 2}}


def test_update_in_factory_applies_to_every_level():
    result = update_in({"a": {"b": {}}}, ["a", "b", "c"], inc, 0,
                       factory=CustomDict)
    assert_dict(result, {"a": {"b": {"c": 1}}}, CustomDict)
    assert type(result["a"]) is CustomDict
    assert type(result["a"]["b"]) is CustomDict

    result = update_in({}, ["a", "b", "c"], inc, 0, CustomDict)
    assert type(result) is CustomDict
    assert type(result["a"]) is CustomDict
    assert type(result["a"]["b"]) is CustomDict


def test_update_in_defaultdict_uses_explicit_default():
    def factory():
        return defaultdict(lambda: 100)

    d = factory()
    result = update_in(d, ["a"], inc, default=0, factory=factory)
    assert result == {"a": 1}
    result = update_in(d, ["a", "b"], inc, default=0, factory=factory)
    assert result == {"a": {"b": 1}}
    assert d == {}


def test_update_in_non_mapping_intermediate_raises():
    with pytest.raises(TypeError):
        update_in({"a": 1}, ["a", "b"], inc, 0)


# assoc_in

def test_assoc_in_replaces_without_mutating():
    d = {"a": {"b": 1, "c": 2}}
    assert_dict(assoc_in(d, ["a", "b"], 9), {"a": {"b": 9, "c": 2}})
    assert d == {"a": {"b": 1, "c": 2}}


@pytest.mark.parametrize("value", [None, 0, [1], {"k": "v"}, inc])
def test_assoc_in_stores_value_itself(value):
    assert assoc_in({}, ["a", "b"], value)["a"]["b"] is value
    assert assoc_in({"a": 1}, ["a"], value)["a"] is value


def test_assoc_in_factory():
    result = assoc_in({}, ["a", "b"], 1, factory=CustomDict)
    assert_dict(result, {"a": {"b": 1}}, CustomDict)
    assert type(result["a"]) is CustomDict


# get_in

@pytest.mark.parametrize("keys, expected", [
    (["a"], {"b": [10, {"c": "found"}]}),
    (["a", "b", 0], 10),
    (["a", "b", -1, "c"], "found"),
])
def test_get_in_found(keys, expected):
    coll = {"a": {"b": [10, {"c": "found"}]}}
    assert get_in(keys, coll) == expected
    assert get_in(keys, coll, default="nope", no_default=True) == expected


def test_get_in_empty_keys_returns_collection():
    coll = {"a": 1}
    assert get_in([], coll) is coll


@pytest.mark.parametrize("value", [None, 0, False, ""])
def test_get_in_returns_existing_falsy_value(value):
    assert get_in(["a"], {"a": value}, default="default") is value


@pytest.mark.parametrize("keys, coll, error", [
    (["x"], {}, KeyError),
    (["a", "x"], {"a": {}}, KeyError),
    ([5], [1, 2], IndexError),
    (["x"], [1, 2], TypeError),
    (["a", "b"], {"a": None}, TypeError),
])
def test_get_in_failures(keys, coll, error):
    sentinel = object()
    assert get_in(keys, coll) is None
    assert get_in(keys, coll, sentinel) is sentinel
    assert get_in(keys, coll, default=sentinel) is sentinel
    with pytest.raises(error):
        get_in(keys, coll, default=sentinel, no_default=True)


def test_get_in_does_not_swallow_other_errors():
    class Broken:
        def __getitem__(self, key):
            raise ValueError("broken")

    with pytest.raises(ValueError, match="broken"):
        get_in(["a"], Broken(), default=1)
