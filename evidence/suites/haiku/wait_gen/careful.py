"""Pytest suite for the wait_gen module."""

import types

import pytest

from wait_gen import constant, expo, fibo, runtime


def primed(gen):
    """Advance a freshly created generator past its initial bare yield."""
    next(gen)
    return gen


def take(gen, n):
    """Return the next n values from a generator."""
    return [next(gen) for _ in range(n)]


# ---------------------------------------------------------------------------
# Protocol: every generator yields None on its first next() call
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "factory",
    [
        lambda: expo(),
        lambda: fibo(),
        lambda: constant(),
        lambda: runtime(value=lambda x: x),
    ],
    ids=["expo", "fibo", "constant", "runtime"],
)
def test_first_next_is_bare_priming_yield(factory):
    gen = factory()
    assert isinstance(gen, types.GeneratorType)
    assert next(gen) is None


# ---------------------------------------------------------------------------
# expo
# ---------------------------------------------------------------------------

def test_expo_default_is_powers_of_two():
    gen = primed(expo())
    assert take(gen, 6) == [1, 2, 4, 8, 16, 32]


@pytest.mark.parametrize(
    "base, factor, expected",
    [
        (3, 1, [1, 3, 9, 27]),
        (2, 5, [5, 10, 20, 40]),
        (10, 0.5, [0.5, 5, 50, 500]),
        (0.5, 8, [8, 4, 2, 1]),
        (1, 7, [7, 7, 7, 7]),
        (0, 1, [1, 0, 0, 0]),
        (-2, 1, [1, -2, 4, -8]),
    ],
)
def test_expo_geometric_sequence(base, factor, expected):
    gen = primed(expo(base=base, factor=factor))
    assert take(gen, len(expected)) == pytest.approx(expected)


def test_expo_clamps_to_max_value_forever():
    gen = primed(expo(base=2, max_value=8))
    assert take(gen, 8) == [1, 2, 4, 8, 8, 8, 8, 8]


def test_expo_max_value_is_yielded_instead_of_overshoot():
    gen = primed(expo(base=2, max_value=10))
    assert take(gen, 7) == [1, 2, 4, 8, 10, 10, 10]


def test_expo_max_value_applies_after_factor():
    gen = primed(expo(base=2, factor=10, max_value=25))
    assert take(gen, 5) == [10, 20, 25, 25, 25]


def test_expo_max_value_below_first_term_yields_max_forever():
    gen = primed(expo(base=2, max_value=0.5))
    assert take(gen, 3) == [0.5, 0.5, 0.5]


def test_expo_max_value_zero_is_not_treated_as_unbounded():
    gen = primed(expo(base=2, max_value=0))
    assert take(gen, 3) == [0, 0, 0]


def test_expo_without_max_value_keeps_growing():
    gen = primed(expo(base=2))
    values = take(gen, 100)
    assert values[-1] == 2 ** 99
    assert all(b > a for a, b in zip(values, values[1:]))


# ---------------------------------------------------------------------------
# fibo
# ---------------------------------------------------------------------------

def test_fibo_default_sequence():
    gen = primed(fibo())
    assert take(gen, 10) == [1, 1, 2, 3, 5, 8, 13, 21, 34, 55]


def test_fibo_without_max_value_obeys_recurrence():
    gen = primed(fibo())
    values = take(gen, 80)
    for i in range(2, len(values)):
        assert values[i] == values[i - 1] + values[i - 2]


def test_fibo_clamps_to_max_value_forever():
    gen = primed(fibo(max_value=5))
    assert take(gen, 7) == [1, 1, 2, 3, 5, 5, 5]


def test_fibo_does_not_exceed_max_value_with_true_term():
    # The true sequence reaches 5 after 3, which exceeds max_value=4,
    # so 4 must be yielded instead of 5.
    gen = primed(fibo(max_value=4))
    assert take(gen, 7) == [1, 1, 2, 3, 4, 4, 4]


def test_fibo_max_value_one_yields_one_forever():
    gen = primed(fibo(max_value=1))
    assert take(gen, 3) == [1, 1, 1]


def test_fibo_max_value_zero_is_not_treated_as_unbounded():
    gen = primed(fibo(max_value=0))
    assert take(gen, 3) == [0, 0, 0]


# ---------------------------------------------------------------------------
# constant
# ---------------------------------------------------------------------------

def test_constant_default_repeats_one():
    gen = primed(constant())
    assert take(gen, 4) == [1, 1, 1, 1]


@pytest.mark.parametrize("value", [0, 3, -1, 2.5])
def test_constant_scalar_repeats_value(value):
    gen = primed(constant(value))
    assert take(gen, 5) == [value] * 5


def test_constant_iterable_yields_items_in_order():
    gen = primed(constant([0.5, 1.5, 2.5]))
    assert list(gen) == [0.5, 1.5, 2.5]


def test_constant_range_is_treated_as_iterable_not_scalar():
    gen = primed(constant(range(3)))
    assert list(gen) == [0, 1, 2]


def test_constant_iterable_does_not_repeat_when_exhausted():
    gen = primed(constant((1,)))
    assert next(gen) == 1
    with pytest.raises(StopIteration):
        next(gen)


def test_constant_empty_iterable_stops_immediately():
    gen = constant([])
    assert next(gen) is None
    with pytest.raises(StopIteration):
        next(gen)


# ---------------------------------------------------------------------------
# runtime
# ---------------------------------------------------------------------------

def test_runtime_requires_value_keyword():
    with pytest.raises(TypeError):
        runtime()


def test_runtime_value_is_keyword_only():
    with pytest.raises(TypeError):
        runtime(lambda x: x)


def test_runtime_first_next_does_not_call_value():
    calls = []

    def value(x):
        calls.append(x)
        return x

    gen = runtime(value=value)
    assert next(gen) is None
    assert calls == []


def test_runtime_maps_each_sent_value_through_callable():
    gen = primed(runtime(value=lambda r: r * 10))
    assert gen.send(1) == 10
    assert gen.send(2.5) == 25


def test_runtime_yields_callable_result_not_input():
    gen = primed(runtime(value=lambda r: "wait"))
    assert gen.send("anything") == "wait"


def test_runtime_passes_none_through_to_callable():
    seen = []

    def value(x):
        seen.append(x)
        return 0.0

    gen = primed(runtime(value=value))
    assert gen.send(None) == 0.0
    assert seen == [None]


def test_runtime_passes_exception_instances_unchanged():
    seen = []

    def value(x):
        seen.append(x)
        return 3.0

    exc = ValueError("boom")
    gen = primed(runtime(value=value))
    assert gen.send(exc) == 3.0
    assert len(seen) == 1
    assert seen[0] is exc


def test_runtime_calls_callable_exactly_once_per_send():
    calls = []

    def value(x):
        calls.append(x)
        return len(calls)

    gen = primed(runtime(value=value))
    results = [gen.send(i) for i in range(5)]
    assert results == [1, 2, 3, 4, 5]
    assert calls == [0, 1, 2, 3, 4]


def test_runtime_distinguishes_results_and_exceptions():
    def value(x):
        if isinstance(x, Exception):
            return 2.0
        return 0.5

    gen = primed(runtime(value=value))
    assert gen.send("ok") == 0.5
    assert gen.send(RuntimeError("fail")) == 2.0
    assert gen.send("ok") == 0.5
