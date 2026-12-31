import builtins
import datetime
import decimal
import os
import pathlib
import tempfile
import time
from functools import partial, wraps
from unittest.mock import Mock

import pytest

import loguru
from loguru import logger
from loguru._ctime_functions import load_ctime_functions

from .conftest import check_dir


@pytest.fixture
def tmp_path_local(reset_logger):
    # Pytest 'tmp_path' creates directories in /tmp, but /tmp does not support xattr,
    # causing some tests would fail.
    with tempfile.TemporaryDirectory(dir=".") as tmp_path:
        yield pathlib.Path(tmp_path)
        logger.remove()  # Deleting file not possible if still in use by Loguru.


def test_renaming(freeze_time, tmp_path):
    with freeze_time("2020-01-01") as frozen:
        logger.add(tmp_path / "file.log", rotation=0, format="{message}")

        frozen.tick()
        logger.debug("a")

        check_dir(
            tmp_path,
            files=[
                ("file.2020-01-01_00-00-00_000000.log", ""),
                ("file.log", "a\n"),
            ],
        )

        frozen.tick()
        logger.debug("b")

        check_dir(
            tmp_path,
            files=[
                ("file.2020-01-01_00-00-00_000000.log", ""),
                ("file.2020-01-01_00-00-01_000000.log", "a\n"),
                ("file.log", "b\n"),
            ],
        )


def test_no_renaming(freeze_time, tmp_path):
    with freeze_time("2018-01-01 00:00:00") as frozen:
        logger.add(tmp_path / "file_{time}.log", rotation=0, format="{message}")

        frozen.move_to("2019-01-01 00:00:00")
        logger.debug("a")
        check_dir(
            tmp_path,
            files=[
                ("file_2018-01-01_00-00-00_000000.log", ""),
                ("file_2019-01-01_00-00-00_000000.log", "a\n"),
            ],
        )

        frozen.move_to("2020-01-01 00:00:00")
        logger.debug("b")
        check_dir(
            tmp_path,
            files=[
                ("file_2018-01-01_00-00-00_000000.log", ""),
                ("file_2019-01-01_00-00-00_000000.log", "a\n"),
                ("file_2020-01-01_00-00-00_000000.log", "b\n"),
            ],
        )


@pytest.mark.parametrize("size", [8, 8.0, 7.99, "8 B", "8e-6MB", "0.008 kiB", "64b"])
def test_size_rotation(freeze_time, tmp_path, size):
    with freeze_time("2018-01-01 00:00:00") as frozen:
        i = logger.add(tmp_path / "test_{time}.log", format="{message}", rotation=size, mode="w")

        frozen.tick()
        logger.debug("abcde")

        frozen.tick()
        logger.debug("fghij")

        frozen.tick()
        logger.debug("klmno")

        frozen.tick()
        logger.remove(i)

    check_dir(
        tmp_path,
        files=[
            ("test_2018-01-01_00-00-00_000000.log", "abcde\n"),
            ("test_2018-01-01_00-00-02_000000.log", "fghij\n"),
            ("test_2018-01-01_00-00-03_000000.log", "klmno\n"),
        ],
    )


@pytest.mark.parametrize(
    ("when", "hours"),
    [
        # hours = [
        #   Should not trigger, should trigger, should not trigger, should trigger, should trigger
        # ]
        ("13", [0, 1, 20, 4, 24]),
        ("13:00", [0.2, 0.9, 23, 1, 48]),
        ("13:00:00", [0.5, 1.5, 10, 15, 72]),
        ("13:00:00.123456", [0.9, 2, 10, 15, 256]),
        ("11:00", [22.9, 0.2, 23, 1, 24]),
        ("1:30 PM", [1, 1, 20, 4, 24]),
        ("1 PM", [0, 1, 20, 4, 24]),
        ("12 am", [11, 1, 23, 1, 24]),
        ("12am", [11, 1, 23, 1, 24]),
        ("1:30pm", [1, 1, 20, 4, 24]),
        ("w0", [11, 1, 24 * 7 - 1, 1, 24 * 7]),
        ("W0 at 00:00", [10, 24 * 7 - 5, 0.1, 24 * 30, 24 * 14]),
        ("W6", [24, 24 * 28, 24 * 5, 24, 364 * 24]),
        ("saturday", [25, 25 * 12, 0, 25 * 12, 24 * 8]),
        ("w6 at 00", [8, 24 * 7, 24 * 6, 24, 24 * 8]),
        (" W6 at 13 ", [0.5, 1, 24 * 6, 24 * 6, 365 * 24]),
        ("w2  at  11:00:00 AM", [48 + 22, 3, 24 * 6, 24, 366 * 24]),
        ("MonDaY at 11:00:30.123", [22, 24, 24, 24 * 7, 24 * 7]),
        ("sunday", [0.1, 24 * 7 - 10, 24, 24 * 6, 24 * 7]),
        ("SUNDAY at 11:00", [1, 24 * 7, 2, 24 * 7, 30 * 12]),
        ("sunDAY at 1:0:0.0 pm", [0.9, 0.2, 24 * 7 - 2, 3, 24 * 8]),
        ("w1 at 13:00", [25, 24, 24, 144, 168]),
        ("tuesday at 13:00", [25, 24, 24, 144, 168]),
        ("monday at 13:00", [1, 24, 24, 144, 168]),
        ("w3 at 11:00", [73, 22, 26, 166, 168]),
        (datetime.time(15), [2, 3, 19, 5, 24]),
        (datetime.time(18, 30, 11, 123), [1, 5.51, 20, 24, 40]),
        ("2 h", [1, 2, 0.9, 0.5, 10]),
        ("1 hour", [0.5, 1, 0.1, 100, 1000]),
        ("7 days", [24 * 7 - 1, 1, 48, 24 * 10, 24 * 365]),
        ("1h 30 minutes", [1.4, 0.2, 1, 2, 10]),
        ("1e6s", [240, 48, 200, 100, 300]),
        ("1 w, 2D", [24 * 8, 24 * 2, 24, 24 * 9, 24 * 9]),
        ("1.5d", [30, 10, 0.9, 48, 35]),
        ("1.222 hours, 3.44s", [1.222, 0.1, 1, 1.2, 2]),
        (datetime.timedelta(hours=1), [0.9, 0.2, 0.7, 0.5, 3]),
        (datetime.timedelta(minutes=30), [0.48, 0.04, 0.07, 0.44, 0.5]),
        ("hourly", [0.9, 0.2, 0.8, 3, 1]),
        ("daily", [11, 1, 23, 1, 24]),
        ("WEEKLY", [11, 2, 24 * 6, 24, 24 * 7]),
        ("mOnthLY", [0, 24 * 13, 29 * 24, 60 * 24, 24 * 35]),
        ("monthly", [10 * 24, 30 * 24 * 6, 24, 24 * 7, 24 * 31]),
        ("Yearly ", [100, 24 * 7 * 30, 24 * 300, 24 * 100, 24 * 400]),
    ],
)
def test_time_rotation(freeze_time, tmp_path, when, hours):
    with freeze_time("2017-06-18 12:00:00") as frozen:  # Sunday
        i = logger.add(
            tmp_path / "test_{time}.log",
            format="{message}",
            rotation=when,
            mode="w",
        )

        for h, m in zip(hours, ["a", "b", "c", "d", "e"]):
            frozen.tick(delta=datetime.timedelta(hours=h))
            logger.debug(m)

        logger.remove(i)

    content = [path.read_text() for path in sorted(tmp_path.iterdir())]
    assert content == ["a\n", "b\nc\n", "d\n", "e\n"]


@pytest.mark.parametrize("rotation", ["1 second", datetime.timedelta(seconds=1)])
def test_interval_rotation_after_idle_period(freeze_time, tmp_path, rotation):
    with freeze_time("2020-01-01") as frozen:
        i = logger.add(tmp_path / "test_{time}.log", format="{message}", rotation=rotation)
        logger.info("a")
        frozen.tick(delta=datetime.timedelta(days=1, milliseconds=500))
        logger.info("b")
        frozen.tick(delta=datetime.timedelta(microseconds=499999))
        logger.info("c")
        frozen.tick(delta=datetime.timedelta(microseconds=1))
        logger.info("d")
        logger.remove(i)

    content = [path.read_text() for path in sorted(tmp_path.iterdir())]
    assert content == ["a\n", "b\nc\n", "d\n"]


def test_time_rotation_dst(freeze_time, tmp_path):
    with freeze_time("2018-10-27 05:00:00", ("CET", 3600)):
        i = logger.add(tmp_path / "test_{time}.log", format="{message}", rotation="1 day")
        logger.debug("First")

        with freeze_time("2018-10-28 05:30:00", ("CEST", 7200)):
            logger.debug("Second")

            with freeze_time("2018-10-29 06:00:00", ("CET", 3600)):
                logger.debug("Third")

    logger.remove(i)

    check_dir(
        tmp_path,
        files=[
            ("test_2018-10-27_05-00-00_000000.log", "First\n"),
            ("test_2018-10-28_05-30-00_000000.log", "Second\n"),
            ("test_2018-10-29_06-00-00_000000.log", "Third\n"),
        ],
    )


def test_time_rotation_with_tzinfo_diff_bigger(freeze_time, tmp_path):
    with freeze_time("2018-10-27 05:00:00", ("CET", 3600)) as frozen:
        tzinfo = datetime.timezone(datetime.timedelta(seconds=7200))
        rotation = datetime.time(7, 0, 0, tzinfo=tzinfo)

        i = logger.add(tmp_path / "test_{time}.log", format="{message}", rotation=rotation)

        frozen.tick(delta=datetime.timedelta(minutes=30))
        logger.debug("First")
        frozen.tick(delta=datetime.timedelta(hours=1))
        logger.debug("Second")

    logger.remove(i)

    check_dir(
        tmp_path,
        files=[
            ("test_2018-10-27_05-00-00_000000.log", "First\n"),
            ("test_2018-10-27_06-30-00_000000.log", "Second\n"),
        ],
    )


def test_time_rotation_with_tzinfo_diff_lower(freeze_time, tmp_path):
    with freeze_time("2018-10-27 06:00:00", ("CEST", 7200)) as frozen:
        tzinfo = datetime.timezone(datetime.timedelta(seconds=3600))
        rotation = datetime.time(6, 0, 0, tzinfo=tzinfo)

        i = logger.add(tmp_path / "test_{time}.log", format="{message}", rotation=rotation)

        frozen.tick(delta=datetime.timedelta(minutes=30))
        logger.debug("First")
        frozen.tick(delta=datetime.timedelta(hours=1))
        logger.debug("Second")

    logger.remove(i)

    check_dir(
        tmp_path,
        files=[
            ("test_2018-10-27_06-00-00_000000.log", "First\n"),
            ("test_2018-10-27_07-30-00_000000.log", "Second\n"),
        ],
    )


def test_time_rotation_with_tzinfo_utc(freeze_time, tmp_path):
    with freeze_time("2018-10-27 05:00:00", ("CET", 3600)) as frozen:
        rotation = datetime.time(5, 0, 0, tzinfo=datetime.timezone.utc)

        i = logger.add(
            tmp_path / "test_{time:YYYY-MM-DD_HH-mm-ss!UTC}.log",
            format="{message}",
            rotation=rotation,
        )

        frozen.tick(delta=datetime.timedelta(minutes=30))
        logger.debug("First")
        frozen.tick(delta=datetime.timedelta(hours=1))
        logger.debug("Second")

    logger.remove(i)

    check_dir(
        tmp_path,
        files=[
            ("test_2018-10-27_04-00-00.log", "First\n"),
            ("test_2018-10-27_05-30-00.log", "Second\n"),
        ],
    )


def test_time_rotation_multiple_days_at_midnight_utc(freeze_time, tmp_path):
    with freeze_time("2018-10-27 10:00:00", ("CET", 3600)) as frozen:
        rotation = datetime.time(0, 0, 0, tzinfo=datetime.timezone.utc)

        i = logger.add(
            tmp_path / "test_{time:YYYY-MM-DD!UTC}.log",
            format="{message}",
            rotation=rotation,
        )

        frozen.tick(delta=datetime.timedelta(hours=13, minutes=30))
        logger.debug("First")
        frozen.tick(delta=datetime.timedelta(hours=1))
        logger.debug("Second")
        frozen.tick(delta=datetime.timedelta(hours=1))
        logger.debug("Third")
        frozen.tick(delta=datetime.timedelta(hours=24))
        logger.debug("Fourth")

    logger.remove(i)

    check_dir(
        tmp_path,
        files=[
            ("test_2018-10-27.log", "First\nSecond\n"),
            ("test_2018-10-28.log", "Third\n"),
            ("test_2018-10-29.log", "Fourth\n"),
        ],
    )


@pytest.mark.parametrize("offset", [-3600, 0, 3600])
def test_daily_rotation_with_different_timezone(freeze_time, tmp_path, offset):
    with freeze_time("2018-10-27 00:00:00", ("A", offset)) as frozen:
        i = logger.add(
            tmp_path / "test_{time:YYYY-MM-DD}.log",
            format="{message}",
            rotation="daily",
        )

        logger.debug("First")
        frozen.tick(delta=datetime.timedelta(hours=23, minutes=30))
        logger.debug("Second")
        frozen.tick(delta=datetime.timedelta(hours=1))
        logger.debug("Third")
        frozen.tick(delta=datetime.timedelta(hours=24))
        logger.debug("Fourth")

    logger.remove(i)

    check_dir(
        tmp_path,
        files=[
            ("test_2018-10-27.log", "First\nSecond\n"),
            ("test_2018-10-28.log", "Third\n"),
            ("test_2018-10-29.log", "Fourth\n"),
        ],
    )


@pytest.mark.parametrize(
    "rotation",
    [
        datetime.time(1, 30, 0, tzinfo=datetime.timezone.utc),
        datetime.time(2, 30, 0, tzinfo=datetime.timezone(datetime.timedelta(seconds=3600))),
        datetime.time(0, 30, 0, tzinfo=datetime.timezone(datetime.timedelta(seconds=-3600))),
        datetime.time(3, 30, 0),
        "03:30:00",
    ],
)
def test_time_rotation_after_positive_timezone_changes_forward(freeze_time, tmp_path, rotation):
    with freeze_time("2018-10-27 02:00:00", ("CET", 3600)):
        i = logger.add(
            tmp_path / "test_{time:YYYY-MM-DD_HH-mm-ss!UTC}.log",
            format="{message}",
            rotation=rotation,
        )

        logger.debug("First")

        with freeze_time("2018-10-27 03:00:00", ("CET", 7200)) as frozen:
            logger.debug("Second")
            frozen.tick(delta=datetime.timedelta(hours=1))
            logger.debug("Third")

    logger.remove(i)

    check_dir(
        tmp_path,
        files=[
            ("test_2018-10-27_01-00-00.log", "First\nSecond\n"),
            ("test_2018-10-27_02-00-00.log", "Third\n"),
        ],
    )


@pytest.mark.parametrize("rotation", [datetime.time(2, 30, 0), "02:30:00"])
def test_time_rotation_when_positive_timezone_changes_forward(freeze_time, tmp_path, rotation):
    with freeze_time("2018-10-27 02:00:00", ("CET", 3600)):
        i = logger.add(
            tmp_path / "test_{time:YYYY-MM-DD_HH-mm-ss}.log",
            format="{message}",
            rotation=rotation,
        )

        logger.debug("First")

        with freeze_time("2018-10-27 03:00:00", ("CET", 7200)) as frozen:
            logger.debug("Second")
            frozen.tick(delta=datetime.timedelta(hours=1))
            logger.debug("Third")

    logger.remove(i)

    check_dir(
        tmp_path,
        files=[
            ("test_2018-10-27_02-00-00.log", "First\n"),
            ("test_2018-10-27_03-00-00.log", "Second\nThird\n"),
        ],
    )


@pytest.mark.parametrize(
    "rotation",
    [
        datetime.time(4, 30, 0, tzinfo=datetime.timezone.utc),
        datetime.time(5, 30, 0, tzinfo=datetime.timezone(datetime.timedelta(seconds=3600))),
        datetime.time(3, 30, 0, tzinfo=datetime.timezone(datetime.timedelta(seconds=-3600))),
        datetime.time(3, 30, 0),
        "03:30:00",
    ],
)
def test_time_rotation_after_negative_timezone_changes_forward(freeze_time, tmp_path, rotation):
    with freeze_time("2018-10-27 02:00:00", ("CET", -7200)):
        i = logger.add(
            tmp_path / "test_{time:YYYY-MM-DD_HH-mm-ss!UTC}.log",
            format="{message}",
            rotation=rotation,
        )

        logger.debug("First")

        with freeze_time("2018-10-27 03:00:00", ("CET", -3600)) as frozen:
            logger.debug("Second")
            frozen.tick(delta=datetime.timedelta(hours=1))
            logger.debug("Third")

    logger.remove(i)

    check_dir(
        tmp_path,
        files=[
            ("test_2018-10-27_04-00-00.log", "First\nSecond\n"),
            ("test_2018-10-27_05-00-00.log", "Third\n"),
        ],
    )


@pytest.mark.parametrize("rotation", [datetime.time(2, 30, 0), "02:30:00"])
def test_time_rotation_when_negative_timezone_changes_forward(freeze_time, tmp_path, rotation):
    with freeze_time("2018-10-27 02:00:00", ("CET", -7200)):
        i = logger.add(
            tmp_path / "test_{time:YYYY-MM-DD_HH-mm-ss}.log",
            format="{message}",
            rotation=rotation,
        )

        logger.debug("First")

        with freeze_time("2018-10-27 03:00:00", ("CET", -3600)) as frozen:
            logger.debug("Second")
            frozen.tick(delta=datetime.timedelta(hours=1))
            logger.debug("Third")

    logger.remove(i)

    check_dir(
        tmp_path,
        files=[
            ("test_2018-10-27_02-00-00.log", "First\n"),
            ("test_2018-10-27_03-00-00.log", "Second\nThird\n"),
        ],
    )


@pytest.mark.parametrize(
    "rotation",
    [
        datetime.time(1, 30, 0, tzinfo=datetime.timezone.utc),
        datetime.time(2, 30, 0, tzinfo=datetime.timezone(datetime.timedelta(seconds=3600))),
        datetime.time(0, 30, 0, tzinfo=datetime.timezone(datetime.timedelta(seconds=-3600))),
    ],
)
def test_time_rotation_after_positive_timezone_changes_backward_aware(
    freeze_time, tmp_path, rotation
):
    with freeze_time("2018-10-27 03:00:00", ("CET", 7200)):
        i = logger.add(
            tmp_path / "test_{time:YYYY-MM-DD_HH-mm-ss!UTC}.log",
            format="{message}",
            rotation=rotation,
        )

        logger.debug("First")

        with freeze_time("2018-10-27 02:00:00", ("CET", 3600)) as frozen:
            logger.debug("Second")
            frozen.tick(delta=datetime.timedelta(hours=1))
            logger.debug("Third")

    logger.remove(i)

    check_dir(
        tmp_path,
        files=[
            ("test_2018-10-27_01-00-00.log", "First\nSecond\n"),
            ("test_2018-10-27_02-00-00.log", "Third\n"),
        ],
    )


@pytest.mark.parametrize("rotation", [datetime.time(2, 30, 0), "02:30:00"])
def test_time_rotation_after_positive_timezone_changes_backward_naive(
    freeze_time, tmp_path, rotation
):
    with freeze_time("2018-10-27 03:00:00", ("CET", 7200)):
        i = logger.add(
            tmp_path / "test_{time:YYYY-MM-DD_HH-mm-ss!UTC}.log",
            format="{message}",
            rotation=rotation,
        )

        logger.debug("First")

        with freeze_time("2018-10-27 02:00:00", ("CET", 3600)) as frozen:
            logger.debug("Second")
            frozen.tick(delta=datetime.timedelta(hours=1))
            logger.debug("Third")
            frozen.tick(delta=datetime.timedelta(days=1))
            logger.debug("Fourth")

    logger.remove(i)

    check_dir(
        tmp_path,
        files=[
            ("test_2018-10-27_01-00-00.log", "First\nSecond\nThird\n"),
            ("test_2018-10-28_02-00-00.log", "Fourth\n"),
        ],
    )


@pytest.mark.parametrize(
    "rotation",
    [
        datetime.time(4, 30, 0, tzinfo=datetime.timezone.utc),
        datetime.time(5, 30, 0, tzinfo=datetime.timezone(datetime.timedelta(seconds=3600))),
        datetime.time(3, 30, 0, tzinfo=datetime.timezone(datetime.timedelta(seconds=-3600))),
    ],
)
def test_time_rotation_after_negative_timezone_changes_backward_aware(
    freeze_time, tmp_path, rotation
):
    with freeze_time("2018-10-27 03:00:00", ("CET", -3600)):
        i = logger.add(
            tmp_path / "test_{time:YYYY-MM-DD_HH-mm-ss!UTC}.log",
            format="{message}",
            rotation=rotation,
        )

        logger.debug("First")

        with freeze_time("2018-10-27 02:00:00", ("CET", -7200)) as frozen:
            logger.debug("Second")
            frozen.tick(delta=datetime.timedelta(hours=1))
            logger.debug("Third")

    logger.remove(i)

    check_dir(
        tmp_path,
        files=[
            ("test_2018-10-27_04-00-00.log", "First\nSecond\n"),
            ("test_2018-10-27_05-00-00.log", "Third\n"),
        ],
    )


@pytest.mark.parametrize("rotation", [datetime.time(2, 30, 0), "02:30:00"])
def test_time_rotation_after_negative_timezone_changes_backward_naive(
    freeze_time, tmp_path, rotation
):
    with freeze_time("2018-10-27 03:00:00", ("CET", -3600)):
        i = logger.add(
            tmp_path / "test_{time:YYYY-MM-DD_HH-mm-ss!UTC}.log",
            format="{message}",
            rotation=rotation,
        )

        logger.debug("First")

        with freeze_time("2018-10-27 02:00:00", ("CET", -7200)) as frozen:
            logger.debug("Second")
            frozen.tick(delta=datetime.timedelta(hours=1))
            logger.debug("Third")
            frozen.tick(delta=datetime.timedelta(days=1))
            logger.debug("Fourth")

    logger.remove(i)

    check_dir(
        tmp_path,
        files=[
            ("test_2018-10-27_04-00-00.log", "First\nSecond\nThird\n"),
            ("test_2018-10-28_05-00-00.log", "Fourth\n"),
        ],
    )


def test_time_rotation_when_timezone_changes_backward_rename_file(freeze_time, tmp_path):
    with freeze_time("2018-10-27 02:00:00", ("CET", 3600)):
        i = logger.add(
            tmp_path / "test_{time:YYYY-MM-DD_HH-mm-ss!UTC}.log",
            format="{message}",
            rotation="02:30:00",
        )

        logger.debug("First")

        with freeze_time("2018-10-27 03:00:00", ("CET", 7200)) as frozen:
            logger.debug("Second")
            frozen.tick(delta=datetime.timedelta(hours=1))
            logger.debug("Third")

    logger.remove(i)

    check_dir(
        tmp_path,
        files=[
            ("test_2018-10-27_01-00-00.2018-10-27_03-00-00_000000.log", "First\n"),
            ("test_2018-10-27_01-00-00.log", "Second\nThird\n"),
        ],
    )


@pytest.mark.parametrize(
    "rotation",
    [
        "00:15",
        datetime.time(0, 15, 0),
        datetime.time(23, 15, 0, tzinfo=datetime.timezone.utc),
        datetime.time(0, 15, 0, tzinfo=datetime.timezone(datetime.timedelta(seconds=+3600))),
        datetime.time(22, 15, 0, tzinfo=datetime.timezone(datetime.timedelta(seconds=-3600))),
    ],
)
def test_dont_rotate_earlier_when_utc_is_one_day_before(freeze_time, tmp_path, rotation):
    with freeze_time("2018-10-24 00:30:00", ("CET", +3600)) as frozen:
        logger.add(tmp_path / "test.log", format="{message}", rotation=rotation)
        logger.info("First")
        logger.remove()

        frozen.tick(delta=datetime.timedelta(hours=1))
        logger.add(tmp_path / "test.log", format="{message}", rotation=rotation)
        logger.info("Second")
        logger.remove()

        frozen.tick(delta=datetime.timedelta(hours=23))
        logger.add(tmp_path / "test.log", format="{message}", rotation=rotation)
        logger.info("Third")
        logger.remove()

    check_dir(
        tmp_path,
        files=[
            ("test.2018-10-24_00-30-00_000000.log", "First\nSecond\n"),
            ("test.log", "Third\n"),
        ],
    )


@pytest.mark.parametrize(
    "rotation",
    [
        "23:45",
        datetime.time(23, 45, 0),
        datetime.time(0, 45, 0, tzinfo=datetime.timezone.utc),
        datetime.time(1, 45, 0, tzinfo=datetime.timezone(datetime.timedelta(seconds=+3600))),
        datetime.time(23, 45, 0, tzinfo=datetime.timezone(datetime.timedelta(seconds=-3600))),
    ],
)
def test_dont_rotate_later_when_utc_is_one_day_after(freeze_time, tmp_path, rotation):
    with freeze_time("2018-10-23 23:30:00", ("CET", -3600)) as frozen:
        logger.add(tmp_path / "test.log", format="{message}", rotation=rotation)
        logger.info("First")
        logger.remove()

        frozen.tick(delta=datetime.timedelta(hours=1))
        logger.add(tmp_path / "test.log", format="{message}", rotation=rotation)
        logger.info("Second")
        logger.remove()

        frozen.tick(delta=datetime.timedelta(hours=23))
        logger.add(tmp_path / "test.log", format="{message}", rotation=rotation)
        logger.info("Third")
        logger.remove()

    check_dir(
        tmp_path,
        files=[
            ("test.2018-10-23_23-30-00_000000.log", "First\n"),
            ("test.log", "Second\nThird\n"),
        ],
    )


@pytest.mark.parametrize("timezone", [("CET", +3600), ("CET", -3600), ("UTC", 0)])
def test_rotation_at_midnight_with_date_in_filename(freeze_time, tmp_path, timezone):
    with freeze_time("2018-10-23 23:55:00", timezone) as frozen:
        logger.add(tmp_path / "test.{time:YYYY-MM-DD}.log", format="{message}", rotation="00:00")
        logger.info("First")
        logger.remove()

        frozen.tick(delta=datetime.timedelta(minutes=10))

        logger.add(tmp_path / "test.{time:YYYY-MM-DD}.log", format="{message}", rotation="00:00")
        logger.info("Second")
        logger.remove()

    check_dir(
        tmp_path,
        files=[
            ("test.2018-10-23.log", "First\n"),
            ("test.2018-10-24.log", "Second\n"),
        ],
    )


@pytest.mark.parametrize("delay", [False, True])
def test_time_rotation_reopening_native(tmp_path_local, delay):
    with tempfile.TemporaryDirectory(dir=str(tmp_path_local)) as test_dir:
        get_ctime, set_ctime = load_ctime_functions()
        test_file = pathlib.Path(test_dir) / "test.txt"
        test_file.touch()
        timestamp_in = 946681200
        set_ctime(str(test_file), timestamp_in)
        timestamp_out = get_ctime(str(test_file))
        if timestamp_in != timestamp_out:
            pytest.skip(
                "The current system does not support getting and setting file creation dates, "
                "the test can't be run."
            )

    filepath = tmp_path_local / "test.log"
    i = logger.add(filepath, format="{message}", delay=delay, rotation="2 s")
    logger.info("1")
    time.sleep(1.5)
    logger.info("2")
    logger.remove(i)
    i = logger.add(filepath, format="{message}", delay=delay, rotation="2 s")
    logger.info("3")

    check_dir(tmp_path_local, size=1)
    assert filepath.read_text() == "1\n2\n3\n"

    time.sleep(1)
    logger.info("4")

    check_dir(tmp_path_local, size=2)
    assert filepath.read_text() == "4\n"

    logger.remove(i)
    time.sleep(1)
    i = logger.add(filepath, format="{message}", delay=delay, rotation="2 s")
    logger.info("5")

    check_dir(tmp_path_local, size=2)
    assert filepath.read_text() == "4\n5\n"

    time.sleep(1.5)
    logger.info("6")
    logger.remove(i)

    check_dir(tmp_path_local, size=3)
    assert filepath.read_text() == "6\n"


@pytest.mark.parametrize("delay", [False, True])
@pytest.mark.skipif(
    os.name == "nt"
    or hasattr(os.stat_result, "st_birthtime")
    or not hasattr(os, "setxattr")
    or not hasattr(os, "getxattr"),
    reason="Testing implementation specific to Linux",
)
def test_time_rotation_reopening_xattr_attributeerror(tmp_path_local, monkeypatch, delay):
    with monkeypatch.context() as context:
        context.delattr(os, "setxattr")
        context.delattr(os, "getxattr")
        get_ctime, set_ctime = load_ctime_functions()

        context.setattr(loguru._file_sink, "get_ctime", get_ctime)
        context.setattr(loguru._file_sink, "set_ctime", set_ctime)

        filepath = tmp_path_local / "test.log"
        i = logger.add(filepath, format="{message}", delay=delay, rotation="2 s")
        time.sleep(1)
        logger.info("1")
        logger.remove(i)
        time.sleep(1.5)
        i = logger.add(filepath, format="{message}", delay=delay, rotation="2 s")
        logger.info("2")
        logger.remove(i)
        check_dir(tmp_path_local, size=1)
        assert filepath.read_text() == "1\n2\n"
        time.sleep(2.5)
        i = logger.add(filepath, format="{message}", delay=delay, rotation="2 s")
        logger.info("3")
        logger.remove(i)
        check_dir(tmp_path_local, size=2)
        assert filepath.read_text() == "3\n"


@pytest.mark.parametrize("delay", [False, True])
@pytest.mark.skipif(
    os.name == "nt"
    or hasattr(os.stat_result, "st_birthtime")
    or not hasattr(os, "setxattr")
    or not hasattr(os, "getxattr"),
    reason="Testing implementation specific to Linux",
)
def test_time_rotation_reopening_xattr_oserror(tmp_path_local, monkeypatch, delay):
    with monkeypatch.context() as context:
        context.setattr(os, "setxattr", Mock(side_effect=OSError))
        context.setattr(os, "getxattr", Mock(side_effect=OSError))
        get_ctime, set_ctime = load_ctime_functions()

        context.setattr(loguru._file_sink, "get_ctime", get_ctime)
        context.setattr(loguru._file_sink, "set_ctime", set_ctime)

        filepath = tmp_path_local / "test.log"
        i = logger.add(filepath, format="{message}", delay=delay, rotation="2 s")
        time.sleep(1)
        logger.info("1")
        logger.remove(i)
        time.sleep(1.5)
        i = logger.add(filepath, format="{message}", delay=delay, rotation="2 s")
        logger.info("2")
        logger.remove(i)
        check_dir(tmp_path_local, size=1)
        assert filepath.read_text() == "1\n2\n"
        time.sleep(2.5)
        i = logger.add(filepath, format="{message}", delay=delay, rotation="2 s")
        logger.info("3")
        logger.remove(i)
        check_dir(tmp_path_local, size=2)
        assert filepath.read_text() == "3\n"


@pytest.mark.skipif(os.name != "nt", reason="Testing implementation specific to Windows")
def test_time_rotation_windows_no_setctime(tmp_path, monkeypatch):
    import win32_setctime

    with monkeypatch.context() as context:
        context.setattr(win32_setctime, "SUPPORTED", False)
        context.setattr(win32_setctime, "setctime", Mock())

        filepath = tmp_path / "test.log"
        logger.add(filepath, format="{message}", rotation="2 s")
        logger.info("1")
        time.sleep(1.5)
        logger.info("2")
        check_dir(tmp_path, size=1)
        assert filepath.read_text() == "1\n2\n"
        time.sleep(1)
        logger.info("3")
        check_dir(tmp_path, size=2)
        assert filepath.read_text() == "3\n"

        assert not win32_setctime.setctime.called


@pytest.mark.parametrize("exception", [ValueError, OSError])
@pytest.mark.skipif(os.name != "nt", reason="Testing implementation specific to Windows")
def test_time_rotation_windows_setctime_exception(tmp_path, monkeypatch, exception):
    import win32_setctime

    with monkeypatch.context() as context:
        context.setattr(win32_setctime, "setctime", Mock(side_effect=exception))

        filepath = tmp_path / "test.log"
        logger.add(filepath, format="{message}", rotation="2 s")
        logger.info("1")
        time.sleep(1.5)
        logger.info("2")
        check_dir(tmp_path, size=1)
        assert filepath.read_text() == "1\n2\n"
        time.sleep(1)
        logger.info("3")
        check_dir(tmp_path, size=2)
        assert filepath.read_text() == "3\n"

        assert win32_setctime.setctime.called


def test_function_rotation(freeze_time, tmp_path):
    with freeze_time("2018-01-01 00:00:00") as frozen:
        logger.add(
            tmp_path / "test_{time}.log",
            rotation=Mock(side_effect=[False, True, False]),
            format="{message}",
        )
        logger.debug("a")
        check_dir(tmp_path, files=[("test_2018-01-01_00-00-00_000000.log", "a\n")])

        frozen.move_to("2019-01-01 00:00:00")
        logger.debug("b")
        check_dir(
            tmp_path,
            files=[
                ("test_2018-01-01_00-00-00_000000.log", "a\n"),
                ("test_2019-01-01_00-00-00_000000.log", "b\n"),
            ],
        )

        frozen.move_to("2020-01-01 00:00:00")
        logger.debug("c")
        check_dir(
            tmp_path,
            files=[
                ("test_2018-01-01_00-00-00_000000.log", "a\n"),
                ("test_2019-01-01_00-00-00_000000.log", "b\nc\n"),
            ],
        )


def test_function_rotation_with_creation_time(freeze_time, tmp_path):
    observed = []

    def should_rotate(message, file, creation_time):
        observed.append(creation_time)
        return message.record["time"] - creation_time >= datetime.timedelta(hours=1)

    with freeze_time("2020-01-01 10:00:00") as frozen:
        logger.add(
            tmp_path / "test_{time}.log",
            rotation=should_rotate,
            format="{message}",
            catch=False,
        )
        logger.debug("a")
        frozen.tick(delta=datetime.timedelta(minutes=30))
        logger.debug("b")
        frozen.tick(delta=datetime.timedelta(minutes=30))
        logger.debug("c")
        frozen.tick(delta=datetime.timedelta(minutes=15))
        logger.debug("d")

    assert len(observed) == 4
    assert all(isinstance(dt, datetime.datetime) and dt.tzinfo is not None for dt in observed)
    assert observed[0] == observed[1] == observed[2]
    assert observed[3] == observed[0] + datetime.timedelta(hours=1)

    check_dir(
        tmp_path,
        files=[
            ("test_2020-01-01_10-00-00_000000.log", "a\nb\n"),
            ("test_2020-01-01_11-00-00_000000.log", "c\nd\n"),
        ],
    )


def test_function_rotation_creation_time_timezone(freeze_time, tmp_path):
    captured = []

    def should_rotate(message, file, creation_time):
        captured.append((message.record["time"], creation_time))
        return False

    with freeze_time("2020-01-01 12:00:00", timezone=("EST", -18000)) as frozen:
        logger.add(tmp_path / "file.log", rotation=should_rotate, format="{message}", catch=False)
        frozen.tick(delta=datetime.timedelta(minutes=10))
        logger.debug("hello")

    assert len(captured) == 1
    record_time, creation_time = captured[0]
    assert creation_time.tzinfo == record_time.tzinfo
    assert creation_time.replace(tzinfo=None) == datetime.datetime(2020, 1, 1, 12, 0, 0)
    assert record_time - creation_time == datetime.timedelta(minutes=10)


def test_function_rotation_callable_variants_with_creation_time(freeze_time, tmp_path):
    seen = []

    class BoundRotator:
        def should_rotate(self, message, file, creation_time):
            seen.append(("bound", creation_time))
            return False

    class CallableRotator:
        def __call__(self, message, file, creation_time):
            seen.append(("callable", creation_time))
            return False

    def with_extra(message, file, creation_time, *, label):
        seen.append((label, creation_time))
        return False

    variants = [
        lambda message, file, creation_time: seen.append(("lambda", creation_time)) or False,
        BoundRotator().should_rotate,
        CallableRotator(),
        partial(with_extra, label="partial"),
    ]

    with freeze_time("2020-01-01 08:00:00"):
        logger.add(
            tmp_path / "file.log",
            rotation=["100 MB", *variants],
            format="{message}",
            catch=False,
        )
        logger.debug("msg")

    assert [name for name, _ in seen] == ["lambda", "bound", "callable", "partial"]
    assert all(isinstance(dt, datetime.datetime) for _, dt in seen)
    assert len({dt for _, dt in seen}) == 1


def test_function_rotation_two_args_backward_compatibility(freeze_time, tmp_path):
    arg_counts = []

    def two_args(message, file):
        arg_counts.append(("two_args", 2))
        return False

    def var_args(*args):
        arg_counts.append(("var_args", len(args)))
        return False

    class TwoArgRotator:
        def should_rotate(self, message, file):
            arg_counts.append(("method", 2))
            return False

    def optional_third(message, file, max_size=100):
        arg_counts.append(("optional_third", max_size))
        return False

    def three_args(message, file, max_size):
        arg_counts.append(("wrapped", max_size))
        return False

    @wraps(three_args)
    def wrapper(message, file):
        return three_args(message, file, 200)

    with freeze_time("2020-01-01 08:00:00"):
        logger.add(
            tmp_path / "file.log",
            rotation=[
                two_args,
                lambda message, file: arg_counts.append(("lambda", 2)) or False,
                var_args,
                TwoArgRotator().should_rotate,
                optional_third,
                wrapper,
            ],
            format="{message}",
            catch=False,
        )
        logger.debug("msg")

    assert arg_counts == [
        ("two_args", 2),
        ("lambda", 2),
        ("var_args", 2),
        ("method", 2),
        ("optional_third", 100),
        ("wrapped", 200),
    ]
    assert not hasattr(loguru, "get_ctime")
    assert "get_ctime" not in loguru.__all__


@pytest.mark.parametrize("delay", [False, True])
def test_rotation_appends_to_existing_destination(freeze_time, tmp_path, delay):
    (tmp_path / "test_2020.log").write_text("old\n")
    (tmp_path / "test_2021.log").write_text("existing\n")

    with freeze_time("2020-01-01") as frozen:
        rotation = Mock(side_effect=[False, True])
        logger.add(
            tmp_path / "test_{time:YYYY}.log",
            rotation=rotation,
            mode="w",
            delay=delay,
            format="{message}",
        )
        logger.info("first")
        frozen.move_to("2021-01-01")
        logger.info("second")

    check_dir(
        tmp_path,
        files=[("test_2020.log", "first\n"), ("test_2021.log", "existing\nsecond\n")],
    )


def test_rotation_with_read_write_mode(freeze_time, tmp_path):
    def rotation(message, file):
        if message == "third\n":
            file.seek(0)
            assert file.read() == "second\n"
        return message == "second\n"

    with freeze_time("2020-01-01"):
        logger.add(tmp_path / "test.log", rotation=rotation, mode="w+", format="{message}")
        logger.info("first")
        logger.info("second")
        logger.info("third")

    check_dir(
        tmp_path,
        files=[
            ("test.2020-01-01_00-00-00_000000.log", "first\n"),
            ("test.log", "second\nthird\n"),
        ],
    )


def test_rotation_with_exclusive_mode(freeze_time, tmp_path):
    with freeze_time("2020-01-01"):
        rotation = Mock(side_effect=[False, True])
        logger.add(tmp_path / "test.log", rotation=rotation, mode="x", format="{message}")
        logger.info("first")
        logger.info("second")

    check_dir(
        tmp_path,
        files=[
            ("test.2020-01-01_00-00-00_000000.log", "first\n"),
            ("test.log", "second\n"),
        ],
    )


@pytest.mark.parametrize("mode", ["w", "x"])
def test_rotation_at_remove(freeze_time, tmp_path, mode):
    with freeze_time("2018-01-01"):
        i = logger.add(
            tmp_path / "test_{time:YYYY}.log",
            rotation="10 MB",
            mode=mode,
            format="{message}",
        )
        logger.debug("test")
        logger.remove(i)

    check_dir(tmp_path, files=[("test_2018.log", "test\n")])


@pytest.mark.parametrize("mode", ["a", "a+"])
def test_no_rotation_at_remove(tmp_path, mode):
    i = logger.add(tmp_path / "test.log", rotation="10 MB", mode=mode, format="{message}")
    logger.debug("test")
    logger.remove(i)

    check_dir(tmp_path, files=[("test.log", "test\n")])


def test_rename_existing_with_creation_time(freeze_time, tmp_path):
    with freeze_time("2018-01-01") as frozen:
        logger.add(tmp_path / "test.log", rotation=10, format="{message}")
        logger.debug("X")
        frozen.tick()
        logger.debug("Y" * 20)

    check_dir(
        tmp_path,
        files=[
            ("test.2018-01-01_00-00-00_000000.log", "X\n"),
            ("test.log", "Y" * 20 + "\n"),
        ],
    )


def test_renaming_rotation_dest_exists(freeze_time, tmp_path):
    with freeze_time("2019-01-02 03:04:05.000006"):
        logger.add(tmp_path / "rotate.log", rotation=Mock(return_value=True), format="{message}")
        logger.info("A")
        logger.info("B")
        logger.info("C")

    check_dir(
        tmp_path,
        files=[
            ("rotate.2019-01-02_03-04-05_000006.log", ""),
            ("rotate.2019-01-02_03-04-05_000006.2.log", "A\n"),
            ("rotate.2019-01-02_03-04-05_000006.3.log", "B\n"),
            ("rotate.log", "C\n"),
        ],
    )


def test_renaming_rotation_dest_exists_with_time(freeze_time, tmp_path):
    with freeze_time("2019-01-02 03:04:05.000006"):
        logger.add(
            tmp_path / "rotate.{time}.log", rotation=Mock(return_value=True), format="{message}"
        )
        logger.info("A")
        logger.info("B")
        logger.info("C")

    check_dir(
        tmp_path,
        files=[
            ("rotate.2019-01-02_03-04-05_000006.2019-01-02_03-04-05_000006.log", ""),
            ("rotate.2019-01-02_03-04-05_000006.2019-01-02_03-04-05_000006.2.log", "A\n"),
            ("rotate.2019-01-02_03-04-05_000006.2019-01-02_03-04-05_000006.3.log", "B\n"),
            ("rotate.2019-01-02_03-04-05_000006.log", "C\n"),
        ],
    )


def test_exception_during_rotation(tmp_path, capsys):
    logger.add(
        tmp_path / "test.log",
        rotation=Mock(side_effect=[Exception("Rotation error"), False]),
        format="{message}",
        catch=True,
    )

    logger.info("A")
    logger.info("B")

    check_dir(tmp_path, files=[("test.log", "B\n")])

    out, err = capsys.readouterr()
    assert out == ""
    assert err.count("Logging error in Loguru Handler") == 1
    assert err.count("Exception: Rotation error") == 1


def test_exception_during_rotation_not_caught(tmp_path, capsys):
    logger.add(
        tmp_path / "test.log",
        rotation=Mock(side_effect=[OSError("Rotation error"), False]),
        format="{message}",
        catch=False,
    )

    with pytest.raises(OSError, match=r"^Rotation error$"):
        logger.info("A")

    logger.info("B")

    check_dir(tmp_path, files=[("test.log", "B\n")])

    out, err = capsys.readouterr()
    assert out == err == ""


def test_recipe_rotation_both_size_and_time(freeze_time, tmp_path):
    class Rotator:
        def __init__(self, *, size, at):
            now = datetime.datetime.now()

            self._size_limit = size
            self._time_limit = now.replace(hour=at.hour, minute=at.minute, second=at.second)

            if now >= self._time_limit:
                # The current time is already past the target time so it would rotate already.
                # Add one day to prevent an immediate rotation.
                self._time_limit += datetime.timedelta(days=1)

        def should_rotate(self, message, file):
            file.seek(0, 2)
            if file.tell() + len(message) > self._size_limit:
                return True
            excess = message.record["time"].timestamp() - self._time_limit.timestamp()
            if excess >= 0:
                elapsed_days = datetime.timedelta(seconds=excess).days
                self._time_limit += datetime.timedelta(days=elapsed_days + 1)
                return True
            return False

    with freeze_time("2020-01-01 20:00:00") as frozen:
        rotator = Rotator(size=20, at=datetime.time(12, 0, 0))
        logger.add(tmp_path / "file.log", rotation=rotator.should_rotate, format="{message}")
        logger.info("A" * 15)
        frozen.tick()
        logger.info("B" * 10)
        frozen.move_to("2020-01-02 13:00:00")
        logger.info("C")
        frozen.move_to("2020-01-10 13:10:00")
        logger.info("D")
        logger.info("E")

    check_dir(
        tmp_path,
        files=[
            ("file.2020-01-01_20-00-00_000000.log", "A" * 15 + "\n"),
            ("file.2020-01-01_20-00-01_000000.log", "B" * 10 + "\n"),
            ("file.2020-01-02_13-00-00_000000.log", "C\n"),
            ("file.log", "D\nE\n"),
        ],
    )


def test_multiple_rotation_conditions(freeze_time, tmp_path):
    with freeze_time("2020-01-01 20:00:00") as frozen:
        logger.add(tmp_path / "file.log", rotation=["8 B", "1 min"], format="{message}")
        logger.info("abcde")
        frozen.tick()

        logger.info("fghij")
        frozen.tick()

        logger.info("klm")
        frozen.move_to("2020-01-01 20:01:01")

        logger.info("no")

    check_dir(
        tmp_path,
        files=[
            ("file.2020-01-01_20-00-00_000000.log", "abcde\n"),
            ("file.2020-01-01_20-00-01_000000.log", "fghij\n"),
            ("file.2020-01-01_20-00-02_000000.log", "klm\n"),
            ("file.log", "no\n"),
        ],
    )


def test_multiple_rotation_conditions_all_evaluated(freeze_time, tmp_path):
    with freeze_time("2020-01-01 06:00:00"):
        logger.add(tmp_path / "file.log", rotation=["13:00", "12:00"], format="{message}")
        logger.info("a")

        with freeze_time("2020-01-01 13:00:01") as frozen:
            logger.info("b")
            frozen.tick()
            logger.info("c")

    check_dir(
        tmp_path,
        files=[
            ("file.2020-01-01_06-00-00_000000.log", "a\n"),
            ("file.log", "b\nc\n"),
        ],
    )


@pytest.mark.parametrize("mode", ["w", "a"])
def test_close_error_during_rotation_mode(freeze_time, tmp_path, monkeypatch, mode):
    with freeze_time("2020-01-01"):
        builtin_open = builtins.open

        def patched_open(*args, **kwargs):
            file = builtin_open(*args, **kwargs)
            wrapped_file = Mock(wraps=file)

            def flaky_close():
                file.close()
                raise OSError("Error during close")

            wrapped_file.close.side_effect = flaky_close
            return wrapped_file

        with monkeypatch.context() as context:
            context.setattr(builtins, "open", patched_open, raising=False)

            rotation = Mock(side_effect=[False, True])
            logger.add(
                tmp_path / "test.log",
                rotation=rotation,
                format="{message}",
                mode=mode,
                catch=False,
            )

        logger.info("First")

        with pytest.raises(OSError, match="Error during close"):
            # This message is lost. Unfortunate, but that is consistent with a "open()" failure.
            logger.info("Rotating")

        logger.info("Second")

    check_dir(
        tmp_path,
        files=[
            ("test.2020-01-01_00-00-00_000000.log", "First\n"),
            ("test.log", "Second\n"),
        ],
    )


@pytest.mark.parametrize("mode", ["w", "a"])
def test_rename_error_during_rotation_mode(freeze_time, tmp_path, monkeypatch, mode):
    with freeze_time("2020-01-01"):
        logger.add(
            tmp_path / "test.log",
            rotation=Mock(side_effect=[False, True]),
            format="{message}",
            mode=mode,
            catch=False,
        )
        logger.info("First")

        rename = Mock(side_effect=PermissionError("Rename error"))
        with monkeypatch.context() as context:
            context.setattr(os, "rename", rename)
            with pytest.raises(OSError, match="same filename pattern"):
                logger.info("Rotating")
            with pytest.raises(OSError, match="same filename pattern"):
                logger.info("Retrying")

        logger.info("Second")

    check_dir(
        tmp_path,
        files=[
            ("test.2020-01-01_00-00-00_000000.log", "First\n"),
            ("test.log", "Second\n"),
        ],
    )


@pytest.mark.parametrize("mode", ["a", "w"])
def test_size_rotation_retry_after_rename_error(freeze_time, tmp_path, monkeypatch, mode):
    with freeze_time("2020-01-01"):
        logger.add(
            tmp_path / "test.log",
            rotation=10,
            format="{message}",
            mode=mode,
            catch=False,
        )
        logger.info("First")

        with monkeypatch.context() as context:
            context.setattr(os, "rename", Mock(side_effect=PermissionError("Rename error")))
            with pytest.raises(OSError, match="same filename pattern"):
                logger.info("Rotating")

        logger.info("B")

    check_dir(
        tmp_path,
        files=[
            ("test.2020-01-01_00-00-00_000000.log", "First\n"),
            ("test.log", "B\n"),
        ],
    )


@pytest.mark.parametrize("mode", ["a", "w"])
def test_time_rotation_retry_after_rename_error(freeze_time, tmp_path, monkeypatch, mode):
    with freeze_time("2020-01-01") as frozen:
        logger.add(
            tmp_path / "test.log",
            rotation="1 second",
            format="{message}",
            mode=mode,
            catch=False,
        )
        logger.info("First")
        frozen.tick()

        with monkeypatch.context() as context:
            context.setattr(os, "rename", Mock(side_effect=PermissionError("Rename error")))
            with pytest.raises(OSError, match="same filename pattern"):
                logger.info("Rotating")

        logger.info("B")

    check_dir(
        tmp_path,
        files=[
            ("test.2020-01-01_00-00-00_000000.log", "First\n"),
            ("test.log", "B\n"),
        ],
    )


def test_rotation_retry_after_external_move(tmp_path, monkeypatch):
    path = tmp_path / "test.log"
    compression = Mock()
    logger.add(
        path,
        rotation=Mock(side_effect=[False, True]),
        compression=compression,
        format="{message}",
        catch=False,
    )
    logger.info("First")

    rename = Mock(side_effect=PermissionError("Rename error"))
    with monkeypatch.context() as context:
        context.setattr(os, "rename", rename)
        with pytest.raises(OSError, match="same filename pattern"):
            logger.info("Rotating")

    path.rename(tmp_path / "moved.log")
    logger.info("Second")

    compression.assert_not_called()
    check_dir(tmp_path, files=[("moved.log", "First\n"), ("test.log", "Second\n")])


@pytest.mark.parametrize("mode", ["w", "a"])
def test_compression_error_during_rotation_mode(freeze_time, tmp_path, mode):
    with freeze_time("2020-01-01"):
        compression = Mock(side_effect=OSError("Compression error"))
        logger.add(
            tmp_path / "test.log",
            rotation=Mock(side_effect=[False, True, False]),
            compression=compression,
            format="{message}",
            mode=mode,
            catch=False,
        )
        logger.info("First")

        with pytest.raises(OSError, match="Compression error"):
            logger.info("Rotating")

        logger.info("Second")

    check_dir(
        tmp_path,
        files=[
            ("test.2020-01-01_00-00-00_000000.log", "First\n"),
            ("test.log", "Second\n"),
        ],
    )


@pytest.mark.parametrize("mode", ["w", "a"])
def test_retention_error_during_rotation_mode(freeze_time, tmp_path, mode):
    with freeze_time("2020-01-01"):
        retention = Mock(side_effect=OSError("Retention error"))
        logger.add(
            tmp_path / "test.log",
            rotation=Mock(side_effect=[False, True, False]),
            retention=retention,
            format="{message}",
            mode=mode,
            catch=False,
        )
        logger.info("First")

        with pytest.raises(OSError, match="Retention error"):
            logger.info("Rotating")

        logger.info("Second")

    check_dir(
        tmp_path,
        files=[
            ("test.2020-01-01_00-00-00_000000.log", "First\n"),
            ("test.log", "Second\n"),
        ],
    )


@pytest.mark.parametrize("mode", ["w", "a"])
def test_reopen_error_during_rotation_mode(freeze_time, tmp_path, mode):
    opener = Mock(wraps=os.open)

    with freeze_time("2020-01-01"):
        logger.add(
            tmp_path / "test.log",
            rotation=Mock(side_effect=[False, True, False]),
            format="{message}",
            mode=mode,
            opener=opener,
            catch=False,
        )
        logger.info("First")

        opener.side_effect = OSError("Re-open error")
        with pytest.raises(OSError, match="Re-open error"):
            logger.info("Rotating")

        opener.side_effect = None
        logger.info("Second")

    check_dir(
        tmp_path,
        files=[
            ("test.2020-01-01_00-00-00_000000.log", "First\n"),
            ("test.log", "Second\n"),
        ],
    )


def test_empty_rotation_condition_list():
    with pytest.raises(ValueError, match=r"^Must provide at least one rotation condition$"):
        logger.add("test.log", rotation=[])


def test_rename_error_during_rotation(tmp_path, monkeypatch):
    logger.add(tmp_path / "test.log", rotation=0, catch=False)
    rename = Mock(side_effect=PermissionError("Rename error"))

    with monkeypatch.context() as context:
        context.setattr(os, "rename", rename)
        with pytest.raises(OSError, match="same filename pattern"):
            logger.info("test")

    assert rename.call_count == 1


@pytest.mark.parametrize("rotation", [True, False])
def test_rotation_rejects_bool(rotation):
    with pytest.raises(
        TypeError,
        match=r"^Invalid rotation, it should be a size, a time, a timedelta, or a callable, "
        r"not a bool",
    ):
        logger.add("test.log", rotation=rotation)


@pytest.mark.parametrize(
    "rotation", [object(), os, datetime.date(2017, 11, 11), datetime.datetime.now(), 1j]
)
def test_invalid_rotation_type(rotation):
    with pytest.raises(TypeError):
        logger.add("test.log", rotation=rotation)


@pytest.mark.parametrize(
    "rotation",
    [
        "w-1",
        "h",
        "M",
        "w1at13",
        "www",
        "w",
        "K",
        "foobar MB",
        "01:00:00!UTC",
        "foobar",
        "__dict__",
    ],
)
def test_unparsable_rotation(rotation):
    with pytest.raises(ValueError, match=r"^Cannot parse rotation from: '[^']+'$"):
        logger.add("test.log", rotation=rotation)


@pytest.mark.parametrize(
    "rotation", ["-1 MB", -0.5, "-1e400 B", float("nan"), decimal.Decimal("-1")]
)
def test_invalid_size_rotation(rotation):
    with pytest.raises(ValueError, match=r"^Invalid rotation size"):
        logger.add("test.log", rotation=rotation)


@pytest.mark.parametrize("rotation", ["w7", "w10", "13 at w2", "[not|a|day] at 12:00"])
def test_invalid_day_rotation(rotation):
    with pytest.raises(ValueError, match=r"^Invalid day while parsing daytime: '[^']+'$"):
        logger.add("test.log", rotation=rotation)


@pytest.mark.parametrize(
    "rotation", ["2017.11.12", "11:99", "monday at 2017", "w5 at [not|a|time]"]
)
def test_invalid_time_rotation(rotation):
    with pytest.raises(ValueError, match=r"^Invalid time while parsing daytime: '[^']+'$"):
        logger.add("test.log", rotation=rotation)


@pytest.mark.parametrize("rotation", ["111.111.111 kb", "e KB"])
def test_invalid_value_size_rotation(rotation):
    with pytest.raises(ValueError, match=r"^Invalid float value while parsing size: '[^']+'$"):
        logger.add("test.log", rotation=rotation)


@pytest.mark.parametrize("rotation", ["2 days 8 foobar", "1 foobar 3 days", "3 Ki", "100iB"])
def test_invalid_unit_rotation_duration(rotation):
    with pytest.raises(ValueError, match=r"^Invalid unit value while parsing duration: '[^']+'$"):
        logger.add("test.log", rotation=rotation)


@pytest.mark.parametrize("rotation", ["e days", "1.2.3 days"])
def test_invalid_value_rotation_duration(rotation):
    with pytest.raises(ValueError, match=r"^Invalid float value while parsing duration: '[^']+'$"):
        logger.add("test.log", rotation=rotation)


@pytest.mark.parametrize(
    "rotation",
    [
        datetime.timedelta(0),
        datetime.timedelta(seconds=-1),
        "0 seconds",
        "-1 day",
    ],
)
def test_invalid_interval_rotation(tmp_path, rotation):
    with pytest.raises(ValueError, match=r"^Invalid rotation interval"):
        logger.add(tmp_path / "test.log", rotation=rotation)


@pytest.mark.parametrize("rotation", [0, 0.0, "0 B", "0 MB"])
def test_zero_size_rotation_is_allowed(tmp_path, rotation):
    logger.add(tmp_path / "test.log", rotation=rotation)


@pytest.mark.parametrize("rotation", ["1e14s", "1e20s", "1e309s"])
def test_out_of_range_rotation_duration(rotation):
    with pytest.raises(
        ValueError, match=r"^Duration out of range while parsing duration: '[^']+'$"
    ):
        logger.add("test.log", rotation=rotation)


@pytest.mark.parametrize(
    "rotation",
    [
        [None],
        ["10 MB", None],
        ("10 MB", None),
        {"10 MB", None},
        [["10 MB", None]],
    ],
)
def test_none_in_rotation_collection_rejected(tmp_path, rotation):
    with pytest.raises(TypeError, match=r"^Cannot infer rotation for objects of type: 'NoneType'$"):
        logger.add(tmp_path / "test.log", rotation=rotation)
