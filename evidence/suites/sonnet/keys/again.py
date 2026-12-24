import pickle

import pytest

import keys

KEY_FUNCS = [
    pytest.param(keys.hashkey, id="hashkey"),
    pytest.param(
        lambda *a, **kw: keys.methodkey(object(), *a, **kw), id="methodkey"
    ),
    pytest.param(keys.typedkey, id="typedkey"),
    pytest.param(
        lambda *a, **kw: keys.typedmethodkey(object(), *a, **kw),
        id="typedmethodkey",
    ),
]
UNTYPED = KEY_FUNCS[:2]
TYPED = KEY_FUNCS[2:]
MARK = (keys._HashedTuple,)


def test_public_api():
    assert set(keys.__all__) == {
        "hashkey",
        "methodkey",
        "typedkey",
        "typedmethodkey",
    }


@pytest.mark.parametrize("func", KEY_FUNCS)
@pytest.mark.parametrize(
    "args, kwargs",
    [
        ((), {}),
        ((1, "a"), {}),
        ((), {"x": 2}),
        ((1, "a"), {"x": 2, "y": None}),
    ],
)
def test_equal_calls_give_equal_hashable_keys(func, args, kwargs):
    first = func(*args, **kwargs)
    second = func(*args, **kwargs)
    assert first == second
    assert hash(first) == hash(second)
    assert type(first) is tuple


@pytest.mark.parametrize("func", KEY_FUNCS)
def test_keyword_order_is_irrelevant(func):
    assert func(a=1, b=2.0) == func(b=2.0, a=1)


@pytest.mark.parametrize("func", KEY_FUNCS)
@pytest.mark.parametrize(
    "left, right",
    [
        (((1, 2), {}), ((2, 1), {})),
        (((1,), {}), ((1, None), {})),
        (((), {"a": 1}), ((), {"a": 2})),
        (((), {"a": 1}), ((), {"b": 1})),
        (((1,), {}), ((), {"a": 1})),
        (((("a", 1),), {}), ((), {"a": 1})),
        ((("a", 1), {}), ((), {"a": 1})),
        ((((1, 2),), {}), ((1, 2), {})),
    ],
)
def test_different_calls_give_different_keys(func, left, right):
    assert func(*left[0], **left[1]) != func(*right[0], **right[1])


@pytest.mark.parametrize("func", KEY_FUNCS)
@pytest.mark.parametrize("args, kwargs", [(([],), {}), ((), {"a": {}})])
def test_unhashable_arguments_cannot_be_hashed(func, args, kwargs):
    with pytest.raises(TypeError):
        hash(func(*args, **kwargs))


@pytest.mark.parametrize("func", UNTYPED)
def test_untyped_key_layout(func):
    assert func() == ()
    assert func(1, 2) == (1, 2)
    assert func(1, b=3, a=2) == (1,) + MARK + (("a", 2), ("b", 3))


@pytest.mark.parametrize("func", KEY_FUNCS)
def test_keywords_are_sorted_by_name_not_value(func):
    key = func(b=1, a=2)
    assert key[:3] == MARK + (("a", 2), ("b", 1))


@pytest.mark.parametrize("func", KEY_FUNCS)
def test_keyword_values_need_not_be_orderable(func):
    key = func(b=None, a=1j)
    assert key[:3] == MARK + (("a", 1j), ("b", None))


@pytest.mark.parametrize("func", UNTYPED)
def test_untyped_keys_ignore_types(func):
    assert func(1, a=2) == func(1.0, a=2.0)


@pytest.mark.parametrize("func", TYPED)
def test_typed_key_layout(func):
    assert func() == ()
    assert func(1, "x") == (1, "x", int, str)
    assert func(1, b=2.0, a="s") == (
        (1,) + MARK + (("a", "s"), ("b", 2.0)) + (str, float, int)
    )


@pytest.mark.parametrize("func", TYPED)
@pytest.mark.parametrize("other", [1.0, True])
def test_typed_keys_distinguish_types(func, other):
    assert func(1) != func(other)
    assert func(a=1) != func(a=other)


@pytest.mark.parametrize("func", TYPED)
def test_typed_keys_use_real_type(func):
    class Proxy:
        @property
        def __class__(self):
            return int

    value = Proxy()
    assert func(value) == (value, Proxy)
    assert func(a=value) == MARK + (("a", value), Proxy)


@pytest.mark.parametrize(
    "method_func, plain_func",
    [
        (keys.methodkey, keys.hashkey),
        (keys.typedmethodkey, keys.typedkey),
    ],
)
def test_method_keys_ignore_self(method_func, plain_func):
    # An unhashable self shows that it takes no part in the key.
    assert method_func([], 1, a=2) == plain_func(1, a=2)
    assert method_func({}, 1, a=2) == method_func([], 1, a=2)


@pytest.mark.parametrize(
    "method_func", [keys.methodkey, keys.typedmethodkey]
)
def test_method_keys_accept_self_as_keyword_argument(method_func):
    key = method_func(object(), self=1)
    assert ("self", 1) in key
    assert key != method_func(object(), self=2)


@pytest.mark.parametrize(
    "method_func", [keys.methodkey, keys.typedmethodkey]
)
def test_method_keys_require_positional_self(method_func):
    with pytest.raises(TypeError):
        method_func()
    with pytest.raises(TypeError):
        method_func(self=1)


@pytest.mark.parametrize("func", KEY_FUNCS)
@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_pickle_round_trip(func, protocol):
    key = func(1, "a", b=2.5)
    loaded = pickle.loads(pickle.dumps(key, protocol))
    assert loaded == key
    assert hash(loaded) == hash(key)


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_legacy_pickled_keys_match_plain_tuples(protocol):
    legacy = keys._HashedTuple(keys.hashkey(1, a=2))
    loaded = pickle.loads(pickle.dumps(legacy, protocol))
    current = keys.hashkey(1, a=2)
    assert loaded == current
    assert hash(loaded) == hash(current)
    assert {current: "value"}[loaded] == "value"
