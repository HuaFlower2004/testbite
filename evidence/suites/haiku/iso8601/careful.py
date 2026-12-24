import datetime

import pytest

import iso8601

UTC = datetime.timezone.utc


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def test_public_api_names_exported():
    assert set(iso8601.__all__) == {"parse_date", "ParseError", "UTC", "FixedOffset"}


def test_utc_is_datetime_timezone_utc():
    assert iso8601.UTC is datetime.timezone.utc


def test_parse_error_is_value_error():
    assert issubclass(iso8601.ParseError, ValueError)


def test_parse_date_returns_datetime_instance():
    assert isinstance(iso8601.parse_date("2007-01-25T12:00:00Z"), datetime.datetime)


# ---------------------------------------------------------------------------
# Valid date formats (default timezone is UTC)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text, expected",
    [
        # Year only / year-month / date only
        ("2007", datetime.datetime(2007, 1, 1, tzinfo=UTC)),
        ("2007-01", datetime.datetime(2007, 1, 1, tzinfo=UTC)),
        ("2007-1", datetime.datetime(2007, 1, 1, tzinfo=UTC)),
        ("2007-01-25", datetime.datetime(2007, 1, 25, tzinfo=UTC)),
        ("20070125", datetime.datetime(2007, 1, 25, tzinfo=UTC)),
        # Hour-only and hour:minute precision
        ("2007-01-25T12Z", datetime.datetime(2007, 1, 25, 12, tzinfo=UTC)),
        ("2007-01-25T12:30Z", datetime.datetime(2007, 1, 25, 12, 30, tzinfo=UTC)),
        ("2007-01-25T1230Z", datetime.datetime(2007, 1, 25, 12, 30, tzinfo=UTC)),
        # Full precision, extended and basic
        ("2007-01-25T12:00:00Z", datetime.datetime(2007, 1, 25, 12, 0, 0, tzinfo=UTC)),
        ("20070125T120000Z", datetime.datetime(2007, 1, 25, 12, 0, 0, tzinfo=UTC)),
        ("2007-01-25T12:34:56Z", datetime.datetime(2007, 1, 25, 12, 34, 56, tzinfo=UTC)),
        # Space separator instead of T
        ("2007-01-25 12:00:00", datetime.datetime(2007, 1, 25, 12, 0, 0, tzinfo=UTC)),
        # No timezone -> default UTC
        ("2007-01-25T12:00:00", datetime.datetime(2007, 1, 25, 12, 0, 0, tzinfo=UTC)),
    ],
)
def test_parse_date_valid_formats(text, expected):
    result = iso8601.parse_date(text)
    assert result == expected
    assert result.utcoffset() == datetime.timedelta(0)


@pytest.mark.parametrize(
    "text, expected_microsecond",
    [
        ("2007-01-25T12:00:00.5Z", 500000),
        ("2007-01-25T12:00:00.123Z", 123000),
        ("2007-01-25T12:00:00.000001Z", 1),
        ("2007-01-25T12:00:00.999999Z", 999999),
        # Comma is an accepted fraction separator
        ("2007-01-25T12:00:00,5Z", 500000),
        ("2007-01-25T12:00:00,25Z", 250000),
        # Digits beyond microseconds are truncated, not rounded
        ("2007-01-25T12:00:00.1234567Z", 123456),
        ("2007-01-25T12:00:00.9999999Z", 999999),
        # No fraction -> zero microseconds
        ("2007-01-25T12:00:00Z", 0),
    ],
)
def test_fractional_seconds_to_microseconds(text, expected_microsecond):
    assert iso8601.parse_date(text).microsecond == expected_microsecond


def test_leap_day_in_leap_year_is_valid():
    assert iso8601.parse_date("2008-02-29").day == 29


# ---------------------------------------------------------------------------
# Timezone handling
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text, expected_offset, expected_name",
    [
        ("2007-01-25T12:00:00+01:00", datetime.timedelta(hours=1), "+01:00"),
        ("2007-01-25T12:00:00+0100", datetime.timedelta(hours=1), "+01:00"),
        ("2007-01-25T12:00:00+01", datetime.timedelta(hours=1), "+01:00"),
        ("2007-01-25T12:00:00-05:00", datetime.timedelta(hours=-5), "-05:00"),
        ("2007-01-25T12:00:00-0500", datetime.timedelta(hours=-5), "-05:00"),
        ("2007-01-25T12:00:00+05:30", datetime.timedelta(hours=5, minutes=30), "+05:30"),
        ("2007-01-25T12:00:00-03:30", datetime.timedelta(hours=-3, minutes=-30), "-03:30"),
        ("2007-01-25T12:00:00+00:00", datetime.timedelta(0), "+00:00"),
    ],
)
def test_explicit_offsets(text, expected_offset, expected_name):
    result = iso8601.parse_date(text)
    assert result.utcoffset() == expected_offset
    assert result.tzname() == expected_name


def test_z_suffix_is_utc():
    result = iso8601.parse_date("2007-01-25T12:00:00Z")
    assert result.tzinfo is iso8601.UTC


def test_offset_represents_same_instant_as_utc():
    local = iso8601.parse_date("2007-01-25T13:00:00+01:00")
    utc = iso8601.parse_date("2007-01-25T12:00:00Z")
    assert local == utc


def test_negative_offset_represents_same_instant_as_utc():
    local = iso8601.parse_date("2007-01-25T07:00:00-05:00")
    utc = iso8601.parse_date("2007-01-25T12:00:00Z")
    assert local == utc


def test_positive_offset_direction_is_correct():
    # +01:00 means local time is one hour ahead of UTC, so UTC is 11:00.
    result = iso8601.parse_date("2007-01-25T12:00:00+01:00")
    assert result.astimezone(iso8601.UTC).hour == 11


# ---------------------------------------------------------------------------
# Default timezone behaviour
# ---------------------------------------------------------------------------

def test_default_timezone_is_utc_for_naive_input():
    result = iso8601.parse_date("2007-01-25T12:00:00")
    assert result.tzinfo is not None
    assert result.utcoffset() == datetime.timedelta(0)


def test_default_timezone_none_returns_naive_datetime_for_time_string():
    result = iso8601.parse_date("2007-01-25T12:00:00", default_timezone=None)
    assert result.tzinfo is None
    assert result == datetime.datetime(2007, 1, 25, 12, 0, 0)


def test_default_timezone_none_returns_naive_datetime_for_date_only():
    result = iso8601.parse_date("2007-01-25", default_timezone=None)
    assert result.tzinfo is None


def test_default_timezone_none_still_honours_z_suffix():
    result = iso8601.parse_date("2007-01-25T12:00:00Z", default_timezone=None)
    assert result.tzinfo is not None
    assert result.utcoffset() == datetime.timedelta(0)


def test_default_timezone_none_still_honours_explicit_offset():
    result = iso8601.parse_date("2007-01-25T12:00:00+02:00", default_timezone=None)
    assert result.utcoffset() == datetime.timedelta(hours=2)


def test_custom_default_timezone_applied_when_missing():
    tz = iso8601.FixedOffset(2, 0, "+02:00")
    result = iso8601.parse_date("2007-01-25T12:00:00", default_timezone=tz)
    assert result.tzinfo is tz


def test_custom_default_timezone_overridden_by_explicit_offset():
    tz = iso8601.FixedOffset(2, 0, "+02:00")
    result = iso8601.parse_date("2007-01-25T12:00:00+01:00", default_timezone=tz)
    assert result.utcoffset() == datetime.timedelta(hours=1)


def test_custom_default_timezone_overridden_by_z_suffix():
    tz = iso8601.FixedOffset(2, 0, "+02:00")
    result = iso8601.parse_date("2007-01-25T12:00:00Z", default_timezone=tz)
    assert result.utcoffset() == datetime.timedelta(0)


# ---------------------------------------------------------------------------
# Invalid input must raise ParseError
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text",
    [
        "",
        "not a date",
        "2007/01/25",
        "2007-01-25T",
        "2007-13-01",          # month out of range
        "2007-00-10",          # month zero
        "2007-02-30",          # day out of range for month
        "2007-02-29",          # not a leap year
        "2007-01-32",          # day out of range
        "2007-01-25T25:00:00", # hour out of range
        "2007-01-25T12:60:00", # minute out of range
        "2007-01-25T12:00:60", # second out of range
        "200701",              # YYYYMM is explicitly disallowed
        "207-01-25",           # year must be four digits
        "2007-01-25T12:00:00+",
        "2007-01-25T12:00:00 UTC",
        "2007-01-25 ",
        "2007-01-25T12:00:00.Z",
    ],
)
def test_parse_date_rejects_invalid_strings(text):
    with pytest.raises(iso8601.ParseError):
        iso8601.parse_date(text)


@pytest.mark.parametrize("value", [None, 20070125, 3.14, b"2007-01-25"])
def test_parse_date_rejects_non_string_input(value):
    with pytest.raises(iso8601.ParseError):
        iso8601.parse_date(value)


def test_parse_error_message_contains_input_for_unparseable_string():
    with pytest.raises(iso8601.ParseError, match="not a date"):
        iso8601.parse_date("not a date")


# ---------------------------------------------------------------------------
# is_iso8601
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "text",
    [
        "2007",
        "2007-01",
        "2007-01-25",
        "20070125T120000Z",
        "2007-01-25T12:00:00+01:00",
    ],
)
def test_is_iso8601_true_for_valid_formats(text):
    assert iso8601.is_iso8601(text) is True


@pytest.mark.parametrize(
    "text",
    [
        "",
        "not a date",
        "2007/01/25",
        "200701",
        "2007-01-25T",
    ],
)
def test_is_iso8601_false_for_invalid_formats(text):
    assert iso8601.is_iso8601(text) is False


def test_is_iso8601_rejects_non_string_input():
    with pytest.raises(iso8601.ParseError):
        iso8601.is_iso8601(None)


# ---------------------------------------------------------------------------
# FixedOffset
# ---------------------------------------------------------------------------

def test_fixed_offset_returns_datetime_timezone():
    tz = iso8601.FixedOffset(1, 0, "+01:00")
    assert isinstance(tz, datetime.timezone)


def test_fixed_offset_positive_offset_and_name():
    tz = iso8601.FixedOffset(1, 0, "+01:00")
    dt = datetime.datetime(2007, 1, 25, tzinfo=tz)
    assert dt.utcoffset() == datetime.timedelta(hours=1)
    assert dt.tzname() == "+01:00"


def test_fixed_offset_negative_offset_with_minutes():
    tz = iso8601.FixedOffset(-5, -30, "-05:30")
    dt = datetime.datetime(2007, 1, 25, tzinfo=tz)
    assert dt.utcoffset() == datetime.timedelta(hours=-5, minutes=-30)
    assert dt.tzname() == "-05:30"


def test_fixed_offset_zero():
    tz = iso8601.FixedOffset(0, 0, "+00:00")
    dt = datetime.datetime(2007, 1, 25, tzinfo=tz)
    assert dt.utcoffset() == datetime.timedelta(0)


# ---------------------------------------------------------------------------
# parse_timezone (direct)
# ---------------------------------------------------------------------------

def test_parse_timezone_z_returns_utc():
    assert iso8601.parse_timezone({"timezone": "Z"}) is iso8601.UTC


def test_parse_timezone_missing_returns_default_utc():
    assert iso8601.parse_timezone({}) is iso8601.UTC


def test_parse_timezone_missing_returns_custom_default():
    tz = iso8601.FixedOffset(3, 0, "+03:00")
    assert iso8601.parse_timezone({}, default_timezone=tz) is tz


def test_parse_timezone_missing_returns_none_when_default_none():
    assert iso8601.parse_timezone({}, default_timezone=None) is None


def test_parse_timezone_positive_offset():
    matches = {
        "timezone": "+05:30",
        "tz_sign": "+",
        "tz_hour": "05",
        "tz_minute": "30",
    }
    tz = iso8601.parse_timezone(matches)
    assert tz.utcoffset(None) == datetime.timedelta(hours=5, minutes=30)


def test_parse_timezone_negative_offset_with_minutes():
    matches = {
        "timezone": "-03:30",
        "tz_sign": "-",
        "tz_hour": "03",
        "tz_minute": "30",
    }
    tz = iso8601.parse_timezone(matches)
    assert tz.utcoffset(None) == datetime.timedelta(hours=-3, minutes=-30)


def test_parse_timezone_hour_only_offset():
    matches = {
        "timezone": "+02",
        "tz_sign": "+",
        "tz_hour": "02",
    }
    tz = iso8601.parse_timezone(matches)
    assert tz.utcoffset(None) == datetime.timedelta(hours=2)
