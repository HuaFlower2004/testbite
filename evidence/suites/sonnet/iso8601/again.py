import datetime
import re

import pytest

import iso8601

UTC = datetime.timezone.utc


def offset(hours=0, minutes=0):
    return datetime.timezone(datetime.timedelta(hours=hours, minutes=minutes))


@pytest.mark.parametrize(
    ("datestring", "expected"),
    [
        ("2007", datetime.datetime(2007, 1, 1)),
        ("2007-03", datetime.datetime(2007, 3, 1)),
        ("2007-3", datetime.datetime(2007, 3, 1)),
        ("2007-03-25", datetime.datetime(2007, 3, 25)),
        ("2007-3-5", datetime.datetime(2007, 3, 5)),
        ("20070325", datetime.datetime(2007, 3, 25)),
        ("2007-0325", datetime.datetime(2007, 3, 25)),
        ("200703-25", datetime.datetime(2007, 3, 25)),
        ("200703-5", datetime.datetime(2007, 3, 5)),
        ("2007-03-25T14", datetime.datetime(2007, 3, 25, 14)),
        ("2007-03-25T14:30", datetime.datetime(2007, 3, 25, 14, 30)),
        ("2007-03-25T1430", datetime.datetime(2007, 3, 25, 14, 30)),
        ("2007-03-25T14:30:45", datetime.datetime(2007, 3, 25, 14, 30, 45)),
        ("2007-03-25T143045", datetime.datetime(2007, 3, 25, 14, 30, 45)),
        ("2007-03-25T14:3045", datetime.datetime(2007, 3, 25, 14, 30, 45)),
        ("2007-03-25T1430:45", datetime.datetime(2007, 3, 25, 14, 30, 45)),
        ("20070325T143045", datetime.datetime(2007, 3, 25, 14, 30, 45)),
        ("2007-03-25 14:30:45", datetime.datetime(2007, 3, 25, 14, 30, 45)),
        ("2007-03-25T14:30:5", datetime.datetime(2007, 3, 25, 14, 30, 5)),
        # Minutes are optional, so these trailing digits are read as seconds.
        ("2007-03-25T143", datetime.datetime(2007, 3, 25, 14, 0, 3)),
        ("2007-03-25T14:3", datetime.datetime(2007, 3, 25, 14, 0, 3)),
        ("2007-03-25T14:30.5", datetime.datetime(2007, 3, 25, 14, 0, 30, 500000)),
        ("2008-02-29", datetime.datetime(2008, 2, 29)),
        ("0001-01-01", datetime.datetime(1, 1, 1)),
        ("9999-12-31T23:59:59", datetime.datetime(9999, 12, 31, 23, 59, 59)),
    ],
)
def test_parse_date_components(datestring, expected):
    result = iso8601.parse_date(datestring)

    assert result == expected.replace(tzinfo=UTC)
    assert result.tzinfo is iso8601.UTC


@pytest.mark.parametrize(
    ("fraction", "microsecond"),
    [
        (".1", 100000),
        (",5", 500000),
        (".000001", 1),
        (".000249", 249),
        (".000251", 251),
        (".123456", 123456),
        (".1234567", 123456),
        (".9999999", 999999),
        (".99999999999999999999", 999999),
        (".0000009", 0),
    ],
)
def test_parse_date_fraction_is_truncated_to_microseconds(fraction, microsecond):
    result = iso8601.parse_date(f"2007-03-25T14:30:45{fraction}Z")

    assert result == datetime.datetime(2007, 3, 25, 14, 30, 45, microsecond, UTC)


@pytest.mark.parametrize(
    ("suffix", "delta", "name"),
    [
        ("+05:30", datetime.timedelta(hours=5, minutes=30), "+05:30"),
        ("+0530", datetime.timedelta(hours=5, minutes=30), "+05:30"),
        ("+05", datetime.timedelta(hours=5), "+05:00"),
        ("-05", -datetime.timedelta(hours=5), "-05:00"),
        ("+14:00", datetime.timedelta(hours=14), "+14:00"),
        ("-08:00", -datetime.timedelta(hours=8), "-08:00"),
        ("-0330", -datetime.timedelta(hours=3, minutes=30), "-03:30"),
        ("-00:45", -datetime.timedelta(minutes=45), "-00:45"),
        ("+00:00", datetime.timedelta(0), "+00:00"),
        ("-00:00", datetime.timedelta(0), "-00:00"),
    ],
)
@pytest.mark.parametrize("time", ["14", "14:30", "14:30:00"])
def test_parse_date_numeric_timezone(time, suffix, delta, name):
    result = iso8601.parse_date(f"2007-03-25T{time}{suffix}")

    assert result.hour == 14
    assert result.utcoffset() == delta
    assert result.tzname() == name


@pytest.mark.parametrize("default", [None, offset(3)])
def test_explicit_z_overrides_default_timezone(default):
    result = iso8601.parse_date("2007-03-25T14:30Z", default_timezone=default)

    assert result.tzinfo is iso8601.UTC


def test_explicit_offset_overrides_default_timezone():
    result = iso8601.parse_date("2007-03-25T14:30+02:00", default_timezone=offset(-7))

    assert result.utcoffset() == datetime.timedelta(hours=2)


def test_default_timezone_applied_when_missing():
    default = offset(3)

    result = iso8601.parse_date("2007-03-25T14:30", default_timezone=default)

    assert result.tzinfo is default


def test_default_timezone_none_gives_naive_datetime():
    result = iso8601.parse_date("2007-03-25T14:30", default_timezone=None)

    assert result == datetime.datetime(2007, 3, 25, 14, 30)
    assert result.tzinfo is None


def test_parse_timezone_defaults():
    assert iso8601.iso8601.parse_timezone({}) is UTC if hasattr(
        iso8601, "iso8601"
    ) else iso8601.parse_timezone({}) is UTC


@pytest.mark.parametrize(
    ("matches", "delta"),
    [
        ({"tz_sign": "+", "tz_hour": "05"}, datetime.timedelta(hours=5)),
        ({"tz_sign": "+", "tz_minute": "30"}, datetime.timedelta(minutes=30)),
    ],
)
def test_parse_timezone_missing_parts_are_zero(matches, delta):
    module = getattr(iso8601, "iso8601", iso8601)

    result = module.parse_timezone({"timezone": "+", **matches})

    assert result.utcoffset(None) == delta


MALFORMED = [
    "",
    "not a date",
    "07-03-25",
    "20077",
    "200703",
    "2007/03/25",
    "2007-W12",
    "2007-03-025",
    "2007-03-250",
    "2007-03T14:30",
    "2007-03-25T",
    "2007-03-25T1",
    "2007-03-25T14.5",
    "2007-03-25t14:30",
    "2007-03-25_14:30",
    "2007-03-25T14:30z",
    "2007-03-25T14:30:045",
    "2007-03-25T14:30:45.",
    "2007-03-25T14:30:45x5",
    "2007-03-25T14:30:45+5",
    "2007-03-25T14:30:45+005",
    "2007-03-25T14:30:45+05:3",
    "2007-03-25T14:30:45+05:300",
    "2007-03-25T14:30:45*05:00",
    "2007-03-25T14:30:45 Z",
    "2007-03-25T14:30:45Zjunk",
    " 2007-03-25",
    "2007-03-25 ",
    "2007-03-25Z",
    "2007-03-25+05:00",
    "\uff12\uff10\uff10\uff17-03-25",
]


@pytest.mark.parametrize("datestring", MALFORMED)
def test_parse_date_rejects_malformed_strings(datestring):
    message = f"Unable to parse date string {datestring!r}"

    with pytest.raises(iso8601.ParseError, match=re.escape(message)):
        iso8601.parse_date(datestring)


OUT_OF_RANGE = [
    "0000-01-01",
    "2007-00-01",
    "2007-003",  # read as month 0, day 03
    "2007-13-01",
    "2007-01-00",
    "2007-02-29",
    "2007-04-31",
    "2007-01-01T24:00",
    "2007-01-01T23:60",
    "2007-01-01T23:59:60",
    "2007-01-01T12:00+24:00",
]


@pytest.mark.parametrize("datestring", OUT_OF_RANGE)
def test_parse_date_rejects_out_of_range_values(datestring):
    with pytest.raises(iso8601.ParseError):
        iso8601.parse_date(datestring)


@pytest.mark.parametrize("value", [None, 2007, b"2007-03-25"])
@pytest.mark.parametrize("function", [iso8601.parse_date, iso8601.is_iso8601])
def test_non_string_input_raises_parse_error(function, value):
    with pytest.raises(iso8601.ParseError):
        function(value)


def test_parse_error_is_value_error():
    assert issubclass(iso8601.ParseError, ValueError)


@pytest.mark.parametrize(
    "datestring",
    ["2007", "2007-03", "20070325", "2007-03-25T14:30:45.5+05:30"],
)
def test_is_iso8601_accepts_valid_formats(datestring):
    assert iso8601.is_iso8601(datestring) is True


@pytest.mark.parametrize("datestring", MALFORMED)
def test_is_iso8601_rejects_malformed_strings(datestring):
    assert iso8601.is_iso8601(datestring) is False


@pytest.mark.parametrize("datestring", OUT_OF_RANGE)
def test_is_iso8601_checks_format_only(datestring):
    assert iso8601.is_iso8601(datestring) is True


def test_fixed_offset():
    result = iso8601.FixedOffset(-2, -30, "custom")

    assert result.utcoffset(None) == -datetime.timedelta(hours=2, minutes=30)
    assert result.tzname(None) == "custom"


def test_utc_constant():
    assert iso8601.UTC is UTC


def test_public_names():
    module = getattr(iso8601, "iso8601", iso8601)

    assert set(module.__all__) == {"parse_date", "ParseError", "UTC", "FixedOffset"}
