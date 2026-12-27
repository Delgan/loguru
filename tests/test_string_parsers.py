import datetime
import locale
import time

import pytest

from loguru import _string_parsers


@pytest.mark.parametrize(
    ("size", "expected"),
    [
        ("1 b", 0.125),
        ("1 B", 1),
        ("1 KB", 1e3),
        ("1 MB", 1e6),
        ("1 GB", 1e9),
        ("1 TB", 1e12),
        ("1 PB", 1e15),
        ("1 EB", 1e18),
        ("1 ZB", 1e21),
        ("1 YB", 1e24),
        ("1 KiB", 1024),
        ("1 Mib", 131072),
        ("1.5 B", 1.5),
        ("1.5e1 KB", 15000),
        ("1.5 KiB", 1536),
        # Specific edge cases due to E being both an exponent marker and a unit prefix.
        ("1.5e1EB", 1.5e19),
        ("1e-1EB", 1e17),
        ("1EB", 1e18),
        ("1EiB", 1024**6),
    ],
)
def test_parse_size(size, expected):
    assert _string_parsers.parse_size(size) == expected


@pytest.mark.parametrize("size", ["1 iB", "100iB", "100ib", "100IB"])
def test_parse_size_rejects_standalone_binary_prefix(size):
    assert _string_parsers.parse_size(size) is None


@pytest.mark.parametrize(
    ("aliases", "expected"),
    [
        ("y year years", datetime.timedelta(days=365)),
        ("month months", datetime.timedelta(days=30, hours=10)),
        ("w week weeks", datetime.timedelta(weeks=1)),
        ("d day days", datetime.timedelta(days=1)),
        ("h hour hours", datetime.timedelta(hours=1)),
        ("min mins minute minutes", datetime.timedelta(minutes=1)),
        ("s sec secs second seconds", datetime.timedelta(seconds=1)),
        ("ms millisecond milliseconds", datetime.timedelta(milliseconds=1)),
        ("us microsecond microseconds", datetime.timedelta(microseconds=1)),
    ],
)
def test_parse_duration_units(aliases, expected):
    for unit in aliases.split():
        assert _string_parsers.parse_duration("1 " + unit) == expected


def test_parse_duration_multiple_units():
    duration = datetime.timedelta(hours=1, minutes=49, seconds=30)
    assert _string_parsers.parse_duration("+1.5 H, 2e1 MIN-30s") == duration


def test_parse_duration_pathological_pattern():
    start = time.perf_counter()
    result = _string_parsers.parse_duration("1" + "e" * 200000 + "!")
    end = time.perf_counter()
    assert result is None
    assert end - start < 1.0


def test_parse_duration_long_value_run():
    start = time.perf_counter()
    result = _string_parsers.parse_duration("1" * 30000)
    end = time.perf_counter()
    assert result is None
    assert end - start < 1.0


@pytest.mark.parametrize(
    ("frequency", "start", "expected"),
    [
        ("hourly", datetime.datetime(2024, 1, 31, 23, 59, 59, 1), datetime.datetime(2024, 2, 1)),
        ("daily", datetime.datetime(2024, 2, 28, 23, 59, 59, 1), datetime.datetime(2024, 2, 29)),
        ("weekly", datetime.datetime(2024, 6, 2, 23, 59, 59, 1), datetime.datetime(2024, 6, 3)),
        ("weekly", datetime.datetime(2024, 6, 3), datetime.datetime(2024, 6, 10)),
        ("monthly", datetime.datetime(2024, 1, 31, 23, 59, 59, 1), datetime.datetime(2024, 2, 1)),
        ("monthly", datetime.datetime(2024, 12, 15, 12, 34, 56, 1), datetime.datetime(2025, 1, 1)),
        ("yearly", datetime.datetime(2024, 2, 29, 12, 34, 56, 1), datetime.datetime(2025, 1, 1)),
    ],
)
def test_parse_frequency(frequency, start, expected):
    assert _string_parsers.parse_frequency(frequency)(start) == expected


@pytest.mark.parametrize(
    ("day", "expected"),
    [
        ("monday", 0),
        ("tuesday", 1),
        ("wednesday", 2),
        ("thursday", 3),
        ("friday", 4),
        ("saturday", 5),
        ("sunday", 6),
    ],
)
def test_parse_day(day, expected):
    assert _string_parsers.parse_day(day) == expected
    assert _string_parsers.parse_day("W%d" % expected) == expected


@pytest.mark.parametrize(
    ("day", "expected"),
    [("w\u00b2", None), ("w\u0966", 0), ("w\u0967", 1)],
)
def test_parse_day_non_ascii_digits(day, expected):
    assert _string_parsers.parse_day(day) == expected


@pytest.mark.parametrize(
    ("time", "expected"),
    [
        ("23", datetime.time(23)),
        ("23:04", datetime.time(23, 4)),
        ("23:04:05", datetime.time(23, 4, 5)),
        ("23:04:05.6", datetime.time(23, 4, 5, 600000)),
        ("12 am", datetime.time(0)),
        ("12am", datetime.time(0)),
        ("12:04 PM", datetime.time(12, 4)),
        ("5:30pm", datetime.time(17, 30)),
        ("11:04:05 pm", datetime.time(23, 4, 5)),
        ("11:04:05pm", datetime.time(23, 4, 5)),
        ("11:04:05.6 PM", datetime.time(23, 4, 5, 600000)),
        ("11:04:05.6PM", datetime.time(23, 4, 5, 600000)),
        ("12  am", datetime.time(0)),
    ],
)
def test_parse_time(time, expected):
    assert _string_parsers.parse_time(time) == expected


@pytest.mark.parametrize(
    "time",
    [
        "0 am",
        "0 pm",
        "13 am",
        "13 pm",
        "24:00",
        "12:60 am",
    ],
)
def test_parse_time_invalid(time):
    with pytest.raises(ValueError, match="Unrecognized format while parsing time"):
        _string_parsers.parse_time(time)


def test_parse_time_non_english_locale():
    old_locale = locale.setlocale(locale.LC_TIME)
    candidates = (
        "fr_FR.UTF-8",
        "fr_FR",
        "de_DE.UTF-8",
        "de_DE",
        "es_ES.UTF-8",
        "es_ES",
        "ja_JP.UTF-8",
        "French_France",
        "German_Germany",
    )
    selected = None
    try:
        for candidate in candidates:
            try:
                locale.setlocale(locale.LC_TIME, candidate)
            except locale.Error:
                continue
            if datetime.datetime(2000, 1, 1, 13).strftime("%p").lower() != "pm":
                selected = candidate
                break

        if selected is None:
            pytest.skip("No non-English LC_TIME locale available on this system")

        assert _string_parsers.parse_time("12 am") == datetime.time(0)
        assert _string_parsers.parse_time("12:04 PM") == datetime.time(12, 4)
        assert _string_parsers.parse_time("5:30pm") == datetime.time(17, 30)
        assert _string_parsers.parse_time("11:04:05.6 PM") == datetime.time(23, 4, 5, 600000)
    finally:
        locale.setlocale(locale.LC_TIME, old_locale)


@pytest.mark.parametrize(
    ("daytime", "expected"),
    [
        ("Friday at 23:45", (4, datetime.time(23, 45))),
        ("w0", (0, None)),
        ("00:00", (None, datetime.time(0))),
    ],
)
def test_parse_daytime(daytime, expected):
    assert _string_parsers.parse_daytime(daytime) == expected
