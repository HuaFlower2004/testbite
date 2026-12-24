import pytest

import timeparse as timeparse_module
from timeparse import timeparse

MINUTE = 60
HOUR = 60 * MINUTE
DAY = 24 * HOUR
WEEK = 7 * DAY


def check(actual, expected):
    """Assert both the value and the exact return type."""
    assert type(actual) is type(expected)
    if isinstance(expected, float):
        assert actual == pytest.approx(expected, rel=1e-12)
    else:
        assert actual == expected


@pytest.mark.parametrize(
    "unit, multiplier",
    [
        (unit, multiplier)
        for units, multiplier in [
            (("w", "wk", "wks", "week", "weeks"), WEEK),
            (("d", "dy", "dys", "day", "days"), DAY),
            (("h", "hr", "hrs", "hour", "hours"), HOUR),
            (("m", "min", "mins", "minute", "minutes"), MINUTE),
            (("s", "sec", "secs", "second", "seconds"), 1),
        ]
        for unit in units
    ],
)
@pytest.mark.parametrize("template", ["3{}", "3 {}", "3   {}"])
def test_every_unit_spelling(template, unit, multiplier):
    check(timeparse(template.format(unit)), 3 * multiplier)
    check(timeparse(template.format(unit.upper())), 3 * multiplier)


@pytest.mark.parametrize(
    "text",
    [
        "1w2d3h4m5s",
        "1w 2d 3h 4m 5s",
        "1w, 2d, 3h, 4m, 5s",
        "1w,2d,3h,4m,5s",
        "1w/2d/3h/4m/5s",
        "1w / 2d , 3h / 4m , 5s",
        "1 week, 2 days, 3 hours, 4 minutes, 5 seconds",
        "1W 2D 3H 4M 5S",
        "1w\n2d\t3h\n4m\n5s",
    ],
)
def test_all_units_combined(text):
    check(timeparse(text), WEEK + 2 * DAY + 3 * HOUR + 4 * MINUTE + 5)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1w 5s", WEEK + 5),
        ("2d 3m", 2 * DAY + 3 * MINUTE),
        ("1h30m", 5400),
        ("1m24s", 84),
        ("1 minute, 24 secs", 84),
        ("1m,", 60),
        ("1h/", HOUR),
        ("90s", 90),
        ("100m", 6000),
        ("48h", 2 * DAY),
        ("0s", 0),
        ("0w 0d 0h 0m 0s", 0),
        ("007s", 7),
        ("9007199254740993s", 9007199254740993),
    ],
)
def test_integer_unit_expressions(text, expected):
    check(timeparse(text), expected)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1.2 minutes", 72),
        ("4.1m", 246),
        ("1.5h", 5400),
        ("1.5d", 129600),
        ("1.5w", 907200),
        (".5m", 30),
        ("2.m", 120),
        ("1.99m", 119),
        ("-1.99m", -119),
        ("0.01m", 0),
        # fractions are summed before truncating
        ("0.0199h 0.99m", 131),
        ("1.5m 2s", 92),
        ("1.99m 2s", 121),
        ("1.5h 30m", 7200),
        ("9007199254740993.0s", 9007199254740993.0),
    ],
)
def test_fractional_values(text, expected):
    check(timeparse(text), expected)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1.2 seconds", 1.2),
        ("1.0s", 1.0),
        ("2.s", 2.0),
        (".5s", 0.5),
        ("-1.5s", -1.5),
        ("1m 1.5s", 61.5),
        ("1.5m 1.5s", 91.5),
        ("1w 1d 1h 1m 1.25s", WEEK + DAY + HOUR + MINUTE + 1.25),
    ],
)
def test_fractional_seconds_return_float(text, expected):
    check(timeparse(text), expected)


@pytest.mark.parametrize(
    "text, expected",
    [
        # minutes:seconds
        ("1:24", 84),
        ("01:24", 84),
        ("12:34", 754),
        ("99:99", 6039),
        ("0:00", 0),
        ("1:24.5", 84.5),
        ("1:24.0", 84.0),
        # seconds only
        (":22", 22),
        (":00", 0),
        (":22.5", 22.5),
        # hours:minutes:seconds
        ("1:02:03", 3723),
        ("100:02:03", 100 * HOUR + 123),
        ("1:02:03.5", 3723.5),
        # days:hours:minutes:seconds
        ("1:02:03:04", 93784),
        ("1-02:03:04", 93784),
        ("10-00:00:00", 10 * DAY),
        ("1:02:03:04.5", 93784.5),
        # weeks and days followed by a clock
        ("1d 2:03:04", 93784),
        ("2 days, 4:13:20", 188000),
        ("1w 1:00:00", WEEK + HOUR),
        ("1w 1d, 1:00:00", WEEK + DAY + HOUR),
        ("1w/1d/1:00:00", WEEK + DAY + HOUR),
        ("1.5d 1:00:00", 133200),
        ("1d 1:00:00.5", DAY + HOUR + 0.5),
        ("1D 1:00:00", DAY + HOUR),
    ],
)
def test_clock_formats(text, expected):
    check(timeparse(text), expected)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("+1m", 60),
        ("-1m", -60),
        ("+ 1 minute", 60),
        ("- 1 minute", -60),
        ("  -  1m  ", -60),
        ("\n-\n1m\n", -60),
        ("-1:30", -90),
        ("-:22", -22),
        ("-1:02:03", -3723),
        ("-1-02:03:04", -93784),
        ("-1h 30m", -5400),
        ("-1:30.5", -90.5),
        ("  1m  ", 60),
    ],
)
def test_sign_and_surrounding_whitespace(text, expected):
    check(timeparse(text), expected)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "+",
        "-",
        "abc",
        "1",
        "1.5",
        "m",
        ",",
        "--1m",
        "+-1m",
        "1m-",
        "x 1m",
        "1m x",
        "1m\nx",
        "1y",
        "1 month",
        "1mo",
        "1ms",
        "1hs",
        "1h30",
        "5s,",
        ",5s",
        "1h,,2m",
        "1h;2m",
        "1h and 2m",
        "5s 4m",
        "1h 1d",
        "1d 1w",
        "1m 1m",
        "1h -2m",
        "1:2",
        "1:234",
        "100:00",
        ":5",
        ":123",
        "1:2:03",
        "1:02:3",
        "1:2:03:04",
        "1:02:03:04:05",
        "1/02:03:04",
        "1d 1:30",
        "1h 1:00:00",
        "1:30m",
    ],
)
@pytest.mark.parametrize("granularity", ["seconds", "minutes"])
def test_unparseable_returns_none(text, granularity):
    assert timeparse(text, granularity=granularity) is None


@pytest.mark.parametrize(
    "text",
    [
        ".m",
        ".s",
        "1.2.3m",
        "1.2.3s",
        "1..5h",
        "1.2.3m 5s",
        "1m 1.2.3s",
        "1.2.3d 1:00:00",
        "-1.2.3w",
    ],
)
def test_malformed_numbers_return_none(text):
    assert timeparse(text) is None


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1:30", 5400),
        ("1:24", HOUR + 24 * MINUTE),
        ("-1:30", -5400),
        (" 12:05 ", 12 * HOUR + 5 * MINUTE),
        # not ambiguous, so unaffected by granularity
        ("1:30.5", 90.5),
        (":22", 22),
        ("1:02:03", 3723),
        ("1:02:03:04", 93784),
        ("1d 2:03:04", 93784),
        ("1m 30s", 90),
        ("5m", 300),
        ("5s", 5),
    ],
)
def test_minutes_granularity(text, expected):
    check(timeparse(text, granularity="minutes"), expected)


def test_default_and_explicit_seconds_granularity():
    check(timeparse("1:30"), 90)
    check(timeparse("1:30", granularity="seconds"), 90)
    check(timeparse("1:30", "minutes"), 5400)


@pytest.mark.parametrize("key", ["hours", "days", "weeks"])
def test_interpret_as_minutes_keeps_dict_with_larger_unit(key):
    mdict = {key: "2", "mins": "1", "secs": "24"}
    result = timeparse_module._interpret_as_minutes("1:24", dict(mdict))
    assert result == mdict


def test_interpret_as_minutes_treats_none_units_as_absent():
    mdict = {"weeks": None, "days": None, "hours": None, "mins": "1", "secs": "24"}
    result = timeparse_module._interpret_as_minutes("1:24", mdict)
    assert result == {"weeks": None, "days": None, "hours": "1", "mins": "24"}


@pytest.mark.parametrize(
    "text, mdict",
    [
        ("1:24", {"secs": "24"}),
        ("1:24", {"mins": None, "secs": "24"}),
        ("1:24.5", {"mins": "1", "secs": "24.5"}),
        ("1:02:03", {"mins": "02", "secs": "03"}),
        ("124", {"mins": "1", "secs": "24"}),
    ],
)
def test_interpret_as_minutes_leaves_unambiguous_input(text, mdict):
    result = timeparse_module._interpret_as_minutes(text, dict(mdict))
    assert result == mdict
