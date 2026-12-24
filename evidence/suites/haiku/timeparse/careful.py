"""Regression tests for the ``timeparse`` module."""

import doctest

import pytest

import timeparse as timeparse_module
from timeparse import _interpret_as_minutes, timeparse


def _assert_same(actual, expected):
    """Assert both value and exact type (int vs float) match."""
    assert actual == expected
    assert type(actual) is type(expected)


# ---------------------------------------------------------------------------
# Documentation and module constants
# ---------------------------------------------------------------------------

def test_module_doctests_pass():
    result = doctest.testmod(timeparse_module, verbose=False)
    assert result.attempted > 0
    assert result.failed == 0


def test_multipliers_are_exact():
    assert timeparse_module.MULTIPLIERS == {
        "weeks": 604800,
        "days": 86400,
        "hours": 3600,
        "mins": 60,
        "secs": 1,
    }


DOCUMENTED_EXAMPLES = [
    ("1:24", 84),
    (":22", 22),
    ("1 minute, 24 secs", 84),
    ("1m24s", 84),
    ("1.2 minutes", 72),
    ("1.2 seconds", 1.2),
    ("- 1 minute", -60),
    ("+ 1 minute", 60),
    ("1:30", 90),
]


@pytest.mark.parametrize("text, expected", DOCUMENTED_EXAMPLES)
def test_documented_examples(text, expected):
    _assert_same(timeparse(text), expected)


# ---------------------------------------------------------------------------
# Single-unit expressions
# ---------------------------------------------------------------------------

UNIT_CASES = [
    ("1w", 604800),
    ("2 weeks", 1209600),
    ("1 wk", 604800),
    ("1d", 86400),
    ("2 days", 172800),
    ("2 dys", 172800),
    ("3h", 10800),
    ("2 hours", 7200),
    ("2 hrs", 7200),
    ("1 HOUR", 3600),
    ("5m", 300),
    ("2 mins", 120),
    ("2 minutes", 120),
    ("7s", 7),
    ("30 secs", 30),
    ("30 seconds", 30),
    ("1 sec", 1),
]


@pytest.mark.parametrize("text, expected", UNIT_CASES)
def test_single_unit_expressions(text, expected):
    _assert_same(timeparse(text), expected)


# ---------------------------------------------------------------------------
# Combined expressions
# ---------------------------------------------------------------------------

COMBINED_CASES = [
    ("1 week 2 days 3 hours 4 minutes 5 seconds", 788645),
    ("1 hour, 30 minutes", 5400),
    ("1 hour/30 minutes", 5400),
    ("1 hour 30 minutes 15 seconds", 5415),
    ("1h30m", 5400),
    ("1h 30m", 5400),
    ("1H30M", 5400),
    ("1.5 hours 30 minutes", 7200),
    ("1.5 minutes 30.5 seconds", 120.5),
    ("1 day 1:02:03", 90123),
    ("1 week 1 day 1:02:03", 694923),
]


@pytest.mark.parametrize("text, expected", COMBINED_CASES)
def test_combined_expressions(text, expected):
    _assert_same(timeparse(text), expected)


# ---------------------------------------------------------------------------
# Decimal handling (exact arithmetic for integer-valued results)
# ---------------------------------------------------------------------------

DECIMAL_INT_CASES = [
    ("1.5 hours", 5400),
    ("2.5h", 9000),
    ("0.1 minutes", 6),
    ("1.1 minutes", 66),
    ("4.1m", 246),          # float arithmetic would truncate to 245
    ("4.1m 30s", 276),
    ("2.3 hours", 8280),
]


@pytest.mark.parametrize("text, expected", DECIMAL_INT_CASES)
def test_decimal_values_return_exact_int(text, expected):
    _assert_same(timeparse(text), expected)


FLOAT_CASES = [
    ("1.2 seconds", 1.2),
    ("1.0 seconds", 1.0),
    ("1.5 seconds", 1.5),
    ("1.5 minutes 30.5 seconds", 120.5),
]


@pytest.mark.parametrize("text, expected", FLOAT_CASES)
def test_fractional_seconds_return_float(text, expected):
    _assert_same(timeparse(text), expected)


# ---------------------------------------------------------------------------
# Clock formats
# ---------------------------------------------------------------------------

CLOCK_CASES = [
    (":00", 0),
    ("00:00", 0),
    ("01:02", 62),
    ("12:34", 754),
    ("59:59", 3599),
    ("1:30", 90),
    ("1:02:03", 3723),
    ("10:00:00", 36000),
    ("100:00:00", 360000),
    ("1-02:03:04", 93784),
    ("1:02:03:04", 93784),
    (":22", 22),
]


@pytest.mark.parametrize("text, expected", CLOCK_CASES)
def test_clock_formats(text, expected):
    _assert_same(timeparse(text), expected)


FRACTIONAL_CLOCK_CASES = [
    (":30.25", 30.25),
    ("1:30.5", 90.5),
    ("1:02:03.5", 3723.5),
    ("1:02:03:04.5", 93784.5),
]


@pytest.mark.parametrize("text, expected", FRACTIONAL_CLOCK_CASES)
def test_fractional_clock_formats_return_float(text, expected):
    _assert_same(timeparse(text), expected)


REJECTED_CLOCK = [
    "1:2",
    "123:45",
    "1:234",
    "1.5:30",
    ":",
    "1::30",
    "1:02:3",
]


@pytest.mark.parametrize("text", REJECTED_CLOCK)
def test_malformed_clock_is_rejected(text):
    assert timeparse(text) is None


# ---------------------------------------------------------------------------
# Signs
# ---------------------------------------------------------------------------

SIGNED_CASES = [
    ("-1:30", -90),
    ("+1:30", 90),
    ("- 1 minute", -60),
    ("+ 1 minute", 60),
    ("- 1.5 minutes", -90),
    ("-1.5 seconds", -1.5),
    ("-1 hour 30 minutes", -5400),
    ("-1:02:03:04", -93784),
    ("  -  1:30  ", -90),
    ("-0 seconds", 0),
]


@pytest.mark.parametrize("text, expected", SIGNED_CASES)
def test_signed_expressions(text, expected):
    _assert_same(timeparse(text), expected)


@pytest.mark.parametrize("text", ["--1 minute", "+", "-"])
def test_invalid_signs_are_rejected(text):
    assert timeparse(text) is None


# ---------------------------------------------------------------------------
# Whitespace handling
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text, expected",
    [
        ("  1:30  ", 90),
        ("1:30\n", 90),
        ("\t1 minute\t", 60),
    ],
)
def test_surrounding_whitespace_is_ignored(text, expected):
    _assert_same(timeparse(text), expected)


# ---------------------------------------------------------------------------
# Rejection of invalid input (must return None, never raise)
# ---------------------------------------------------------------------------

INVALID_INPUTS = [
    "",
    "   ",
    "abc",
    "minutes",
    "30.5",
    "1.2.3 seconds",
    "1.2.3 minutes",
    ". seconds",
    ". minutes",
    "1 minute foo",
    "foo 1:30",
    "1 second 2",
    "1 hour 1 hour",
]


@pytest.mark.parametrize("text", INVALID_INPUTS)
def test_invalid_input_returns_none(text):
    assert timeparse(text) is None


# ---------------------------------------------------------------------------
# Granularity
# ---------------------------------------------------------------------------

def test_default_granularity_is_seconds():
    assert timeparse("1:30") == 90
    assert timeparse("1:30", granularity="seconds") == 90
    assert timeparse("0:45") == 45


MINUTES_GRANULARITY_CASES = [
    ("1:30", 5400),
    ("01:30", 5400),
    ("2:00", 7200),
    ("0:45", 2700),
    ("-1:30", -5400),
    (":30", 30),
    ("1:30.5", 90.5),       # a '.' disables reinterpretation
    ("1:02:03", 3723),      # two colons: never reinterpreted
    ("1 minute, 30 seconds", 90),  # no colon: never reinterpreted
]


@pytest.mark.parametrize("text, expected", MINUTES_GRANULARITY_CASES)
def test_minutes_granularity(text, expected):
    _assert_same(timeparse(text, granularity="minutes"), expected)


# ---------------------------------------------------------------------------
# Return type contract
# ---------------------------------------------------------------------------

def test_integer_result_type():
    assert type(timeparse("1:24")) is int
    assert type(timeparse("1 minute")) is int


def test_float_result_type():
    assert type(timeparse("1.2 seconds")) is float


# ---------------------------------------------------------------------------
# Property-style checks over deterministic ranges
# ---------------------------------------------------------------------------

def test_plain_seconds_round_trip():
    for n in range(0, 10000, 7):
        assert timeparse(f"{n} seconds") == n
        assert timeparse(f"{n}s") == n
        assert timeparse(f"-{n}s") == -n


def test_hms_clock_round_trip():
    for h in (0, 1, 5, 23, 100):
        for m in range(0, 60, 7):
            for s in range(0, 60, 11):
                expected = h * 3600 + m * 60 + s
                assert timeparse(f"{h}:{m:02d}:{s:02d}") == expected


def test_ms_clock_round_trip():
    for m in range(0, 100, 9):
        for s in range(0, 60, 7):
            assert timeparse(f"{m}:{s:02d}") == m * 60 + s


def test_minutes_granularity_hm_round_trip():
    for h in range(0, 24):
        for m in range(0, 60, 5):
            assert timeparse(f"{h}:{m:02d}", granularity="minutes") == h * 3600 + m * 60


# ---------------------------------------------------------------------------
# _interpret_as_minutes unit tests
# ---------------------------------------------------------------------------

def test_interpret_converts_mm_ss_to_hh_mm():
    result = _interpret_as_minutes("1:24", {"secs": "24", "mins": "1"})
    assert result == {"hours": "1", "mins": "24"}


def test_interpret_treats_none_hours_as_absent():
    result = _interpret_as_minutes("1:24", {"hours": None, "mins": "1", "secs": "24"})
    assert result == {"hours": "1", "mins": "24"}


def test_interpret_skips_when_hours_present():
    d = {"hours": "2", "mins": "1", "secs": "24"}
    assert _interpret_as_minutes("1:24", d) == {"hours": "2", "mins": "1", "secs": "24"}


def test_interpret_skips_when_days_present():
    d = {"days": "1", "mins": "1", "secs": "24"}
    assert _interpret_as_minutes("1:24", d) == {"days": "1", "mins": "1", "secs": "24"}


def test_interpret_skips_when_weeks_present():
    d = {"weeks": "1", "mins": "1", "secs": "24"}
    assert _interpret_as_minutes("1:24", d) == {"weeks": "1", "mins": "1", "secs": "24"}


def test_interpret_skips_when_sval_has_decimal_point():
    d = {"mins": "1.5", "secs": "24"}
    assert _interpret_as_minutes("1.5:24", d) == {"mins": "1.5", "secs": "24"}


def test_interpret_skips_when_sval_has_two_colons():
    d = {"hours": None, "mins": "2", "secs": "24"}
    assert _interpret_as_minutes("1:2:24", d) == {"hours": None, "mins": "2", "secs": "24"}


def test_interpret_skips_when_mins_is_none():
    d = {"mins": None, "secs": "22"}
    assert _interpret_as_minutes(":22", d) == {"mins": None, "secs": "22"}


def test_interpret_skips_when_mins_key_absent():
    d = {"secs": "22"}
    assert _interpret_as_minutes(":22", d) == {"secs": "22"}
