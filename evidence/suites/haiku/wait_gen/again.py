import itertools
import types

import pytest

from wait_gen import constant, expo, fibo, runtime


def primed(gen):
    """Advance a freshly created generator past its initial priming yield."""
    assert next(gen) is None
    return gen


def take(gen, n):
    """Return the next n values from a generator."""
    return list(itertools.islice(gen, n))


# ---------------------------------------------------------------------------
# expo
# ---------------------------------------------------------------------------

def test_expo_returns_generator():
    assert isinstance(expo(), types.GeneratorType)


def test_expo_first_next_is_priming_none():
    assert next(expo()) is None


def test_expo_defaults_to_base_two_factor_one():
    assert take(primed(expo()), 5) == [1, 2, 4, 8, 16]


def test_expo_default_base_is_not_applied_when_base_given():
    assert take(primed(expo(base=3)), 4) == [1, 3, 9, 27]


def test_expo_default_factor_is_not_applied_when_factor_given():
    assert take(primed(expo(factor=2)), 4) == [2, 4, 8, 16]


@pytest.mark.parametrize(
    "base, factor, expected",
    [
        (2, 1, [1, 2, 4, 8, 16]),
        (3, 1, [1, 3, 9, 27, 81]),
        (2, 3, [3, 6, 12, 24, 48]),
        (0.5, 8, [8, 4, 2, 1, 0.5]),
        (10, 0.1, [0.1, 1, 10, 100, 1000]),
        (2, 0, [0, 0, 0, 0, 0]),
    ],
)
def test_expo_sequence(base, factor, expected):
    gen = primed(expo(base=base, factor=factor))
    assert take(gen, len(expected)) == pytest.approx(expected)


def test_expo_max_value_clamps_forever():
    gen = primed(expo(max_value=10))
    assert take(gen, 8) == [1, 2, 4, 8, 10, 10, 10, 10]


def test_expo_max_value_clamps_with_fractional_terms():
    gen = primed(expo(base=2, factor=0.5, max_value=3))
    assert take(gen, 5) == pytest.approx([0.5, 1, 2, 3, 3])


def test_expo_max_value_below_first_term_yields_max_forever():
    gen = primed(expo(factor=5, max_value=3))
    assert take(gen, 4) == [3, 3, 3, 3]


def test_expo_max_value_zero_is_a_bound_not_absent():
    # max_value=0 must clamp to 0, not be treated as "no bound".
    gen = primed(expo(max_value=0))
    assert take(gen, 3) == [0, 0, 0]


def test_expo_max_value_equal_to_term_stays_clamped():
    gen = primed(expo(max_value=4))
    assert take(gen, 5) == [1, 2, 4, 4, 4]


def test_expo_without_max_value_is_unbounded():
    values = take(primed(expo(base=2)), 60)
    assert values[-1] == 2 ** 59
    assert all(a < b for a, b in zip(values, values[1:]))


def test_expo_independent_instances_do_not_share_state():
    g1 = primed(expo())
    g2 = primed(expo())
    assert take(g1, 3) == [1, 2, 4]
    assert take(g2, 1) == [1]


def test_expo_never_terminates_after_clamp():
    gen = primed(expo(max_value=5))
    assert take(gen, 100)[-1] == 5


# ---------------------------------------------------------------------------
# fibo
# ---------------------------------------------------------------------------

def test_fibo_returns_generator():
    assert isinstance(fibo(), types.GeneratorType)


def test_fibo_first_next_is_priming_none():
    assert next(fibo()) is None


def test_fibo_sequence_without_max_value():
    assert take(primed(fibo()), 10) == [1, 1, 2, 3, 5, 8, 13, 21, 34, 55]


def test_fibo_large_index_is_correct():
    values = take(primed(fibo()), 50)
    assert values[49] == 12586269025  # F(50)


def test_fibo_max_value_clamps_forever():
    gen = primed(fibo(max_value=10))
    assert take(gen, 9) == [1, 1, 2, 3, 5, 8, 10, 10, 10]


def test_fibo_max_value_equal_to_term_is_clamped():
    gen = primed(fibo(max_value=2))
    assert take(gen, 5) == [1, 1, 2, 2, 2]


def test_fibo_max_value_one_yields_one_forever():
    gen = primed(fibo(max_value=1))
    assert take(gen, 4) == [1, 1, 1, 1]


def test_fibo_max_value_zero_is_a_bound_not_absent():
    gen = primed(fibo(max_value=0))
    assert take(gen, 3) == [0, 0, 0]


def test_fibo_max_value_uses_current_term_not_next_term():
    # 8 < 10 must be yielded as 8 even though the following term 13 exceeds 10.
    gen = primed(fibo(max_value=10))
    assert take(gen, 6) == [1, 1, 2, 3, 5, 8]


def test_fibo_independent_instances_do_not_share_state():
    g1 = primed(fibo())
    g2 = primed(fibo())
    assert take(g1, 5) == [1, 1, 2, 3, 5]
    assert take(g2, 2) == [1, 1]


def test_fibo_never_terminates_after_clamp():
    gen = primed(fibo(max_value=20))
    assert take(gen, 100)[-1] == 20


# ---------------------------------------------------------------------------
# constant
# ---------------------------------------------------------------------------

def test_constant_returns_generator():
    assert isinstance(constant(), types.GeneratorType)


def test_constant_first_next_is_priming_none():
    assert next(constant()) is None


def test_constant_default_repeats_one():
    assert take(primed(constant()), 4) == [1, 1, 1, 1]


def test_constant_int_repeats_value():
    assert take(primed(constant(5)), 3) == [5, 5, 5]


def test_constant_int_repeats_indefinitely():
    assert take(primed(constant(7)), 200) == [7] * 200


def test_constant_zero_repeats_zero():
    assert take(primed(constant(0)), 3) == [0, 0, 0]


def test_constant_float_repeats_value():
    assert take(primed(constant(0.25)), 3) == [0.25, 0.25, 0.25]


def test_constant_list_yields_values_in_order():
    gen = primed(constant([1.0, 2.0, 3.0]))
    assert list(gen) == [1.0, 2.0, 3.0]


def test_constant_tuple_yields_values_in_order():
    gen = primed(constant((4, 5, 6)))
    assert list(gen) == [4, 5, 6]


def test_constant_iterable_exhausts_and_stops():
    gen = primed(constant((1, 2)))
    assert list(gen) == [1, 2]
    with pytest.raises(StopIteration):
        next(gen)


def test_constant_empty_iterable_yields_nothing():
    gen = primed(constant([]))
    assert list(gen) == []


def test_constant_accepts_generator_as_iterable():
    gen = primed(constant(x * 10 for x in [4, 5]))
    assert list(gen) == [40, 50]


def test_constant_iterable_does_not_repeat_when_exhausted():
    gen = primed(constant([9]))
    assert take(gen, 3) == [9]


def test_constant_separate_instances_from_same_list_each_yield_full_sequence():
    data = [1, 2, 3]
    assert list(primed(constant(data))) == [1, 2, 3]
    assert list(primed(constant(data))) == [1, 2, 3]


def test_constant_iterable_errors_propagate():
    class Broken:
        def __iter__(self):
            raise ValueError("bad iterable")

    gen = primed(constant(Broken()))
    with pytest.raises(ValueError, match="bad iterable"):
        next(gen)


# ---------------------------------------------------------------------------
# runtime
# ---------------------------------------------------------------------------

def test_runtime_returns_generator():
    assert isinstance(runtime(value=lambda r: 0.0), types.GeneratorType)


def test_runtime_requires_value_keyword():
    with pytest.raises(TypeError):
        runtime()


def test_runtime_rejects_positional_value():
    with pytest.raises(TypeError):
        runtime(lambda r: r)


def test_runtime_first_next_is_priming_none():
    gen = runtime(value=lambda r: 0.0)
    assert next(gen) is None


def test_runtime_maps_sent_value_through_callable():
    gen = primed(runtime(value=lambda r: r * 2))
    assert gen.send(3) == 6
    assert gen.send(0.5) == 1.0


def test_runtime_callable_receives_each_sent_value_in_order():
    calls = []

    def value(r):
        calls.append(r)
        return len(calls)

    gen = primed(runtime(value=value))
    results = [gen.send(x) for x in ["a", "b", "c"]]
    assert calls == ["a", "b", "c"]
    assert results == [1, 2, 3]


def test_runtime_handles_exception_objects():
    def value(r):
        return 10.0 if isinstance(r, Exception) else 0.0

    gen = primed(runtime(value=value))
    assert gen.send(ValueError("boom")) == 10.0
    assert gen.send("ok") == 0.0


def test_runtime_next_passes_none_to_callable():
    gen = primed(runtime(value=lambda r: "none" if r is None else r))
    assert next(gen) == "none"


def test_runtime_next_after_send_passes_none_not_previous_value():
    gen = primed(runtime(value=lambda r: "none" if r is None else r))
    assert gen.send("x") == "x"
    assert next(gen) == "none"


def test_runtime_returns_callable_result_without_modification():
    marker = object()
    gen = primed(runtime(value=lambda r: marker))
    assert gen.send(1) is marker


def test_runtime_send_before_priming_raises():
    gen = runtime(value=lambda r: r)
    with pytest.raises(TypeError):
        gen.send(1)


def test_runtime_propagates_callable_exceptions():
    def boom(r):
        raise ValueError("callable failed")

    gen = primed(runtime(value=boom))
    with pytest.raises(ValueError, match="callable failed"):
        gen.send(1)
