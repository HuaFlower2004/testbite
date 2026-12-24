import pytest

from timeparse import _interpret_as_minutes, timeparse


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
@pytest.mark.parametrize("template", ["2{}", "2 {}", "2 \t\n {}"])
def test_unit_aliases(template, unit, multiplier):
    assert_parsed(template.format(unit), 2 * multiplier)
    assert_parsed(template.format(unit.upper()), 2 * multiplier)


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1w2d3h4m5s", 788645),
        ("1 week, 2 days, 3 hours, 4 minutes, 5 seconds", 788645),
        ("1w / 2d / 3h / 4m / 5s", 788645),
        ("1w,2d,3h,4m,5s", 788645),
        ("1w/2d/3h/4m/5s", 788645),
        ("1w , 2d , 3h , 4m , 5s", 788645),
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
        ("10w", 6048000),
        ("10d", 864000),
        ("100h", 360000),
        ("100s", 100),
        ("1w,", 604800),
        ("1d/", 86400),
        ("1h ,", 3600),
        ("1m, ", 60),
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
        ("10:02:03:04", 871384),
        ("10-02:03:04", 871384),
        ("2 days, 4:13:20", 188000),
        ("1w 1d 1:02:03", 694923),
        ("1w, 1:02:03", 608523),
        ("1w/2d/1:02:03", 781323),
        ("1W 2D 1:02:03", 781323),
        ("1.5d 1:02:03", 133323),
        ("  1:24  ", 84),
        ("1:24\n", 84),
        ("1:24.5", 84.5),
        ("1:24.25", 84.25),
        (":22.5", 22.5),
        (":22.25", 22.25),
        ("1:02:03.5", 3723.5),
        ("1:02:03.25", 3723.25),
        ("1:02:03:04.5", 93784.5),
        ("1:02:03:04.25", 93784.25),
        ("1d 1:02:03.5", 90123.5),
        ("1.5w 1:02:03.5", 910923.5),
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
        ("1.001h 1.01m", 3664),
        ("1.5m 2s", 92),
        ("1.2 seconds", 1.2),
        ("1.0s", 1.0),
        ("1m 1.5s", 61.5),
        ("1.5m 1.5s", 91.5),
        ("1w 1d 1h 1m 1.5s", 694861.5),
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
        ("\t-\n1m", -60),
        ("-1h30m", -5400),
        ("-1:24", -84),
        ("-:22", -22),
        ("-1:02:03", -3723),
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
        (" 1:30 ", 5400),
        ("99:00", 356400),
        ("1:30.0", 90.0),
        (":22", 22),
        ("1:02:03", 3723),
        ("1:02:03:04", 93784),
        ("1d 1:02:03", 90123),
        ("90s", 90),
        ("5m", 300),
        ("1m 30s", 90),
    ],
)
def test_minutes_granularity(text, expected):
    assert_parsed(text, expected, granularity="minutes")


@pytest.mark.parametrize("granularity", ["seconds", "hours", ""])
def test_other_granularity_keeps_seconds(granularity):
    assert_parsed("1:30", 90, granularity=granularity)


@pytest.mark.parametrize("key", ["hours", "days", "weeks"])
def test_interpret_as_minutes_keeps_larger_units(key):
    mdict = {key: "2", "mins": "1", "secs": "24"}
    assert _interpret_as_minutes("1:24", dict(mdict)) == mdict


def test_interpret_as_minutes_shifts_when_larger_units_are_none():
    mdict = {"weeks": None, "days": None, "hours": None, "mins": "1", "secs": "24"}
    assert _interpret_as_minutes("1:24", mdict) == {
        "weeks": None,
        "days": None,
        "hours": "1",
        "mins": "24",
    }


@pytest.mark.parametrize("mdict", [{"secs": "24"}, {"mins": None, "secs": "24"}])
def test_interpret_as_minutes_requires_minutes(mdict):
    assert _interpret_as_minutes(":24", dict(mdict)) == mdict


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "+",
        "-",
        ",",
        "/",
        "abc",
        "1",
        "1.5",
        "1y",
        "1 month",
        "1ms",
        "30s 1m",
        "1h 2h",
        "1m; 2s",
        "1h|30m",
        "1h,,30m",
        "1h,/30m",
        ",1m",
        "5s,",
        "5s/",
        "1:24,",
        "1m extra",
        "about 1m",
        "--1m",
        "++1m",
        "+-1m",
        "*1m",
        ",1:24",
        "1h -30m",
        "1:2",
        "1:234",
        "100:00",
        ":5",
        ":123",
        "1:24.",
        "1:24_5",
        ":24_5",
        "1:02:03_5",
        "1:02:03:04_5",
        "1:2:03",
        "1:02:3",
        "1:002:03",
        "1:02:003",
        "1:2:03:04",
        "1-2:03:04",
        "1:02:3:04",
        "1:02:03:4",
        "1-02-03:04",
        "1/02:03:04",
        "1d 1:30",
        "1.2.3m",
        "1.2.3s",
        ".m",
        ".s",
        "..h 5s",
        "1h 1.2.3s",
        "1.2.3h 5s",
    ],
)
@pytest.mark.parametrize("granularity", ["seconds", "minutes"])
def test_unparseable_input_returns_none(text, granularity):
    assert timeparse(text, granularity=granularity) is None


@pytest.mark.parametrize("value", [None, 60, 1.5])
def test_non_string_input_raises_type_error(value):
    with pytest.raises(TypeError):
        timeparse(value)
