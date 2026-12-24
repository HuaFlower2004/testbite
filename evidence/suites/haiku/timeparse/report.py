"""Pytest suite for the timeparse module."""

import doctest
import inspect
import re

import pytest

import timeparse as timeparse_module
from timeparse import _interpret_as_minutes, timeparse


# ---------------------------------------------------------------------------
# Documented examples
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "expr, expected",
    [
        ("1:24", 84),
        (":22", 22),
        ("1 minute, 24 secs", 84),
        ("1m24s", 84),
        ("1.2 minutes", 72),
        ("- 1 minute", -60),
        ("+ 1 minute", 60),
        ("1:30", 90),
    ],
)
def test_documented_examples(expr, expected):
    assert timeparse(expr) == expected


def test_fractional_seconds_return_float():
    result = timeparse("1.2 seconds")
    assert result == 1.2
    assert isinstance(result, float)


def test_module_doctests_pass():
    results = doctest.testmod(timeparse_module, verbose=False)
    assert results.attempted > 0
    assert results.failed == 0


# ---------------------------------------------------------------------------
# Single units
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "expr, expected",
    [
        ("30 secs", 30),
        ("1 sec", 1),
        ("1 seconds", 1),
        ("1s", 1),
        ("1 minute", 60),
        ("2 min", 120),
        ("5m", 300),
        ("2 mins", 120),
        ("1 hour", 3600),
        ("2 hours", 7200),
        ("1h", 3600),
        ("3 hrs", 10800),
        ("1 day", 86400),
        ("2 days", 172800),
        ("1d", 86400),
        ("1 week", 604800),
        ("1w", 604800),
        ("2 wks", 1209600),
        ("2 weeks", 1209600),
    ],
)
def test_single_unit_expressions(expr, expected):
    result = timeparse(expr)
    assert result == expected
    assert isinstance(result, int)


# ---------------------------------------------------------------------------
# Compound expressions and separators
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "expr, expected",
    [
        ("1h30m", 5400),
        ("1 hour 30 minutes", 5400),
        ("1 hour, 30 minutes", 5400),
        ("1 hour/30 minutes", 5400),
        ("1d 1h", 90000),
        ("1 day 2 hours 3 minutes 4 seconds", 93784),
        ("1 week, 2 days, 3 hours, 4 minutes, 5 seconds", 788645),
    ],
)
def test_compound_expressions(expr, expected):
    assert timeparse(expr) == expected


def test_out_of_order_units_are_rejected():
    assert timeparse("30 seconds 1 minute") is None


# ---------------------------------------------------------------------------
# Clock formats
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "expr, expected",
    [
        ("00:00", 0),
        ("0:00", 0),
        ("00:00:00", 0),
        ("1:02:03", 3723),
        ("1:00:00", 3600),
        ("1-02:03:04", 93784),
        ("1:02:03:04", 93784),
    ],
)
def test_clock_formats(expr, expected):
    assert timeparse(expr) == expected


def test_clock_fractional_seconds_return_float():
    result = timeparse("00:00:01.5")
    assert result == 1.5
    assert isinstance(result, float)


# ---------------------------------------------------------------------------
# Numeric types
# ---------------------------------------------------------------------------

def test_integer_result_type_for_integer_input():
    result = timeparse("1:24")
    assert result == 84
    assert isinstance(result, int)


def test_decimal_minutes_return_exact_int():
    result = timeparse("4.1m")
    assert result == 246
    assert isinstance(result, int)


def test_decimal_hours_return_exact_int():
    result = timeparse("1.5 hours")
    assert result == 5400
    assert isinstance(result, int)


def test_decimal_hours_small_fraction_is_exact():
    result = timeparse("0.1 hours")
    assert result == 360
    assert isinstance(result, int)


def test_decimal_minutes_with_integer_seconds():
    result = timeparse("1.5 minutes 30 seconds")
    assert result == 120
    assert isinstance(result, int)


def test_float_seconds_mixed_with_minutes():
    result = timeparse("1m 30.5s")
    assert result == 90.5
    assert isinstance(result, float)


def test_clock_with_float_seconds():
    result = timeparse("1:30.5")
    assert result == 90.5
    assert isinstance(result, float)


def test_sub_second_float():
    result = timeparse("0.5 seconds")
    assert result == 0.5
    assert isinstance(result, float)


def test_zero_float_seconds():
    assert timeparse("0.0 seconds") == 0.0


def test_zero_seconds():
    assert timeparse("0 seconds") == 0


def test_large_integer_value_is_exact():
    assert timeparse("1000 hours") == 3600000
    assert timeparse("99999999999999999999 seconds") == 99999999999999999999


# ---------------------------------------------------------------------------
# Signs
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "expr, expected",
    [
        ("-1:24", -84),
        ("+1:24", 84),
        ("-  :22", -22),
        ("-1 hour", -3600),
        ("-1.5 hours", -5400),
        ("-4.1m", -246),
        ("-1-02:03:04", -93784),
        ("-1.2 seconds", -1.2),
    ],
)
def test_signed_expressions(expr, expected):
    assert timeparse(expr) == expected


@pytest.mark.parametrize(
    "expr, expected",
    [
        ("  -1:24", -84),
        ("\t+1:24", 84),
        ("\n- 1 minute", -60),
        ("   -1.2 seconds", -1.2),
    ],
)
def test_leading_whitespace_before_sign(expr, expected):
    # Leading whitespace must be consumed before the sign is recognised.
    assert timeparse(expr) == expected


# ---------------------------------------------------------------------------
# Case and whitespace
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "expr, expected",
    [
        ("1H30M", 5400),
        ("2 DAYS", 172800),
        ("1 HOUR, 30 MINUTES", 5400),
        ("  1:24  ", 84),
        ("\t1:24\n", 84),
        ("  1 hour  ", 3600),
    ],
)
def test_case_and_whitespace_insensitive(expr, expected):
    assert timeparse(expr) == expected


# ---------------------------------------------------------------------------
# Granularity
# ---------------------------------------------------------------------------

def test_default_granularity_treats_colon_pair_as_minutes_and_seconds():
    assert timeparse("1:30") == 90


def test_explicit_seconds_granularity_matches_default():
    assert timeparse("1:30", granularity="seconds") == 90


def test_granularity_default_is_seconds():
    default = inspect.signature(timeparse).parameters["granularity"].default
    assert default == "seconds"


@pytest.mark.parametrize(
    "expr, expected",
    [
        ("1:30", 5400),
        ("12:30", 45000),
    ],
)
def test_minutes_granularity_reinterprets_colon_pair(expr, expected):
    assert timeparse(expr, granularity="minutes") == expected


def test_minutes_granularity_ignores_three_part_clock():
    assert timeparse("1:02:03", granularity="minutes") == 3723


def test_minutes_granularity_ignores_fractional_clock():
    assert timeparse("1:30.5", granularity="minutes") == 90.5


def test_minutes_granularity_ignores_seconds_only_clock():
    assert timeparse(":22", granularity="minutes") == 22


# ---------------------------------------------------------------------------
# _interpret_as_minutes helper
# ---------------------------------------------------------------------------

def test_interpret_as_minutes_reassigns_fields():
    result = _interpret_as_minutes("1:24", {"secs": "24", "mins": "1"})
    assert result == {"hours": "1", "mins": "24"}
    assert "secs" not in result


def test_interpret_as_minutes_skips_when_fraction_present():
    result = _interpret_as_minutes("1:24.5", {"secs": "24.5", "mins": "1"})
    assert result == {"secs": "24.5", "mins": "1"}


def test_interpret_as_minutes_skips_when_hours_present():
    mdict = {"hours": "2", "mins": "1", "secs": "24"}
    assert _interpret_as_minutes("1:24", mdict) == {
        "hours": "2",
        "mins": "1",
        "secs": "24",
    }


def test_interpret_as_minutes_reinterprets_when_hours_key_is_none():
    result = _interpret_as_minutes("1:24", {"hours": None, "mins": "1", "secs": "24"})
    assert result == {"hours": "1", "mins": "24"}


def test_interpret_as_minutes_skips_when_days_present():
    mdict = {"days": "1", "mins": "1", "secs": "24"}
    assert _interpret_as_minutes("1:24", mdict) == {
        "days": "1",
        "mins": "1",
        "secs": "24",
    }


def test_interpret_as_minutes_reinterprets_when_days_key_is_none():
    result = _interpret_as_minutes("1:24", {"days": None, "mins": "1", "secs": "24"})
    assert result == {"days": None, "hours": "1", "mins": "24"}


def test_interpret_as_minutes_skips_when_weeks_present():
    mdict = {"weeks": "1", "mins": "1", "secs": "24"}
    assert _interpret_as_minutes("1:24", mdict) == {
        "weeks": "1",
        "mins": "1",
        "secs": "24",
    }


def test_interpret_as_minutes_reinterprets_when_weeks_key_is_none():
    result = _interpret_as_minutes("1:24", {"weeks": None, "mins": "1", "secs": "24"})
    assert result == {"weeks": None, "hours": "1", "mins": "24"}


def test_interpret_as_minutes_skips_when_mins_is_none():
    mdict = {"mins": None, "secs": "24"}
    assert _interpret_as_minutes("1:24", mdict) == {"mins": None, "secs": "24"}


def test_interpret_as_minutes_skips_when_colon_count_not_one():
    mdict = {"hours": None, "mins": "02", "secs": "03"}
    assert _interpret_as_minutes("1:02:03", mdict) == {
        "hours": None,
        "mins": "02",
        "secs": "03",
    }


# ---------------------------------------------------------------------------
# Malformed numbers and the fallthrough to the next pattern
# ---------------------------------------------------------------------------

def test_malformed_number_with_secs_less_pattern_returns_none(monkeypatch):
    # Every shipped time format has a secs group, so the "secs missing"
    # branch in timeparse cannot be reached through the public patterns.
    # Substitute a single pattern without a secs group to exercise it.
    monkeypatch.setattr(
        timeparse_module,
        "COMPILED_TIMEFORMATS",
        [re.compile(r"\s*(?P<mins>[\d.]+)\s*m\s*$", re.I)],
    )
    assert timeparse("1.2.3m") is None


# ---------------------------------------------------------------------------
# Unparseable input returns None
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "expr",
    [
        "",
        "   ",
        "abc",
        "hello world",
        "12",
        "-",
        "+",
        "1:2",
        "1:245",
        "100:00",
        "1:2:3:4:5",
    ],
)
def test_unparseable_returns_none(expr):
    assert timeparse(expr) is None


@pytest.mark.parametrize(
    "expr",
    [
        "1.2.3 seconds",
        "1.2.3 minutes",
        ". seconds",
        ". minutes",
    ],
)
def test_malformed_numbers_return_none_without_raising(expr):
    assert timeparse(expr) is None


# ---------------------------------------------------------------------------
# Equivalent mutants (no observable behaviour change; intentionally untested)
# ---------------------------------------------------------------------------
# - Leading \s* in COMPILED_TIMEFORMATS: COMPILED_SIGN already consumes all
#   leading whitespace, so the unsigned text never starts with whitespace.
# - `match.group(0).strip()` vs `match.group(0)`: a non-empty match always
#   starts at a non-whitespace character, so the two truth values are equal.

