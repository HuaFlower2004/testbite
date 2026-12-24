import itertools

import pytest

import wait_gen


def start(gen):
    """Prime a wait generator and check that the priming step yields None."""
    assert next(gen) is None
    return gen


def take(gen, count):
    return list(itertools.islice(gen, count))


@pytest.mark.parametrize(
    "gen",
    [
        wait_gen.expo(),
        wait_gen.fibo(),
        wait_gen.constant(),
        wait_gen.runtime(value=lambda x: x),
    ],
    ids=["expo", "fibo", "constant", "runtime"],
)
def test_first_step_yields_none(gen):
    assert gen.send(None) is None


class TestExpo:
    @pytest.mark.parametrize(
        "kwargs, expected",
        [
            ({}, [1, 2, 4, 8, 16]),
            ({"base": 3}, [1, 3, 9, 27, 81]),
            ({"factor": 5}, [5, 10, 20, 40, 80]),
            ({"base": 3, "factor": 2}, [2, 6, 18, 54, 162]),
            ({"base": 1.5}, [1, 1.5, 2.25, 3.375, 5.0625]),
            ({"base": 0.5}, [1, 0.5, 0.25, 0.125, 0.0625]),
            ({"base": 1}, [1, 1, 1, 1, 1]),
            ({"factor": 0}, [0, 0, 0, 0, 0]),
        ],
    )
    def test_sequence(self, kwargs, expected):
        gen = start(wait_gen.expo(**kwargs))
        assert take(gen, 5) == pytest.approx(expected)

    @pytest.mark.parametrize(
        "max_value, expected",
        [
            (5, [1, 2, 4, 5, 5, 5]),
            (4, [1, 2, 4, 4, 4, 4]),
            (2.5, [1, 2, 2.5, 2.5, 2.5, 2.5]),
            (0.5, [0.5] * 6),
            (0, [0] * 6),
        ],
    )
    def test_max_value(self, max_value, expected):
        gen = start(wait_gen.expo(max_value=max_value))
        assert take(gen, 6) == expected

    # BUG in wait_gen.expo: the docstring says the cap takes over once the
    # true sequence *exceeds* max_value. A first term equal to max_value does
    # not exceed it, so a decreasing sequence should carry on downwards.
    # The code uses `<`, never advances n, and yields max_value forever.
    # This is what mutant S1 (0a1783) changes: with `<=` this test passes,
    # and strict xfail reports that as a failure. Remove the marker once the
    # source is fixed.
    @pytest.mark.xfail(
        strict=True,
        raises=AssertionError,
        reason="expo sticks at max_value when a term only equals it",
    )
    def test_decreasing_sequence_starting_at_max_value_keeps_decreasing(self):
        gen = start(wait_gen.expo(base=0.5, max_value=1))
        assert take(gen, 4) == [1, 0.5, 0.25, 0.125]

    def test_factor_is_applied_before_cap(self):
        gen = start(wait_gen.expo(factor=3, max_value=10))
        assert take(gen, 5) == [3, 6, 10, 10, 10]

    def test_capped_float_sequence_does_not_overflow(self):
        gen = start(wait_gen.expo(base=10.0, max_value=100))
        assert take(gen, 1000)[-1] == 100

    def test_sent_values_are_ignored(self):
        gen = start(wait_gen.expo())
        assert [gen.send(v) for v in (None, 100, "x")] == [1, 2, 4]


class TestFibo:
    def test_sequence(self):
        gen = start(wait_gen.fibo())
        assert take(gen, 8) == [1, 1, 2, 3, 5, 8, 13, 21]

    # Mutant S2 (7a2e8c, `<` to `<=`) does not change the values yielded:
    # the Fibonacci sequence never decreases, so a term equal to max_value
    # is followed only by max_value either way. No test is added for it.
    @pytest.mark.parametrize(
        "max_value, expected",
        [
            (6, [1, 1, 2, 3, 5, 6, 6, 6]),
            (5, [1, 1, 2, 3, 5, 5, 5, 5]),
            (1, [1] * 8),
            (0, [0] * 8),
        ],
    )
    def test_max_value(self, max_value, expected):
        gen = start(wait_gen.fibo(max_value=max_value))
        assert take(gen, 8) == expected

    def test_instances_are_independent(self):
        first = start(wait_gen.fibo())
        second = start(wait_gen.fibo())
        assert take(first, 5) == [1, 1, 2, 3, 5]
        assert take(second, 3) == [1, 1, 2]


class TestConstant:
    def test_default_interval(self):
        gen = start(wait_gen.constant())
        assert take(gen, 4) == [1, 1, 1, 1]

    @pytest.mark.parametrize("interval", [0, 3, 0.25])
    def test_scalar_repeats(self, interval):
        gen = start(wait_gen.constant(interval))
        assert take(gen, 100) == [interval] * 100

    @pytest.mark.parametrize(
        "interval",
        [[1, 2, 3], (0.5, 1.5), range(3), []],
        ids=["list", "tuple", "range", "empty"],
    )
    def test_finite_iterable_is_exhausted(self, interval):
        gen = start(wait_gen.constant(interval))
        assert list(gen) == list(interval)
        with pytest.raises(StopIteration):
            next(gen)

    def test_infinite_iterable(self):
        gen = start(wait_gen.constant(itertools.cycle([1, 2])))
        assert take(gen, 5) == [1, 2, 1, 2, 1]

    def test_iterable_is_consumed_lazily(self):
        source = iter([1, 2, 3])
        gen = start(wait_gen.constant(source))
        assert next(gen) == 1
        assert list(source) == [2, 3]


class TestRuntime:
    def test_value_is_keyword_only(self):
        with pytest.raises(TypeError):
            wait_gen.runtime(lambda x: x)

    def test_value_is_required(self):
        with pytest.raises(TypeError):
            wait_gen.runtime()

    def test_yields_result_for_each_sent_value(self):
        gen = start(wait_gen.runtime(value=lambda x: x * 2))
        assert [gen.send(v) for v in (1, 2.5, 0)] == [2, 5.0, 0]

    def test_passes_exact_object_to_callable(self):
        received = []

        def value(item):
            received.append(item)
            return 7

        gen = start(wait_gen.runtime(value=value))
        assert received == []
        error = ValueError("boom")
        assert gen.send(error) == 7
        assert len(received) == 1
        assert received[0] is error

    def test_next_after_priming_passes_none(self):
        gen = start(wait_gen.runtime(value=lambda x: x is None))
        assert next(gen) is True

    def test_callable_error_propagates_and_closes_generator(self):
        def value(_):
            raise KeyError("missing")

        gen = start(wait_gen.runtime(value=value))
        with pytest.raises(KeyError, match="missing"):
            gen.send(object())
        with pytest.raises(StopIteration):
            next(gen)
