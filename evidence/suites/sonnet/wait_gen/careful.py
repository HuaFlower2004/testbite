import inspect
import itertools

import pytest

import wait_gen


def start(gen):
    """Prime a wait generator the way a caller does, with send(None)."""
    assert gen.send(None) is None
    return gen


def take(gen, count):
    return list(itertools.islice(gen, count))


@pytest.mark.parametrize(
    "factory",
    [
        wait_gen.expo,
        wait_gen.fibo,
        wait_gen.constant,
        lambda: wait_gen.runtime(value=lambda x: x),
    ],
    ids=["expo", "fibo", "constant", "runtime"],
)
def test_returns_generator_whose_first_yield_is_none(factory):
    gen = factory()

    assert inspect.isgenerator(gen)
    assert next(gen) is None


@pytest.mark.parametrize(
    "factory, expected",
    [
        (wait_gen.expo, [1, 2, 4]),
        (wait_gen.fibo, [1, 1, 2]),
        (wait_gen.constant, [1, 1, 1]),
    ],
    ids=["expo", "fibo", "constant"],
)
def test_sent_values_do_not_affect_non_runtime_generators(factory, expected):
    gen = start(factory())

    assert [gen.send(item) for item in (100, "x", ValueError())] == expected


class TestExpo:
    def test_default_sequence(self):
        gen = start(wait_gen.expo())

        assert take(gen, 8) == [1, 2, 4, 8, 16, 32, 64, 128]

    def test_custom_base(self):
        gen = start(wait_gen.expo(base=3))

        assert take(gen, 5) == [1, 3, 9, 27, 81]

    def test_custom_factor(self):
        gen = start(wait_gen.expo(factor=5))

        assert take(gen, 5) == [5, 10, 20, 40, 80]

    def test_fractional_base_and_factor(self):
        gen = start(wait_gen.expo(base=1.5, factor=0.5))

        assert take(gen, 4) == pytest.approx([0.5, 0.75, 1.125, 1.6875])

    def test_positional_argument_order(self):
        gen = start(wait_gen.expo(3, 2, 20))

        assert take(gen, 5) == [2, 6, 18, 20, 20]

    @pytest.mark.parametrize(
        "max_value, expected",
        [
            (10, [1, 2, 4, 8, 10, 10, 10]),
            (8, [1, 2, 4, 8, 8, 8, 8]),
            (7.5, [1, 2, 4, 7.5, 7.5, 7.5, 7.5]),
            (1, [1, 1, 1, 1, 1, 1, 1]),
            (0, [0, 0, 0, 0, 0, 0, 0]),
        ],
    )
    def test_max_value_caps_sequence(self, max_value, expected):
        gen = start(wait_gen.expo(max_value=max_value))

        assert take(gen, 7) == expected

    def test_max_value_applies_after_factor(self):
        gen = start(wait_gen.expo(factor=3, max_value=10))

        assert take(gen, 4) == [3, 6, 10, 10]

    def test_first_value_above_max_is_capped_for_decreasing_sequence(self):
        gen = start(wait_gen.expo(base=0.5, factor=8, max_value=5))

        assert take(gen, 5) == [5, 5, 5, 5, 5]

    def test_capped_sequence_never_overflows(self):
        gen = start(wait_gen.expo(base=10.0, max_value=100))

        values = take(gen, 1000)

        assert values[:3] == [1, 10, 100]
        assert set(values[2:]) == {100}

    def test_instances_are_independent(self):
        first = start(wait_gen.expo())
        second = start(wait_gen.expo())

        assert take(first, 3) == [1, 2, 4]
        assert take(second, 2) == [1, 2]
        assert next(first) == 8


class TestFibo:
    def test_default_sequence(self):
        gen = start(wait_gen.fibo())

        assert take(gen, 10) == [1, 1, 2, 3, 5, 8, 13, 21, 34, 55]

    def test_uncapped_sequence_keeps_growing(self):
        gen = start(wait_gen.fibo())

        values = take(gen, 100)

        assert values[-1] == 354224848179261915075

    @pytest.mark.parametrize(
        "max_value, expected",
        [
            (10, [1, 1, 2, 3, 5, 8, 10, 10, 10]),
            (8, [1, 1, 2, 3, 5, 8, 8, 8, 8]),
            (6, [1, 1, 2, 3, 5, 6, 6, 6, 6]),
            (1, [1, 1, 1, 1, 1, 1, 1, 1, 1]),
            (0, [0, 0, 0, 0, 0, 0, 0, 0, 0]),
        ],
    )
    def test_max_value_caps_sequence(self, max_value, expected):
        gen = start(wait_gen.fibo(max_value))

        assert take(gen, 9) == expected

    def test_max_value_keyword(self):
        gen = start(wait_gen.fibo(max_value=2))

        assert take(gen, 5) == [1, 1, 2, 2, 2]


class TestConstant:
    def test_default_interval(self):
        gen = start(wait_gen.constant())

        assert take(gen, 5) == [1, 1, 1, 1, 1]

    @pytest.mark.parametrize("interval", [0, 7, 2.5])
    def test_scalar_interval_repeats(self, interval):
        gen = start(wait_gen.constant(interval))

        assert take(gen, 100) == [interval] * 100

    def test_interval_keyword(self):
        gen = start(wait_gen.constant(interval=3))

        assert take(gen, 3) == [3, 3, 3]

    @pytest.mark.parametrize(
        "interval",
        [[3, 1, 4], (3, 1, 4), iter([3, 1, 4]), (x for x in [3, 1, 4])],
        ids=["list", "tuple", "iterator", "generator"],
    )
    def test_iterable_is_yielded_in_order_then_stops(self, interval):
        gen = start(wait_gen.constant(interval))

        assert take(gen, 10) == [3, 1, 4]
        with pytest.raises(StopIteration):
            next(gen)

    def test_empty_iterable_stops_after_priming(self):
        gen = start(wait_gen.constant([]))

        with pytest.raises(StopIteration):
            next(gen)

    def test_iterable_is_consumed_lazily(self):
        source = iter([1, 2, 3])
        gen = start(wait_gen.constant(source))

        assert next(gen) == 1
        assert list(source) == [2, 3]

    def test_infinite_iterable(self):
        gen = start(wait_gen.constant(itertools.count(5)))

        assert take(gen, 4) == [5, 6, 7, 8]


class TestRuntime:
    def test_priming_does_not_call_value(self):
        calls = []
        start(wait_gen.runtime(value=calls.append))

        assert calls == []

    def test_each_send_yields_value_of_what_was_sent(self):
        gen = start(wait_gen.runtime(value=lambda x: x * 2))

        assert [gen.send(n) for n in (1, 5, 0, 2.5)] == [2, 10, 0, 5.0]

    def test_value_called_once_per_send_with_the_same_object(self):
        calls = []

        def value(item):
            calls.append(item)
            return len(calls)

        gen = start(wait_gen.runtime(value=value))
        response = object()
        error = RuntimeError("boom")

        assert gen.send(response) == 1
        assert gen.send(error) == 2
        assert gen.send(None) == 3
        assert len(calls) == 3
        assert calls[0] is response
        assert calls[1] is error
        assert calls[2] is None

    def test_next_after_priming_passes_none(self):
        gen = start(wait_gen.runtime(value=lambda x: 9 if x is None else 0))

        assert next(gen) == 9

    def test_error_from_value_propagates(self):
        def value(item):
            raise KeyError(item)

        gen = start(wait_gen.runtime(value=value))

        with pytest.raises(KeyError, match="missing"):
            gen.send("missing")

    def test_value_is_keyword_only(self):
        with pytest.raises(TypeError):
            wait_gen.runtime(lambda x: x)

    def test_value_is_required(self):
        with pytest.raises(TypeError):
            wait_gen.runtime()
