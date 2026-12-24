import pickle

import pytest

import keys

MARK = keys._HashedTuple


def _call_hashkey(*args, **kwargs):
    return keys.hashkey(*args, **kwargs)


def _call_methodkey(*args, **kwargs):
    return keys.methodkey(object(), *args, **kwargs)


def _call_typedkey(*args, **kwargs):
    return keys.typedkey(*args, **kwargs)


def _call_typedmethodkey(*args, **kwargs):
    return keys.typedmethodkey(object(), *args, **kwargs)


UNTYPED = [
    pytest.param(_call_hashkey, id="hashkey"),
    pytest.param(_call_methodkey, id="methodkey"),
]
TYPED = [
    pytest.param(_call_typedkey, id="typedkey"),
    pytest.param(_call_typedmethodkey, id="typedmethodkey"),
]
ALL = UNTYPED + TYPED


def test_public_names():
    assert sorted(keys.__all__) == [
        "hashkey",
        "methodkey",
        "typedkey",
        "typedmethodkey",
    ]


def test_separator_definition():
    assert issubclass(keys._HashedTuple, tuple)
    assert keys._kwmark == (MARK,)


@pytest.mark.parametrize("func", UNTYPED)
@pytest.mark.parametrize(
    "args",
    [(), (1,), (3, 1, 2), (None, "a", (1, 2)), (1, 1)],
)
def test_untyped_positional(func, args):
    key = func(*args)
    assert type(key) is tuple
    assert key == args
    assert hash(key) == hash(args)


@pytest.mark.parametrize("func", UNTYPED)
def test_untyped_exact_layout_with_kwargs(func):
    key = func(2, 1, c=3, a=5, b=4)
    assert type(key) is tuple
    assert key == (2, 1, MARK, ("a", 5), ("b", 4), ("c", 3))


@pytest.mark.parametrize("func", UNTYPED)
def test_untyped_kwargs_only(func):
    assert func(a=1) == (MARK, ("a", 1))


@pytest.mark.parametrize("func", TYPED)
def test_typed_empty(func):
    key = func()
    assert type(key) is tuple
    assert key == ()


@pytest.mark.parametrize("func", TYPED)
def test_typed_positional(func):
    key = func(2, "x", 1.5, None)
    assert type(key) is tuple
    assert key == (2, "x", 1.5, None, int, str, float, type(None))


@pytest.mark.parametrize("func", TYPED)
def test_typed_exact_layout_with_kwargs(func):
    key = func(2, "x", c=3.0, a=b"y", b=True)
    assert type(key) is tuple
    assert key == (
        2,
        "x",
        MARK,
        ("a", b"y"),
        ("b", True),
        ("c", 3.0),
        bytes,
        bool,
        float,
        int,
        str,
    )


@pytest.mark.parametrize("func", TYPED)
def test_typed_kwargs_only(func):
    assert func(a=1) == (MARK, ("a", 1), int)


@pytest.mark.parametrize("func", ALL)
def test_kwarg_order_is_irrelevant(func):
    first = func(a=1, b="2")
    second = func(b="2", a=1)
    assert first == second
    assert hash(first) == hash(second)


@pytest.mark.parametrize("func", ALL)
def test_distinct_calls_give_distinct_keys(func):
    calls = [
        func(),
        func(1),
        func(2),
        func(1, 2),
        func(2, 1),
        func((1, 2)),
        func(a=1),
        func(b=1),
        func(a=2),
        func(1, a=1),
        func("a", 1),
        func(("a", 1)),
        func(a=1, b=2),
        func(a=2, b=1),
    ]
    assert len(set(calls)) == len(calls)


@pytest.mark.parametrize("func", UNTYPED)
def test_untyped_ignores_types(func):
    assert func(1) == func(1.0) == func(True)
    assert func(a=1) == func(a=1.0) == func(a=True)


@pytest.mark.parametrize("func", TYPED)
def test_typed_distinguishes_types(func):
    assert len({func(1), func(1.0), func(True)}) == 3
    assert len({func(a=1), func(a=1.0), func(a=True)}) == 3
    assert func(1, 1.0) != func(1.0, 1)
    assert func(a=1, b=1.0) != func(a=1.0, b=1)


@pytest.mark.parametrize("func", ALL)
def test_self_is_allowed_as_keyword(func):
    key = func(self=1)
    assert key[:2] == (MARK, ("self", 1))


@pytest.mark.parametrize("func", [keys.methodkey, keys.typedmethodkey])
def test_method_keys_ignore_instance(func):
    # an unhashable instance must not end up in the key
    assert func([], 1, a=2) == func({}, 1, a=2)
    hash(func([], 1, a=2))


@pytest.mark.parametrize("func", [keys.methodkey, keys.typedmethodkey])
def test_method_keys_require_positional_self(func):
    with pytest.raises(TypeError):
        func()
    with pytest.raises(TypeError):
        func(self=1)


@pytest.mark.parametrize("func", ALL)
def test_unhashable_argument_gives_unhashable_key(func):
    with pytest.raises(TypeError):
        hash(func([]))
    with pytest.raises(TypeError):
        hash(func(a=[]))


@pytest.mark.parametrize("func", ALL)
@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_key_pickle_roundtrip(func, protocol):
    key = func(1, "x", a=2.0)
    loaded = pickle.loads(pickle.dumps(key, protocol))
    assert type(loaded) is tuple
    assert loaded == key
    assert hash(loaded) == hash(key)
    assert loaded[2] is MARK


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_legacy_key_pickle_compares_equal_to_new_key(protocol):
    legacy = keys._HashedTuple((1, MARK, ("a", 2)))
    loaded = pickle.loads(pickle.dumps(legacy, protocol))
    new = keys.hashkey(1, a=2)
    assert type(loaded) is keys._HashedTuple
    assert loaded == new
    assert hash(loaded) == hash(new)
    assert {new: "value"}[loaded] == "value"
