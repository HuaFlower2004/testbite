"""Pytest suite for the ``keys`` module (memoization cache key functions)."""

import pickle

import pytest

import keys


class _Owner:
    """Stand-in for a method's ``self`` argument."""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def test_all_exports_exact_public_api():
    assert set(keys.__all__) == {
        "hashkey",
        "methodkey",
        "typedkey",
        "typedmethodkey",
    }


@pytest.mark.parametrize("name", keys.__all__)
def test_exported_names_are_callable(name):
    assert callable(getattr(keys, name))


# ---------------------------------------------------------------------------
# Kwargs sentinel and legacy class
# ---------------------------------------------------------------------------

def test_kwmark_is_one_element_tuple_holding_hashedtuple_class():
    assert keys._kwmark == (keys._HashedTuple,)
    assert keys._kwmark[0] is keys._HashedTuple


def test_hashedtuple_equals_and_hashes_like_plain_tuple():
    legacy = keys._HashedTuple((1, "a", None))
    assert legacy == (1, "a", None)
    assert (1, "a", None) == legacy
    assert hash(legacy) == hash((1, "a", None))
    assert {(1, "a", None): "v"}[legacy] == "v"


# ---------------------------------------------------------------------------
# hashkey
# ---------------------------------------------------------------------------

def test_hashkey_no_arguments_returns_empty_tuple():
    assert hashkey_result() == ()


def hashkey_result():
    return keys.hashkey()


def test_hashkey_positional_returns_plain_tuple_of_args():
    key = keys.hashkey(1, "two", 3.0)
    assert key == (1, "two", 3.0)
    assert type(key) is tuple


def test_hashkey_positional_order_matters():
    assert keys.hashkey(1, 2) != keys.hashkey(2, 1)


def test_hashkey_kwargs_structure_is_args_sentinel_sorted_items():
    key = keys.hashkey(1, b=2, a=3)
    assert key == (1,) + keys._kwmark + (("a", 3), ("b", 2))


def test_hashkey_kwargs_only_structure():
    assert keys.hashkey(a=1) == keys._kwmark + (("a", 1),)


def test_hashkey_kwargs_order_independent():
    assert keys.hashkey(a=1, b=2, c=3) == keys.hashkey(c=3, b=2, a=1)


def test_hashkey_kwarg_value_change_changes_key():
    assert keys.hashkey(a=1) != keys.hashkey(a=2)


def test_hashkey_kwarg_name_change_changes_key():
    assert keys.hashkey(a=1) != keys.hashkey(b=1)


def test_hashkey_positional_and_keyword_forms_differ():
    assert keys.hashkey(1) != keys.hashkey(a=1)
    assert keys.hashkey(1, a=1) != keys.hashkey(1)


def test_hashkey_positional_tuple_cannot_imitate_kwargs():
    # A user passing the kwarg items as a literal tuple must not collide
    # with the real keyword form.
    assert keys.hashkey(1, (("a", 1),)) != keys.hashkey(1, a=1)


def test_hashkey_untyped_equality_follows_python_equality():
    # Untyped keys: values that compare equal produce equal keys.
    assert keys.hashkey(1) == keys.hashkey(True)
    assert keys.hashkey(1) == keys.hashkey(1.0)


def test_hashkey_keyword_named_self_is_treated_as_kwarg():
    assert keys.hashkey(self=7) == keys._kwmark + (("self", 7),)


def test_hashkey_keys_usable_in_dict_and_hashable():
    cache = {}
    cache[keys.hashkey(1, a=2)] = "result"
    assert cache[keys.hashkey(1, a=2)] == "result"
    assert hash(keys.hashkey(1, a=2)) == hash(keys.hashkey(1, a=2))


def test_hashkey_unhashable_kwarg_value_is_not_hashable():
    with pytest.raises(TypeError):
        hash(keys.hashkey(a=[1, 2]))


# ---------------------------------------------------------------------------
# methodkey
# ---------------------------------------------------------------------------

def test_methodkey_only_self_returns_empty_tuple():
    assert keys.methodkey(_Owner()) == ()


def test_methodkey_ignores_self_positional_args():
    assert keys.methodkey(_Owner(), 1, 2) == (1, 2)


def test_methodkey_different_self_objects_give_same_key():
    assert keys.methodkey(_Owner(), 1, a=2) == keys.methodkey(_Owner(), 1, a=2)


def test_methodkey_matches_hashkey_for_same_non_self_args():
    assert keys.methodkey(_Owner(), 1, a=2, b=3) == keys.hashkey(1, a=2, b=3)
    assert keys.methodkey(_Owner(), 1, 2) == keys.hashkey(1, 2)


def test_methodkey_kwargs_order_independent():
    obj = _Owner()
    assert keys.methodkey(obj, a=1, b=2) == keys.methodkey(obj, b=2, a=1)


def test_methodkey_self_passed_as_keyword_is_kwarg_not_receiver():
    # ``self`` is positional-only, so a keyword named ``self`` lands in kwargs.
    assert keys.methodkey(_Owner(), self=5) == keys._kwmark + (("self", 5),)


def test_methodkey_requires_self_argument():
    with pytest.raises(TypeError):
        keys.methodkey()


# ---------------------------------------------------------------------------
# typedkey
# ---------------------------------------------------------------------------

def test_typedkey_no_arguments_returns_empty_tuple():
    assert keys.typedkey() == ()


def test_typedkey_positional_appends_arg_types():
    assert keys.typedkey(1, "x") == (1, "x", int, str)


def test_typedkey_distinguishes_int_from_float():
    assert keys.typedkey(1) != keys.typedkey(1.0)


def test_typedkey_distinguishes_int_from_bool():
    # 1 == True, but int and bool are different types.
    assert keys.typedkey(1) != keys.typedkey(True)


def test_typedkey_distinguishes_str_from_bytes():
    assert keys.typedkey("a") != keys.typedkey(b"a")


def test_typedkey_kwargs_structure_includes_kwarg_value_types():
    assert keys.typedkey(a=1) == keys._kwmark + (("a", 1), int)


def test_typedkey_mixed_args_and_kwargs_exact_structure():
    key = keys.typedkey(1, a="x", b=2)
    assert key == (1, keys._kwmark[0], ("a", "x"), ("b", 2), str, int, int)


def test_typedkey_kwarg_types_follow_sorted_name_order():
    assert keys.typedkey(b=2, a="x") == keys.typedkey(a="x", b=2)
    key = keys.typedkey(b=2, a="x")
    assert key[-2:] == (str, int)


def test_typedkey_kwarg_type_distinguishes_values():
    assert keys.typedkey(a=1) != keys.typedkey(a=1.0)
    assert keys.typedkey(a=1) != keys.typedkey(a=True)


def test_typedkey_differs_from_hashkey_for_same_inputs():
    assert keys.typedkey(1, a=2) != keys.hashkey(1, a=2)
    assert keys.typedkey(1) != keys.hashkey(1)


def test_typedkey_kwargs_order_independent():
    assert keys.typedkey(a=1, b=2.0) == keys.typedkey(b=2.0, a=1)


def test_typedkey_keys_hashable_and_usable_in_dict():
    cache = {keys.typedkey(1, a=2): "int"}
    cache[keys.typedkey(1.0, a=2)] = "float"
    assert cache[keys.typedkey(1, a=2)] == "int"
    assert cache[keys.typedkey(1.0, a=2)] == "float"


# ---------------------------------------------------------------------------
# typedmethodkey
# ---------------------------------------------------------------------------

def test_typedmethodkey_only_self_returns_empty_tuple():
    assert keys.typedmethodkey(_Owner()) == ()


def test_typedmethodkey_ignores_self_and_appends_arg_types():
    assert keys.typedmethodkey(_Owner(), 1, "x") == (1, "x", int, str)


def test_typedmethodkey_matches_typedkey_for_non_self_args():
    obj = _Owner()
    assert keys.typedmethodkey(obj, 1, a=2) == keys.typedkey(1, a=2)
    assert keys.typedmethodkey(obj, 1.0, b="s", a=2) == keys.typedkey(
        1.0, b="s", a=2
    )


def test_typedmethodkey_types_still_distinguished():
    obj = _Owner()
    assert keys.typedmethodkey(obj, 1) != keys.typedmethodkey(obj, 1.0)
    assert keys.typedmethodkey(obj, 1) != keys.typedmethodkey(obj, True)


def test_typedmethodkey_self_passed_as_keyword_is_kwarg():
    assert keys.typedmethodkey(_Owner(), self=5) == keys._kwmark + (
        ("self", 5),
        int,
    )


def test_typedmethodkey_requires_self_argument():
    with pytest.raises(TypeError):
        keys.typedmethodkey()


# ---------------------------------------------------------------------------
# Pickling (keys may be persisted by disk caches)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "make_key",
    [
        lambda: keys.hashkey(),
        lambda: keys.hashkey(1, "a"),
        lambda: keys.hashkey(1, a=2, b="c"),
        lambda: keys.typedkey(1, a=2.0),
        lambda: keys.typedkey("x", b=None),
    ],
)
def test_keys_survive_pickle_round_trip(make_key):
    key = make_key()
    restored = pickle.loads(pickle.dumps(key))
    assert restored == key
    assert hash(restored) == hash(key)


def test_pickled_kwmark_identity_is_preserved():
    key = keys.hashkey(1, a=2)
    restored = pickle.loads(pickle.dumps(key))
    index = len(key) - len(keys._kwmark) - 1
    assert restored[index] is keys._kwmark[0]
