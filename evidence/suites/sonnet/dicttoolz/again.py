import collections
from collections.abc import Mapping

import pytest

import dicttoolz
from dicttoolz import (
    assoc, assoc_in, dissoc, get_in, itemfilter, itemmap, keyfilter, keymap,
    merge, merge_with, update_in, valfilter, valmap,
)


def inc(x):
    return x + 1


def iseven(x):
    return x % 2 == 0


class ReadOnlyMapping(Mapping):
    def __init__(self, data):
        self._data = dict(data)

    def __getitem__(self, key):
        return self._data[key]

    def __iter__(self):
        return iter(self._data)

    def __len__(self):
        return len(self._data)


def defaultdict_factory():
    return collections.defaultdict(int)


FACTORIES = [dict, collections.OrderedDict, defaultdict_factory]


def test_all_exports():
    assert set(dicttoolz.__all__) == {
        "merge", "merge_with", "valmap", "keymap", "itemmap", "valfilter",
        "keyfilter", "itemfilter", "assoc", "dissoc", "assoc_in",
        "update_in", "get_in",
    }
    for name in dicttoolz.__all__:
        assert callable(getattr(dicttoolz, name))


@pytest.mark.parametrize("factory", FACTORIES)
@pytest.mark.parametrize(
    "call, expected",
    [
        (lambda f: merge({1: 2}, {3: 4}, factory=f), {1: 2, 3: 4}),
        (lambda f: merge_with(sum, {1: 2}, {1: 3}, factory=f), {1: 5}),
        (lambda f: valmap(inc, {1: 2}, factory=f), {1: 3}),
        (lambda f: keymap(inc, {1: 2}, factory=f), {2: 2}),
        (lambda f: itemmap(reversed, {1: 2}, factory=f), {2: 1}),
        (lambda f: valfilter(iseven, {1: 2, 3: 3}, factory=f), {1: 2}),
        (lambda f: keyfilter(iseven, {1: 2, 4: 3}, factory=f), {4: 3}),
        (lambda f: itemfilter(all, {1: 2, 0: 3}, factory=f), {1: 2}),
        (lambda f: assoc({1: 2}, 3, 4, factory=f), {1: 2, 3: 4}),
        (lambda f: dissoc({1: 2, 3: 4}, 3, factory=f), {1: 2}),
        (lambda f: assoc_in({}, [1, 2], 3, factory=f), {1: {2: 3}}),
        (lambda f: update_in({1: 2}, [1], inc, factory=f), {1: 3}),
    ],
)
def test_factory_controls_result_type(factory, call, expected):
    result = call(factory)
    assert type(result) is type(factory())
    assert result == expected


@pytest.mark.parametrize(
    "call",
    [
        lambda d: merge(d),
        lambda d: merge_with(sum, d),
        lambda d: valmap(inc, d),
        lambda d: keymap(inc, d),
        lambda d: itemmap(reversed, d),
        lambda d: valfilter(iseven, d),
        lambda d: keyfilter(iseven, d),
        lambda d: itemfilter(all, d),
        lambda d: assoc(d, 3, 4),
        lambda d: dissoc(d, 3),
        lambda d: assoc_in(d, [3], 4),
        lambda d: update_in(d, [1], inc),
    ],
)
def test_default_factory_is_dict(call):
    assert type(call(collections.OrderedDict({1: 2}))) is dict


@pytest.mark.parametrize("factory", FACTORIES)
@pytest.mark.parametrize(
    "d",
    [{}, {"a": {}}, {"a": {"b": {"c": 1}}}],
)
@pytest.mark.parametrize(
    "call",
    [
        lambda d, f: update_in(d, ["a", "b", "c"], inc, 0, factory=f),
        lambda d, f: assoc_in(d, ["a", "b", "c"], 1, factory=f),
    ],
)
def test_factory_used_at_every_level(factory, d, call):
    result = call(d, factory)
    expected_type = type(factory())
    assert type(result) is expected_type
    assert type(result["a"]) is expected_type
    assert type(result["a"]["b"]) is expected_type


@pytest.mark.parametrize(
    "call, name",
    [
        (lambda: merge({}, {}, bad=1), "merge"),
        (lambda: merge_with(sum, {}, {}, bad=1), "merge_with"),
        (lambda: dissoc({}, "a", bad=1), "dissoc"),
    ],
)
def test_unexpected_keyword_argument(call, name):
    with pytest.raises(TypeError) as info:
        call()
    assert str(info.value) == (
        "{}() got an unexpected keyword argument 'bad'".format(name)
    )


class TestMerge:
    def test_later_dicts_take_precedence(self):
        assert merge({1: 2, 3: 4}, {3: 3, 4: 4}) == {1: 2, 3: 3, 4: 4}

    def test_no_arguments(self):
        assert merge() == {}

    def test_single_dict_is_copied(self):
        d = {1: 2}
        result = merge(d)
        assert result == d
        assert result is not d

    def test_single_non_dict_mapping(self):
        assert merge(ReadOnlyMapping({1: 2})) == {1: 2}

    @pytest.mark.parametrize("wrap", [list, tuple, iter])
    def test_single_iterable_of_dicts(self, wrap):
        assert merge(wrap([{1: 1}, {2: 2}])) == {1: 1, 2: 2}

    def test_inputs_not_mutated(self):
        a, b = {1: 1}, {1: 2}
        merge(a, b)
        assert a == {1: 1}
        assert b == {1: 2}


class TestMergeWith:
    def test_combines_values(self):
        result = merge_with(sum, {1: 1, 2: 2}, {1: 10, 2: 20})
        assert result == {1: 11, 2: 22}

    def test_values_passed_as_ordered_list(self):
        result = merge_with(lambda v: v, {1: "a"}, {1: "b", 2: "c"})
        assert result == {1: ["a", "b"], 2: ["c"]}

    @pytest.mark.parametrize("wrap", [list, tuple, iter])
    def test_single_iterable_of_dicts(self, wrap):
        assert merge_with(sum, wrap([{1: 1}, {1: 2}])) == {1: 3}

    def test_single_mapping(self):
        assert merge_with(sum, ReadOnlyMapping({1: 2})) == {1: 2}

    def test_no_dicts(self):
        assert merge_with(sum) == {}


class TestMaps:
    def test_valmap(self):
        d = {"a": [1, 2], "b": [3]}
        assert valmap(sum, d) == {"a": 3, "b": 3}
        assert d == {"a": [1, 2], "b": [3]}

    def test_keymap(self):
        d = {"A": 1, "B": 2}
        assert keymap(str.lower, d) == {"a": 1, "b": 2}
        assert d == {"A": 1, "B": 2}

    def test_keymap_collision_keeps_last(self):
        assert keymap(str.lower, {"a": 1, "A": 2}) == {"a": 2}

    def test_itemmap(self):
        d = {"Alice": 10, "Bob": 20}
        assert itemmap(reversed, d) == {10: "Alice", 20: "Bob"}
        assert d == {"Alice": 10, "Bob": 20}

    @pytest.mark.parametrize("func", [valmap, keymap, itemmap])
    def test_empty(self, func):
        assert func(inc, {}) == {}


class TestFilters:
    d = {1: 2, 2: 3, 3: 4, 4: 5}

    def test_valfilter(self):
        assert valfilter(iseven, self.d) == {1: 2, 3: 4}

    def test_keyfilter(self):
        assert keyfilter(iseven, self.d) == {2: 3, 4: 5}

    def test_itemfilter(self):
        result = itemfilter(lambda kv: iseven(kv[0]) and kv[1] < 4, self.d)
        assert result == {2: 3}

    @pytest.mark.parametrize("func", [valfilter, keyfilter, itemfilter])
    def test_all_or_nothing(self, func):
        d = {1: 2}
        kept = func(lambda _: True, d)
        assert kept == d
        assert kept is not d
        assert func(lambda _: False, d) == {}
        assert d == {1: 2}


class TestAssoc:
    @pytest.mark.parametrize(
        "key, expected",
        [("x", {"x": 9}), ("y", {"x": 1, "y": 9})],
    )
    def test_assoc(self, key, expected):
        d = {"x": 1}
        assert assoc(d, key, 9) == expected
        assert d == {"x": 1}


class TestDissoc:
    # Few removals relative to size copies then deletes; otherwise rebuilds.
    @pytest.mark.parametrize(
        "keys",
        [(), (0,), (99,), (0, 0), (0, 1, 2, 3, 4),
         tuple(range(8)), tuple(range(10)), tuple(range(20))],
    )
    def test_both_strategies(self, keys):
        d = {i: str(i) for i in range(10)}
        original = dict(d)
        result = dissoc(d, *keys)
        assert result == {k: v for k, v in original.items() if k not in keys}
        assert result is not d
        assert d == original

    @pytest.mark.parametrize("keys", [(), (0,), (0, 1, 2, 3, 4)])
    def test_few_removals_preserve_order(self, keys):
        d = {i: str(i) for i in reversed(range(10))}
        result = dissoc(d, *keys)
        assert list(result) == [k for k in d if k not in keys]

    def test_empty_dict(self):
        assert dissoc({}, "a") == {}


class TestUpdateIn:
    def test_top_level(self):
        d = {"a": 0}
        assert update_in(d, ["a"], inc) == {"a": 1}
        assert d == {"a": 0}

    def test_nested_does_not_mutate_and_shares_siblings(self):
        sibling = {"z": 1}
        d = {"a": {"b": {"c": 1}}, "s": sibling}
        result = update_in(d, ("a", "b", "c"), inc)
        assert result == {"a": {"b": {"c": 2}}, "s": {"z": 1}}
        assert d == {"a": {"b": {"c": 1}}, "s": {"z": 1}}
        assert result["s"] is sibling
        assert result["a"] is not d["a"]
        assert result["a"]["b"] is not d["a"]["b"]

    def test_missing_path_uses_default(self):
        assert update_in({}, [1, 2, 3], str, default="bar") == {
            1: {2: {3: "bar"}}
        }

    def test_default_is_none(self):
        assert update_in({}, ["a"], lambda x: x) == {"a": None}

    @pytest.mark.parametrize("keys", [["a"], ["a", "b"]])
    def test_missing_key_in_defaultdict_uses_default(self, keys):
        d = collections.defaultdict(int)
        result = update_in(d, keys, inc, 10)
        assert get_in(keys, result) == 11
        assert d == {}

    def test_partially_missing_path(self):
        d = {"a": {"x": 1}}
        result = update_in(d, ["a", "b", "c"], inc, 0)
        assert result == {"a": {"x": 1, "b": {"c": 1}}}
        assert d == {"a": {"x": 1}}

    def test_missing_branch_ignores_same_named_outer_keys(self):
        d = {"b": 100}
        result = update_in(d, ["a", "b"], inc, 0)
        assert result == {"b": 100, "a": {"b": 1}}

    def test_keys_from_iterator(self):
        assert update_in({}, iter(["a", "b"]), inc, 0) == {"a": {"b": 1}}

    def test_empty_keys_raises(self):
        with pytest.raises(StopIteration):
            update_in({}, [], inc)


class TestAssocIn:
    def test_replaces_nested_value(self):
        d = {"a": {"b": 1, "c": 2}}
        assert assoc_in(d, ["a", "b"], 5) == {"a": {"b": 5, "c": 2}}
        assert d == {"a": {"b": 1, "c": 2}}

    def test_creates_path(self):
        assert assoc_in({}, ["a", "b"], 5) == {"a": {"b": 5}}


class TestGetIn:
    data = {"name": "Alice", "items": ["Apple", "Orange"], "none": None}

    @pytest.mark.parametrize(
        "keys, expected",
        [(["name"], "Alice"), (["items", 1], "Orange"), (["none"], None)],
    )
    def test_found(self, keys, expected):
        assert get_in(keys, self.data, default="fallback") == expected

    def test_empty_keys_returns_collection(self):
        assert get_in([], self.data) is self.data

    @pytest.mark.parametrize(
        "keys, error",
        [
            (["missing"], KeyError),
            (["items", 10], IndexError),
            (["items", "apple"], TypeError),
            (["none", 0], TypeError),
        ],
    )
    def test_not_found(self, keys, error):
        assert get_in(keys, self.data) is None
        assert get_in(keys, self.data, 0) == 0
        with pytest.raises(error):
            get_in(keys, self.data, no_default=True)

    def test_other_errors_propagate(self):
        class Broken:
            def __getitem__(self, key):
                raise ValueError("broken")

        with pytest.raises(ValueError):
            get_in(["a"], Broken(), default=0)
