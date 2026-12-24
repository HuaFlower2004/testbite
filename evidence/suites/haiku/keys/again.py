import pickle

import pytest

import keys
from keys import hashkey, methodkey, typedkey, typedmethodkey


KWMARK = keys._kwmark


class _Obj:
    """Stand-in for a bound instance."""


class _Spoof:
    """Object that lies about its class via __class__."""

    @property
    def __class__(self):
        return int


# Argument combinations shared by the cross-function consistency tests.
CASES = [
    ((), {}),
    ((1,), {}),
    ((1, "a"), {}),
    ((None,), {}),
    ((), {"a": 1}),
    ((), {"a": None}),
    ((1, 2), {"b": "x", "a": 1.0}),
    ((None,), {"k": None}),
    (("a", 1), {"z": [1], "y": {"d": 2}}),
]


class TestModuleSurface:
    def test_all_lists_public_functions(self):
        assert set(keys.__all__) == {
            "hashkey",
            "methodkey",
            "typedkey",
            "typedmethodkey",
        }

    @pytest.mark.parametrize("name", keys.__all__)
    def test_all_names_exist(self, name):
        assert callable(getattr(keys, name))

    def test_star_import_exports_only_all(self):
        namespace = {}
        exec("from keys import *", namespace)
        exported = set(namespace) - {"__builtins__"}
        assert exported == set(keys.__all__)

    def test_kwmark_is_tuple_containing_hashedtuple_class(self):
        assert KWMARK == (keys._HashedTuple,)
        assert KWMARK[0] is keys._HashedTuple

    def test_kwmark_is_exactly_one_element(self):
        assert len(KWMARK) == 1


class TestHashedTupleCompatibility:
    def test_is_tuple_subclass(self):
        assert issubclass(keys._HashedTuple, tuple)

    def test_equal_to_plain_tuple_with_same_contents(self):
        assert keys._HashedTuple((1, 2)) == (1, 2)
        assert (1, 2) == keys._HashedTuple((1, 2))

    def test_hash_matches_plain_tuple(self):
        assert hash(keys._HashedTuple((1, "a"))) == hash((1, "a"))

    def test_pickled_hashedtuple_loads_as_equal_key(self):
        # Keys pickled by earlier versions were _HashedTuple instances.
        old_key = keys._HashedTuple((1, 2))
        loaded = pickle.loads(pickle.dumps(old_key))
        assert loaded == hashkey(1, 2)
        assert hash(loaded) == hash(hashkey(1, 2))

    def test_kwmark_identity_survives_pickling(self):
        loaded = pickle.loads(pickle.dumps(KWMARK))
        assert loaded[0] is keys._HashedTuple


class TestHashkey:
    def test_no_arguments_returns_empty_tuple(self):
        assert hashkey() == ()

    def test_positional_only_returns_args_tuple(self):
        assert hashkey(1, "a", None) == (1, "a", None)

    def test_returns_plain_tuple_not_subclass(self):
        assert type(hashkey(1, 2)) is tuple
        assert type(hashkey(a=1)) is tuple
        assert type(hashkey()) is tuple

    def test_kwargs_appended_after_marker(self):
        assert hashkey(1, a=2) == (1, *KWMARK, ("a", 2))

    def test_kwargs_sorted_by_name(self):
        assert hashkey(b=2, a=1) == (*KWMARK, ("a", 1), ("b", 2))

    def test_kwargs_sorted_by_name_not_by_value(self):
        # Sorting by value would put ("b", 1) first.
        assert hashkey(a=2, b=1) == (*KWMARK, ("a", 2), ("b", 1))

    def test_kwargs_order_does_not_matter(self):
        assert hashkey(x=1, y=2, z=3) == hashkey(z=3, y=2, x=1)

    def test_kwargs_only_no_positional(self):
        assert hashkey(a=1) == (*KWMARK, ("a", 1))

    def test_positional_order_preserved(self):
        assert hashkey(1, 2, 3) == (1, 2, 3)
        assert hashkey(3, 2, 1) == (3, 2, 1)

    def test_same_args_same_key(self):
        assert hashkey(1, 2, k="v") == hashkey(1, 2, k="v")

    def test_different_args_different_key(self):
        assert hashkey(1, 2) != hashkey(2, 1)

    def test_positional_and_keyword_not_confused(self):
        assert hashkey(1, a=2) != hashkey(1, 2)
        assert hashkey(a=2) != hashkey(("a", 2))

    def test_value_change_changes_key(self):
        assert hashkey(a=1) != hashkey(a=2)

    def test_equal_numeric_values_collide_untyped(self):
        # Untyped keys treat 1, 1.0 and True as equal (they are == and same hash).
        assert hashkey(1) == hashkey(1.0) == hashkey(True)

    def test_equal_numeric_kwarg_values_collide_untyped(self):
        assert hashkey(a=1) == hashkey(a=1.0) == hashkey(a=True)

    def test_key_is_hashable_with_hashable_args(self):
        cache = {}
        cache[hashkey(1, "x", flag=True)] = "value"
        assert cache[hashkey(1, "x", flag=True)] == "value"

    def test_unhashable_args_are_returned_unchanged(self):
        # hashkey does not hash its inputs; it only builds a tuple.
        assert hashkey([1, 2]) == ([1, 2],)

    def test_unhashable_kwarg_values_are_allowed(self):
        assert hashkey(a=[1, 2]) == (*KWMARK, ("a", [1, 2]))

    def test_kwargs_branch_has_exactly_one_marker(self):
        key = hashkey(1, 2, a=3, b=4)
        assert sum(1 for x in key if x is keys._HashedTuple) == 1

    def test_no_marker_without_kwargs(self):
        key = hashkey(1, 2)
        assert not any(x is keys._HashedTuple for x in key)


class TestMethodkey:
    def test_self_is_ignored(self):
        assert methodkey(_Obj()) == ()
        assert methodkey(_Obj(), 1, 2) == (1, 2)

    def test_different_instances_produce_same_key(self):
        a, b = _Obj(), _Obj()
        assert methodkey(a, 1, x=2) == methodkey(b, 1, x=2)

    def test_unhashable_self_is_ignored(self):
        assert methodkey([], 1) == (1,)

    def test_matches_hashkey_for_remaining_arguments(self):
        obj = _Obj()
        assert methodkey(obj, 1, 2, k=3) == hashkey(1, 2, k=3)

    def test_kwargs_sorted_and_marked(self):
        assert methodkey(_Obj(), b=2, a=1) == (*KWMARK, ("a", 1), ("b", 2))

    def test_kwargs_sorted_by_name_not_by_value(self):
        assert methodkey(_Obj(), a=2, b=1) == (*KWMARK, ("a", 2), ("b", 1))

    def test_kwargs_only_with_self(self):
        assert methodkey(_Obj(), a=1) == (*KWMARK, ("a", 1))

    def test_positional_order_preserved(self):
        assert methodkey(_Obj(), 3, 2, 1) == (3, 2, 1)

    def test_keyword_named_self_is_treated_as_kwarg(self):
        # self is positional-only, so a keyword named "self" is an ordinary kwarg.
        assert methodkey(_Obj(), self=5) == (*KWMARK, ("self", 5))

    def test_missing_self_raises(self):
        with pytest.raises(TypeError):
            methodkey(self=1)

    def test_returns_plain_tuple(self):
        assert type(methodkey(_Obj(), 1)) is tuple


class TestTypedkey:
    def test_no_arguments_returns_empty_tuple(self):
        assert typedkey() == ()

    def test_positional_args_followed_by_their_types(self):
        assert typedkey(1, "a") == (1, "a", int, str)

    def test_same_type_positional_args_repeat_type(self):
        assert typedkey(1, 2) == (1, 2, int, int)

    def test_none_argument_type_is_nonetype(self):
        assert typedkey(None) == (None, type(None))

    def test_types_distinguish_equal_values(self):
        assert typedkey(1) != typedkey(1.0)
        assert typedkey(1) != typedkey(True)
        assert typedkey(1.0) != typedkey(True)

    def test_type_is_real_type_not_dunder_class(self):
        spoof = _Spoof()
        key = typedkey(spoof)
        assert key[-1] is _Spoof
        assert key[0] is spoof

    def test_untyped_collides_where_typed_does_not(self):
        assert hashkey(1) == hashkey(1.0)
        assert typedkey(1) != typedkey(1.0)

    def test_kwargs_layout(self):
        assert typedkey(1, a=2) == (1, *KWMARK, ("a", 2), int, int)

    def test_kwargs_sorted_before_value_types(self):
        key = typedkey(b="x", a=1)
        assert key == (*KWMARK, ("a", 1), ("b", "x"), int, str)

    def test_kwargs_order_does_not_matter(self):
        assert typedkey(x=1, y="s") == typedkey(y="s", x=1)

    def test_kwarg_value_type_matters(self):
        assert typedkey(a=1) != typedkey(a=1.0)

    def test_kwargs_only_layout(self):
        assert typedkey(a=1) == (*KWMARK, ("a", 1), int)

    def test_mixed_args_and_kwargs_types(self):
        key = typedkey(1, "s", k=2.0)
        assert key == (1, "s", *KWMARK, ("k", 2.0), float, int, str)

    def test_positional_type_differs_from_kwarg_type_position(self):
        # Same value, but one is positional and one is keyword: keys must differ.
        assert typedkey(1) != typedkey(a=1)

    def test_key_is_hashable_for_hashable_args(self):
        cache = {}
        cache[typedkey(1, k="v")] = "ok"
        assert cache[typedkey(1, k="v")] == "ok"

    def test_pickle_round_trip_preserves_key(self):
        key = typedkey(1, "s", k=2.0)
        assert pickle.loads(pickle.dumps(key)) == key

    def test_returns_plain_tuple(self):
        assert type(typedkey(1, a=2)) is tuple


class TestTypedmethodkey:
    def test_no_arguments_returns_empty_tuple(self):
        assert typedmethodkey(_Obj()) == ()

    def test_self_is_ignored(self):
        assert typedmethodkey(_Obj(), 1) == typedmethodkey(_Obj(), 1)
        assert typedmethodkey(_Obj(), 1) == (1, int)

    def test_self_type_not_included(self):
        assert typedmethodkey(_Obj(), 1, "a") == (1, "a", int, str)

    def test_unhashable_self_is_ignored(self):
        assert typedmethodkey([], 1) == (1, int)

    def test_types_distinguish_equal_values(self):
        obj = _Obj()
        assert typedmethodkey(obj, 1) != typedmethodkey(obj, 1.0)
        assert typedmethodkey(obj, 1) != typedmethodkey(obj, True)

    def test_kwargs_layout_matches_typedkey(self):
        obj = _Obj()
        assert typedmethodkey(obj, 1, a=2) == typedkey(1, a=2)

    def test_kwargs_only_matches_typedkey(self):
        assert typedmethodkey(_Obj(), a=1) == typedkey(a=1) == (*KWMARK, ("a", 1), int)

    def test_kwargs_sorted_and_typed(self):
        key = typedmethodkey(_Obj(), b="x", a=1)
        assert key == (*KWMARK, ("a", 1), ("b", "x"), int, str)

    def test_kwargs_sorted_by_name_not_by_value(self):
        key = typedmethodkey(_Obj(), a="z", b=1)
        assert key == (*KWMARK, ("a", "z"), ("b", 1), str, int)

    def test_keyword_named_self_is_treated_as_kwarg(self):
        assert typedmethodkey(_Obj(), self=5) == (*KWMARK, ("self", 5), int)

    def test_missing_self_raises(self):
        with pytest.raises(TypeError):
            typedmethodkey(self=1)

    def test_returns_plain_tuple(self):
        assert type(typedmethodkey(_Obj(), 1)) is tuple


class TestCrossFunctionConsistency:
    @pytest.mark.parametrize("args, kwargs", CASES)
    def test_methodkey_matches_hashkey(self, args, kwargs):
        assert methodkey(_Obj(), *args, **kwargs) == hashkey(*args, **kwargs)

    @pytest.mark.parametrize("args, kwargs", CASES)
    def test_typedmethodkey_matches_typedkey(self, args, kwargs):
        assert typedmethodkey(_Obj(), *args, **kwargs) == typedkey(*args, **kwargs)

    @pytest.mark.parametrize("args, kwargs", CASES)
    def test_typed_key_length_layout(self, args, kwargs):
        key = typedkey(*args, **kwargs)
        expected = 2 * len(args)
        if kwargs:
            expected += 1 + 2 * len(kwargs)
        assert len(key) == expected

    @pytest.mark.parametrize("args, kwargs", CASES)
    def test_typed_key_marker_count(self, args, kwargs):
        key = typedkey(*args, **kwargs)
        count = sum(1 for x in key if x is keys._HashedTuple)
        assert count == (1 if kwargs else 0)

    @pytest.mark.parametrize("args, kwargs", CASES)
    def test_keys_are_pickle_stable(self, args, kwargs):
        for key in (
            hashkey(*args, **kwargs),
            typedkey(*args, **kwargs),
        ):
            assert pickle.loads(pickle.dumps(key)) == key
