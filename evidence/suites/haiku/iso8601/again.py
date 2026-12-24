import datetime

import pytest

import iso8601

UTC = datetime.timezone.utc


# --- Valid date parsing -----------------------------------------------------

@pytest.mark.parametrize(
    "datestring, expected",
    [
        ("2007-01-25T12:00:00Z", datetime.datetime(2007, 1, 25, 12, 0, 0, tzinfo=UTC)),
        ("2007-01-25T12:00:00+00:00", datetime.datetime(2007, 1, 25, 12, 0, 0, tzinfo=UTC)),
        ("2007", datetime.datetime(2007, 1, 1, tzinfo=UTC)),
        ("2007-01", datetime.datetime(2007, 1, 1, tzinfo=UTC)),
        ("2007-01-25", datetime.datetime(2007, 1, 25, tzinfo=UTC)),
        ("20070125", datetime.datetime(2007, 1, 25, tzinfo=UTC)),
        ("2007-1-5", datetime.datetime(2007, 1, 5, tzinfo=UTC)),
        ("2007-01-25T12Z", datetime.datetime(2007, 1, 25, 12, 0, 0, tzinfo=UTC)),
        ("2007-01-25T12:00Z", datetime.datetime(2007, 1, 25, 12, 0, 0, tzinfo=UTC)),
        ("2007-01-25T1200Z", datetime.datetime(2007, 1, 25, 12, 0, 0, tzinfo=UTC)),
        ("2007-01-25T12", datetime.datetime(2007, 1, 25, 12, 0, 0, tzinfo=UTC)),
        ("2007-01-25 12:00:00Z", datetime.datetime(2007, 1, 25, 12, 0, 0, tzinfo=UTC)),
        ("20070125T120000Z", datetime.datetime(2007, 1, 25, 12, 0, 0, tzinfo=UTC)),
        ("2007-01-25T23:59:59Z", datetime.datetime(2007, 1, 25, 23, 59, 59, tzinfo=UTC)),
        ("2000-02-29T00:00:00Z", datetime.datetime(2000, 2, 29, 0, 0, 0, tzinfo=UTC)),
        ("2007-01-25T00:00:00Z", datetime.datetime(2007, 1, 25, 0, 0, 0, tzinfo=UTC)),
        ("9999-12-31T23:59:59Z", datetime.datetime(9999, 12, 31, 23, 59, 59, tzinfo=UTC)),
    ],
)
def test_parse_valid_strings(datestring, expected):
    result = iso8601.parse_date(datestring)
    assert isinstance(result, datetime.datetime)
    assert result == expected


@pytest.mark.parametrize(
    "datestring, expected_microsecond",
    [
        ("2007-01-25T12:00:00.5Z", 500000),
        ("2007-01-25T12:00:00,25Z", 250000),
        ("2007-01-25T12:00:00.123Z", 123000),
        ("2007-01-25T12:00:00.123456Z", 123456),
        ("2007-01-25T12:00:00.1234569Z", 123456),  # truncated, not rounded
        ("2007-01-25T12:00:00.000001Z", 1),
        ("2007-01-25T12:00:00.9999995Z", 999999),  # truncated, not rounded up
        ("2007-01-25T12:00:00Z", 0),               # no fraction gives zero
    ],
)
def test_fractional_seconds(datestring, expected_microsecond):
    result = iso8601.parse_date(datestring)
    assert result.microsecond == expected_microsecond
    assert result.second == 0


def test_fractional_seconds_with_offset():
    result = iso8601.parse_date("2007-01-25T12:00:00.5-05:00")
    assert result.microsecond == 500000
    assert result.utcoffset() == datetime.timedelta(hours=-5)


def test_fields_parsed_correctly():
    result = iso8601.parse_date("2007-03-04T05:06:07Z")
    assert (result.year, result.month, result.day) == (2007, 3, 4)
    assert (result.hour, result.minute, result.second) == (5, 6, 7)


def test_date_only_fields_default_to_midnight():
    result = iso8601.parse_date("2007-03-04")
    assert (result.hour, result.minute, result.second, result.microsecond) == (0, 0, 0, 0)


def test_year_only_fields_default_to_january_first():
    result = iso8601.parse_date("2007")
    assert (result.year, result.month, result.day) == (2007, 1, 1)


# --- Timezone handling -------------------------------------------------------

@pytest.mark.parametrize(
    "datestring, expected_offset",
    [
        ("2007-01-25T12:00:00+02:00", datetime.timedelta(hours=2)),
        ("2007-01-25T12:00:00-05:30", datetime.timedelta(hours=-5, minutes=-30)),
        ("2007-01-25T12:00:00+0530", datetime.timedelta(hours=5, minutes=30)),
        ("2007-01-25T12:00:00-05", datetime.timedelta(hours=-5)),
        ("2007-01-25T12:00:00+14:00", datetime.timedelta(hours=14)),
        ("2007-01-25T12:00:00+23:59", datetime.timedelta(hours=23, minutes=59)),
        ("2007-01-25T12:00:00-23:59", datetime.timedelta(hours=-23, minutes=-59)),
        ("2007-01-25T12:00:00+00:00", datetime.timedelta(0)),
    ],
)
def test_explicit_offsets(datestring, expected_offset):
    result = iso8601.parse_date(datestring)
    assert result.utcoffset() == expected_offset


def test_z_returns_utc_timezone():
    result = iso8601.parse_date("2007-01-25T12:00:00Z")
    assert result.tzinfo == UTC
    assert result.utcoffset() == datetime.timedelta(0)


def test_z_is_aware_even_when_default_is_none():
    result = iso8601.parse_date("2007-01-25T12:00:00Z", default_timezone=None)
    assert result.utcoffset() == datetime.timedelta(0)


def test_offset_tzname_matches_description():
    result = iso8601.parse_date("2007-01-25T12:00:00-05:30")
    assert result.tzname() == "-05:30"


def test_positive_offset_tzname_matches_description():
    result = iso8601.parse_date("2007-01-25T12:00:00+0530")
    assert result.tzname() == "+05:30"


def test_hour_only_offset_tzname_includes_minutes():
    result = iso8601.parse_date("2007-01-25T12:00:00-05")
    assert result.tzname() == "-05:00"


def test_zero_offset_tzname_is_described_not_utc():
    result = iso8601.parse_date("2007-01-25T12:00:00+00:00")
    assert result.tzname() == "+00:00"


def test_utc_tzname():
    result = iso8601.parse_date("2007-01-25T12:00:00Z")
    assert result.tzname() == "UTC"


def test_default_timezone_is_utc_when_no_zone_given():
    result = iso8601.parse_date("2007-01-25T12:00:00")
    assert result.utcoffset() == datetime.timedelta(0)


def test_custom_default_timezone_applied_when_no_zone_given():
    tz = iso8601.FixedOffset(1, 0, "CET")
    result = iso8601.parse_date("2007-01-25", default_timezone=tz)
    assert result.utcoffset() == datetime.timedelta(hours=1)


def test_custom_default_timezone_applied_to_time_without_zone():
    tz = iso8601.FixedOffset(-3, 0, "BRT")
    result = iso8601.parse_date("2007-01-25T08", default_timezone=tz)
    assert result.utcoffset() == datetime.timedelta(hours=-3)
    assert result.hour == 8


def test_explicit_zone_overrides_default_timezone():
    tz = iso8601.FixedOffset(1, 0, "CET")
    result = iso8601.parse_date("2007-01-25T12:00:00Z", default_timezone=tz)
    assert result.utcoffset() == datetime.timedelta(0)


def test_explicit_offset_overrides_default_timezone():
    tz = iso8601.FixedOffset(1, 0, "CET")
    result = iso8601.parse_date("2007-01-25T12:00:00-05:00", default_timezone=tz)
    assert result.utcoffset() == datetime.timedelta(hours=-5)


def test_default_timezone_none_returns_naive_datetime():
    result = iso8601.parse_date("2007-01-25T12:00:00", default_timezone=None)
    assert result.tzinfo is None
    assert result.utcoffset() is None


def test_default_timezone_none_date_only_is_naive():
    result = iso8601.parse_date("2007-01-25", default_timezone=None)
    assert result.tzinfo is None


def test_default_timezone_none_with_explicit_zone_is_aware():
    result = iso8601.parse_date("2007-01-25T12:00:00+01:00", default_timezone=None)
    assert result.utcoffset() == datetime.timedelta(hours=1)


# --- Invalid input ----------------------------------------------------------

@pytest.mark.parametrize(
    "datestring",
    [
        "",
        "not a date",
        "2007/01/25",
        "2007-13-01",            # month out of range
        "2007-00-10",            # month zero
        "2007-02-30",            # day out of range for month
        "2007-01-32",            # day out of range
        "2007-01-00",            # day zero
        "2007-01-25T24:00:00Z",  # hour out of range
        "2007-01-25T12:60:00Z",  # minute out of range
        "2007-01-25T12:00:60Z",  # second out of range
        "0000-01-01",            # year zero is not a valid datetime
        "200701",                # YYYYMM is explicitly disallowed
        "2007-01-25T12:00:00Z ",  # trailing space
        " 2007-01-25",           # leading space
        "2007-01-25T12:00:00+0",  # incomplete offset
        "2007-01-25T12:00:00+24:00",  # offset of 24 hours or more is invalid
        "2007-01-25T12:00:00 Z",  # space before Z
        "2007-01-25T12:00:00z",   # lowercase z is not accepted
        "2007-01-25t12:00:00Z",   # lowercase t is not accepted
        "2007-01-25T12:00:00.Z",  # fraction separator without digits
        "2007-01T12:00Z",         # time without a day
        "2007-01-25T12:00:00Z extra",  # trailing garbage
    ],
)
def test_parse_invalid_strings_raise_parse_error(datestring):
    with pytest.raises(iso8601.ParseError):
        iso8601.parse_date(datestring)


def test_parse_error_is_value_error_subclass():
    assert issubclass(iso8601.ParseError, ValueError)
    with pytest.raises(ValueError):
        iso8601.parse_date("garbage")


def test_non_string_input_raises_parse_error():
    with pytest.raises(iso8601.ParseError):
        iso8601.parse_date(None)
    with pytest.raises(iso8601.ParseError):
        iso8601.parse_date(20070125)


# --- is_iso8601 -------------------------------------------------------------

@pytest.mark.parametrize(
    "datestring",
    [
        "2007-01-25T12:00:00Z",
        "2007-01-25",
        "2007-01",
        "2007",
        "20070125",
        "2007-01-25T12:00:00+05:30",
        "2007-01-25 12:00:00",
        "2007-01-25T12:00:00.123Z",
    ],
)
def test_is_iso8601_true_for_valid_formats(datestring):
    assert iso8601.is_iso8601(datestring) is True


@pytest.mark.parametrize(
    "datestring",
    [
        "",
        "not a date",
        "2007/01/25",
        "200701",
        "2007-01-25T12:00:00Z ",
        "2007-01-25t12:00:00Z",
        "2007-01T12:00Z",
    ],
)
def test_is_iso8601_false_for_invalid_formats(datestring):
    assert iso8601.is_iso8601(datestring) is False


def test_is_iso8601_does_not_validate_ranges():
    # The regex checks shape only; range validation happens in parse_date.
    assert iso8601.is_iso8601("2007-13-45") is True
    with pytest.raises(iso8601.ParseError):
        iso8601.parse_date("2007-13-45")


def test_is_iso8601_does_not_validate_offset_range():
    assert iso8601.is_iso8601("2007-01-25T12:00:00+24:00") is True
    with pytest.raises(iso8601.ParseError):
        iso8601.parse_date("2007-01-25T12:00:00+24:00")


def test_is_iso8601_non_string_raises_parse_error():
    with pytest.raises(iso8601.ParseError):
        iso8601.is_iso8601(None)


# --- Helpers and public API -------------------------------------------------

def test_fixed_offset_returns_timezone_with_offset_and_name():
    tz = iso8601.FixedOffset(2, 30, "+02:30")
    assert isinstance(tz, datetime.timezone)
    assert tz.utcoffset(None) == datetime.timedelta(hours=2, minutes=30)
    assert tz.tzname(None) == "+02:30"


def test_fixed_offset_negative():
    tz = iso8601.FixedOffset(-5, -30, "-05:30")
    assert tz.utcoffset(None) == datetime.timedelta(hours=-5, minutes=-30)
    assert tz.tzname(None) == "-05:30"


def test_fixed_offset_zero():
    tz = iso8601.FixedOffset(0, 0, "+00:00")
    assert tz.utcoffset(None) == datetime.timedelta(0)


def test_utc_constant_is_datetime_utc():
    assert iso8601.UTC == datetime.timezone.utc


def test_parse_timezone_defaults():
    assert iso8601.parse_timezone({}) == UTC
    assert iso8601.parse_timezone({}, default_timezone=None) is None


def test_parse_timezone_default_is_returned_as_given():
    tz = iso8601.FixedOffset(4, 0, "GST")
    assert iso8601.parse_timezone({}, default_timezone=tz) is tz


def test_parse_timezone_z():
    assert iso8601.parse_timezone({"timezone": "Z"}) == UTC


def test_parse_timezone_offset():
    tz = iso8601.parse_timezone(
        {"timezone": "+03:00", "tz_sign": "+", "tz_hour": "03", "tz_minute": "00"}
    )
    assert tz.utcoffset(None) == datetime.timedelta(hours=3)
    assert tz.tzname(None) == "+03:00"


def test_parse_timezone_negative_offset():
    tz = iso8601.parse_timezone(
        {"timezone": "-02:15", "tz_sign": "-", "tz_hour": "02", "tz_minute": "15"}
    )
    assert tz.utcoffset(None) == datetime.timedelta(hours=-2, minutes=-15)
    assert tz.tzname(None) == "-02:15"


def test_module_exports():
    for name in ("parse_date", "ParseError", "UTC", "FixedOffset"):
        assert name in iso8601.__all__
        assert hasattr(iso8601, name)
