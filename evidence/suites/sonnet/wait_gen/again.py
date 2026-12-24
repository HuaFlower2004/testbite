import itertools
from decimal import Decimal
from fractions import Fraction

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

    @pytest.mark.parametrize(
        "kwargs, expected",
        [
            ({"base": 0.5, "max_value": 1}, [1, 1, 1, 1]),
            ({"base": 0.5, "factor": 8, "max_value": 5}, [5, 5, 5, 5]),
            ({"base": -2, "max_value": 3}, [1, -2, 3, 3]),
        ],
    )
    def test_cap_is_permanent_once_reached(self, kwargs, expected):
        gen = start(wait_gen.expo(**kwargs))
        assert take(gen, 4) == expected

    def test_factor_is_applied_before_cap(self):
        gen = start(wait_gen.expo(factor=3, max_value=10))
        assert take(gen, 5) == [3, 6, 10, 10, 10]

    def test_reaching_cap_yields_max_value_itself(self):
        cap = 4.0
        gen = start(wait_gen.expo(max_value=cap))
        assert take(gen, 3)[-1] is cap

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

    def test_reaching_cap_yields_max_value_itself(self):
        cap = 5.0
        gen = start(wait_gen.fibo(max_value=cap))
        assert take(gen, 5)[-1] is cap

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
        [Fraction(1, 3), Decimal("1.5"), None, object()],
        ids=["fraction", "decimal", "none", "object"],
    )
    def test_any_non_iterable_repeats(self, interval):
        gen = start(wait_gen.constant(interval))
        assert all(item is interval for item in take(gen, 3))
        assert next(gen) is interval

    def test_sequence_protocol_iterable(self):
        class Sequence:
            def __getitem__(self, index):
                return [4, 5][index]

        gen = start(wait_gen.constant(Sequence()))
        assert take(gen, 3) == [4, 5]

    def test_non_type_error_from_iter_propagates(self):
        class Broken:
            def __iter__(self):
                raise ValueError("broken")

        gen = start(wait_gen.constant(Broken()))
        with pytest.raises(ValueError, match="broken"):
            next(gen)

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
