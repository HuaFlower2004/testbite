import pytest

from timeparse import _interpret_as_minutes, timeparse

# Four reported mutants cannot change the behaviour of timeparse(), so no test
# targets them:
#   8ed9dc: COMPILED_SIGN has already consumed all leading whitespace.
#   5179e6: granularity is only compared with "minutes", so a default of "" acts
#           the same as "seconds".
#   56d8ce: with leading whitespace already removed, a match is either empty or
#           contains non-whitespace text.
#   a26812: "secs" is only removed for all-integer input, which returns before
#           this condition is reached.


def assert_parsed(text, expected, **kwargs):
    result = timeparse(text, **kwargs)
    assert result == expected
    assert type(result) is type(expected)


@pytest.mark.parametrize(
    "unit, multiplier",
    [
        *[(u, 604800) for u in ("w", "wk", "wks", "week", "weeks")],
        *[(u, 86400) for u in ("d", "dy", "dys", "day", "days")],
        *[(u, 3600) for u in ("h", "hr", "hrs", "hour", "hours")],
        *[(u, 60) for u in ("m", "min", "mins", "minute", "minutes")],
        *[(u, 1) for u in ("s", "sec", "secs", "second", "seconds")],
    ],
)
@pytest.mark.parametrize("template", ["2{}", "2 {}"])
def test_unit_aliases(template, unit, multiplier):
    assert_parsed(template.format(unit), 2 * multiplier)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1w2d3h4m5s", 788645),
        ("1 week, 2 days, 3 hours, 4 minutes, 5 seconds", 788645),
        ("1w / 2d / 3h / 4m / 5s", 788645),
        ("1 minute, 24 secs", 84),
        ("1m24s", 84),
        ("1h 5s", 3605),
        ("1w 30m", 606600),
        ("1H 30M", 5400),
        ("2 Days", 172800),
        ("  1h  30m  ", 5400),
        ("1h\n30m", 5400),
        ("90m", 5400),
        ("0s", 0),
    ],
)
def test_unit_combinations(text, expected):
    assert_parsed(text, expected)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1:24", 84),
        ("01:24", 84),
        ("99:00", 5940),
        (":22", 22),
        ("1:02:03", 3723),
        ("100:00:00", 360000),
        ("1:02:03:04", 93784),
        ("1-02:03:04", 93784),
        ("2 days, 4:13:20", 188000),
        ("1w 1d 1:02:03", 694923),
        ("1:24.5", 84.5),
        (":22.5", 22.5),
        ("1:02:03.5", 3723.5),
        ("1:02:03:04.5", 93784.5),
        ("1d 1:02:03.5", 90123.5),
    ],
)
def test_clock_formats(text, expected):
    assert_parsed(text, expected)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1.2 minutes", 72),
        ("4.1m", 246),
        ("1.5h", 5400),
        (".5m", 30),
        ("5.m", 300),
        ("1.5d", 129600),
        ("0.5w", 302400),
        ("1.999m", 119),
        ("-1.999m", -119),
        ("1.5m 2s", 92),
        ("1.5m 12s", 102),
        ("-1.5m 45s", -135),
        ("1.2 seconds", 1.2),
        ("1.0s", 1.0),
        ("1m 1.5s", 61.5),
        ("1.5m 1.5s", 91.5),
    ],
)
def test_decimal_values_and_return_types(text, expected):
    assert_parsed(text, expected)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("+1m", 60),
        ("-1m", -60),
        ("+ 1 minute", 60),
        ("  -  1 minute  ", -60),
        ("-1h30m", -5400),
        ("-1:24", -84),
        ("-:22", -22),
        ("-1-02:03:04", -93784),
        ("-1.5s", -1.5),
        ("-0s", 0),
    ],
)
def test_signs(text, expected):
    assert_parsed(text, expected)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1:30", 5400),
        ("-1:30", -5400),
        ("+1:30", 5400),
        ("1:30.0", 90.0),
        (":22", 22),
        ("1:02:03", 3723),
        ("1:02:03:04", 93784),
        ("90s", 90),
        ("5m", 300),
    ],
)
def test_minutes_granularity(text, expected):
    assert_parsed(text, expected, granularity="minutes")


@pytest.mark.parametrize("unset", ["weeks", "days", "hours"])
def test_interpret_as_minutes_treats_none_fields_as_unset(unset):
    mdict = {unset: None, "mins": "1", "secs": "24"}
    expected = {unset: None, "hours": "1", "mins": "24"}
    assert _interpret_as_minutes("1:24", mdict) == expected


@pytest.mark.parametrize("larger_unit", ["weeks", "days", "hours"])
def test_interpret_as_minutes_keeps_fields_with_larger_unit(larger_unit):
    mdict = {larger_unit: "2", "mins": "1", "secs": "24"}
    expected = dict(mdict)
    assert _interpret_as_minutes("1:24", mdict) == expected


def test_interpret_as_minutes_requires_minutes_value():
    mdict = {"mins": None, "secs": "22"}
    assert _interpret_as_minutes(":22", mdict) == {"mins": None, "secs": "22"}


def test_explicit_seconds_granularity():
    assert_parsed("1:30", 90, granularity="seconds")


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "+",
        "-",
        ",",
        "abc",
        "1",
        "1.5",
        "1y",
        "1 month",
        "1ms",
        "30s 1m",
        "1h 2h",
        "1m; 2s",
        "1m extra",
        "about 1m",
        "--1m",
        "+-1m",
        "1h -30m",
        "1:2",
        "1:234",
        "100:00",
        ":5",
        "1d 1:30",
        "1.2.3m",
        "1.2.3s",
        ".m",
        ".s",
        "1h 1.2.3s",
    ],
)
@pytest.mark.parametrize("granularity", ["seconds", "minutes"])
def test_unparseable_input_returns_none(text, granularity):
    assert timeparse(text, granularity=granularity) is None


@pytest.mark.parametrize("value", [None, 60, 1.5])
def test_non_string_input_raises_type_error(value):
    with pytest.raises(TypeError):
        timeparse(value)
