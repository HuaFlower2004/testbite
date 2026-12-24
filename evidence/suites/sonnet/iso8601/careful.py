import datetime

import pytest

import iso8601

UTC = datetime.timezone.utc
DEFAULT_TZ = datetime.timezone(datetime.timedelta(hours=3), "DEFAULT")


def offset(hours=0, minutes=0):
    return datetime.timedelta(hours=hours, minutes=minutes)


def assert_parsed(result, fields, utc_offset=offset()):
    # Aware datetimes compare by instant, so check wall time and offset separately.
    assert result.replace(tzinfo=None) == datetime.datetime(*fields)
    assert result.utcoffset() == utc_offset


@pytest.mark.parametrize(
    "text, fields",
    [
        ("2007", (2007, 1, 1)),
        ("2007-03", (2007, 3, 1)),
        ("2007-3", (2007, 3, 1)),
        ("2007-12", (2007, 12, 1)),
        ("2007-03-25", (2007, 3, 25)),
        ("2007-3-5", (2007, 3, 5)),
        ("20070325", (2007, 3, 25)),
        ("2007-0325", (2007, 3, 25)),
        ("200703-25", (2007, 3, 25)),
        ("2008-02-29", (2008, 2, 29)),
        ("2000-02-29", (2000, 2, 29)),
        ("0001-01-01", (1, 1, 1)),
        ("9999-12-31", (9999, 12, 31)),
    ],
)
def test_parse_dates(text, fields):
    assert_parsed(iso8601.parse_date(text), fields)
    assert iso8601.is_iso8601(text) is True


@pytest.mark.parametrize(
    "text, fields",
    [
        ("2007-01-25T12", (2007, 1, 25, 12)),
        ("2007-01-25T12:34", (2007, 1, 25, 12, 34)),
        ("2007-01-25T1234", (2007, 1, 25, 12, 34)),
        ("2007-01-25T12:34:56", (2007, 1, 25, 12, 34, 56)),
        ("2007-01-25 12:34:56", (2007, 1, 25, 12, 34, 56)),
        ("2007-01-25T123456", (2007, 1, 25, 12, 34, 56)),
        ("20070125T123456", (2007, 1, 25, 12, 34, 56)),
        ("2007-1-5T12:34:56", (2007, 1, 5, 12, 34, 56)),
        ("2007-01-25T12:34:5", (2007, 1, 25, 12, 34, 5)),
        ("2007-01-25T00:00:00", (2007, 1, 25)),
        ("2007-01-25T23:59:59", (2007, 1, 25, 23, 59, 59)),
        ("2007-01-25T12:34:56.5", (2007, 1, 25, 12, 34, 56, 500000)),
        ("2007-01-25T12:34:56,5", (2007, 1, 25, 12, 34, 56, 500000)),
        ("20070125T123456.123456", (2007, 1, 25, 12, 34, 56, 123456)),
    ],
)
def test_parse_times(text, fields):
    assert_parsed(iso8601.parse_date(text), fields)
    assert iso8601.is_iso8601(text) is True


@pytest.mark.parametrize(
    "fraction, microsecond",
    [
        ("0", 0),
        ("1", 100000),
        ("01", 10000),
        ("001", 1000),
        ("123", 123000),
        ("000001", 1),
        ("999999", 999999),
        ("0000009", 0),
        ("1234567", 123456),
        ("9999999", 999999),
        ("999999999999", 999999),
    ],
)
def test_fraction_is_truncated_to_microseconds(fraction, microsecond):
    result = iso8601.parse_date(f"2007-01-25T12:34:56.{fraction}Z")
    assert_parsed(result, (2007, 1, 25, 12, 34, 56, microsecond))


def test_six_digit_fractions_are_exact():
    for value in range(0, 1000000, 37):
        result = iso8601.parse_date(f"2007-01-25T12:34:56.{value:06d}")
        assert result.microsecond == value


@pytest.mark.parametrize(
    "suffix, expected_offset, name",
    [
        ("+05", offset(5), "+05:00"),
        ("-08", offset(-8), "-08:00"),
        ("+0530", offset(5, 30), "+05:30"),
        ("+05:30", offset(5, 30), "+05:30"),
        ("-0330", -offset(3, 30), "-03:30"),
        ("-03:30", -offset(3, 30), "-03:30"),
        ("+00:45", offset(minutes=45), "+00:45"),
        ("-00:30", -offset(minutes=30), "-00:30"),
        ("+00:00", offset(), "+00:00"),
        ("-00:00", offset(), "-00:00"),
        ("+23:59", offset(23, 59), "+23:59"),
        ("-23:59", -offset(23, 59), "-23:59"),
    ],
)
@pytest.mark.parametrize("default", [UTC, DEFAULT_TZ, None])
def test_explicit_offset_overrides_default(suffix, expected_offset, name, default):
    result = iso8601.parse_date(
        f"2007-01-25T12:34:56{suffix}", default_timezone=default
    )
    assert_parsed(result, (2007, 1, 25, 12, 34, 56), expected_offset)
    assert result.tzname() == name


@pytest.mark.parametrize("default", [UTC, DEFAULT_TZ, None])
def test_z_means_utc_regardless_of_default(default):
    result = iso8601.parse_date("2007-01-25T12:00:00Z", default_timezone=default)
    assert result.tzinfo is UTC
    assert_parsed(result, (2007, 1, 25, 12))


@pytest.mark.parametrize("text", ["2007-01-25", "2007-01-25T12:00:00"])
def test_default_timezone(text):
    assert iso8601.parse_date(text).tzinfo is UTC
    assert iso8601.parse_date(text, default_timezone=DEFAULT_TZ).tzinfo is DEFAULT_TZ
    assert iso8601.parse_date(text, DEFAULT_TZ).tzinfo is DEFAULT_TZ
    assert iso8601.parse_date(text, default_timezone=None).tzinfo is None


@pytest.mark.parametrize(
    "text",
    [
        "",
        "garbage",
        "07",
        "207",
        "20070",
        "200701",
        "2007012",
        "12007-01-25",
        "+2007-01-25",
        "2007-",
        "2007-01-",
        "2007/01/25",
        "2007-W04",
        " 2007-01-25",
        "2007-01-25 ",
        "x2007-01-25",
        "2007-01-25x",
        "2007-01-25Z",
        "2007-01-25+01:00",
        "2007-01-25T",
        "2007-01-25T1",
        "2007-01-25t12:00",
        "2007-01-25_12:00",
        "2007-01-25  12:00",
        "2007-01-25T12:00z",
        "2007-01-25T12:00:00.",
        "2007-01-25T12:00:00,",
        "2007-01-25T12:00:00;5",
        "2007-01-25T12:00:00+",
        "2007-01-25T12:00:00+1",
        "2007-01-25T12:00:00+1:00",
        "2007-01-25T12:00:00+01:0",
        "2007-01-25T12:00:00+01:000",
        "2007-01-25T12:00:00Z+01:00",
        "2007-01-25T12:00:00 Z",
        "\u0662\u0660\u0660\u0667-01-25",
    ],
)
def test_malformed_strings(text):
    assert iso8601.is_iso8601(text) is False
    with pytest.raises(iso8601.ParseError):
        iso8601.parse_date(text)


@pytest.mark.parametrize(
    "text",
    [
        "0000-01-01",
        "2007-00-01",
        "2007-13-01",
        "2007-01-00",
        "2007-01-32",
        "2007-04-31",
        "2007-02-29",
        "1900-02-29",
        "2007-01-25T24:00:00",
        "2007-01-25T12:60:00",
        "2007-01-25T12:00:60",
        "2007-01-25T12:00:00+24:00",
        "2007-01-25T12:00:00-24:00",
    ],
)
def test_well_formed_but_out_of_range(text):
    # is_iso8601 checks only the format, not the values.
    assert iso8601.is_iso8601(text) is True
    with pytest.raises(iso8601.ParseError):
        iso8601.parse_date(text)


@pytest.mark.parametrize("value", [None, 2007, b"2007-01-25", ["2007"]])
def test_non_string_input(value):
    with pytest.raises(iso8601.ParseError):
        iso8601.parse_date(value)
    with pytest.raises(iso8601.ParseError):
        iso8601.is_iso8601(value)


def test_parse_error_is_value_error():
    assert issubclass(iso8601.ParseError, ValueError)


def test_parse_error_message_includes_input():
    with pytest.raises(iso8601.ParseError, match="not-a-date"):
        iso8601.parse_date("not-a-date")


def test_public_api():
    assert set(iso8601.__all__) == {"parse_date", "ParseError", "UTC", "FixedOffset"}
    assert iso8601.UTC is UTC


@pytest.mark.parametrize(
    "hours, minutes, expected",
    [
        (0, 0, offset()),
        (5, 30, offset(5, 30)),
        (-5, -30, -offset(5, 30)),
        (1.5, 0, offset(1, 30)),
        (0, 1.5, datetime.timedelta(seconds=90)),
    ],
)
def test_fixed_offset(hours, minutes, expected):
    zone = iso8601.FixedOffset(hours, minutes, "custom")
    assert zone.utcoffset(None) == expected
    assert zone.tzname(None) == "custom"


def test_parse_timezone_without_timezone():
    assert iso8601.parse_timezone({}) is UTC
    assert iso8601.parse_timezone({}, default_timezone=DEFAULT_TZ) is DEFAULT_TZ
    assert iso8601.parse_timezone({}, default_timezone=None) is None


def test_parse_timezone_z():
    assert iso8601.parse_timezone({"timezone": "Z"}, default_timezone=None) is UTC


@pytest.mark.parametrize(
    "sign, expected, name",
    [("+", offset(2), "+02:00"), ("-", offset(-2), "-02:00")],
)
def test_parse_timezone_without_minutes(sign, expected, name):
    zone = iso8601.parse_timezone(
        {"timezone": f"{sign}02", "tz_sign": sign, "tz_hour": "02"}
    )
    assert zone.utcoffset(None) == expected
    assert zone.tzname(None) == name
