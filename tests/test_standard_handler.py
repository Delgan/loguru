import multiprocessing
import os
import sys
import threading
import time
from datetime import datetime, timezone
from logging import FileHandler, Filter, Formatter, Handler, NullHandler, StreamHandler

import pytest

from loguru import logger


class RejectAllFilter(Filter):
    def filter(self, record):
        return False


def worker(logger):
    logger.info("A message")
    logger.complete()


def test_stream_handler(capsys):
    logger.add(StreamHandler(sys.stderr), format="{level} {message}")
    logger.info("test")
    logger.remove()
    logger.warning("nope")

    out, err = capsys.readouterr()
    assert out == ""
    assert err == "INFO test\n"


def test_file_handler(tmp_path):
    file = tmp_path / "test.log"
    logger.add(FileHandler(str(file)), format="{message} {level.name}")
    logger.info("test")
    logger.remove()
    logger.warning("nope")

    assert file.read_text() == "test INFO\n"


def test_null_handler(capsys):
    logger.add(NullHandler())
    logger.error("nope")
    logger.remove()

    out, err = capsys.readouterr()
    assert out == ""
    assert err == ""


def test_extra_dict(capsys):
    handler = StreamHandler(sys.stdout)
    formatter = Formatter("%(extra)s %(message)s")
    handler.setFormatter(formatter)
    logger.add(handler, format="<{extra[abc]}> {message}", catch=False)
    logger.bind(abc=123).info("Extra!")
    out, err = capsys.readouterr()
    assert out == "{'abc': 123} <123> Extra!\n"
    assert err == ""


def test_no_conflict_with_extra_dict(capsys):
    handler = StreamHandler(sys.stdout)
    logger.add(handler, format="{message}", catch=False)
    logger.bind(args=True, name="foobar", message="Wut?").info("OK!")
    out, err = capsys.readouterr()
    assert out == "OK!\n"
    assert err == ""


def test_no_exception():
    result = None

    class NoExceptionHandler(Handler):
        def emit(self, record):
            nonlocal result
            result = bool(not record.exc_info)

    logger.add(NoExceptionHandler())

    try:
        1 / 0  # noqa: B018
    except ZeroDivisionError:
        logger.exception("Error")

    assert result is False


def test_exception(capsys):
    result = None

    class ExceptionHandler(Handler):
        def emit(self, record):
            nonlocal result
            result = bool(record.exc_info)

    logger.add(ExceptionHandler())

    try:
        1 / 0  # noqa: B018
    except ZeroDivisionError:
        logger.exception("Error")

    assert result is True


def test_exception_formatting(tmp_path):
    file = tmp_path / "test.log"
    logger.add(FileHandler(str(file)), format="{message}")

    try:
        1 / 0  # noqa: B018
    except ZeroDivisionError:
        logger.exception("Error")

    result = file.read_text()
    lines = result.strip().splitlines()

    error = "ZeroDivisionError: division by zero"

    assert lines[1].startswith("Traceback")
    assert lines[-1] == error
    assert result.count(error) == 1


@pytest.mark.parametrize("dynamic_format", [False, True])
def test_standard_formatter(capsys, dynamic_format):
    def format_(x):
        return "{level.no} {message} [Not Chopped]"

    if not dynamic_format:
        format_ = format_(None)

    handler = StreamHandler(sys.stdout)
    formatter = Formatter("%(message)s %(levelname)s")
    handler.setFormatter(formatter)
    logger.add(handler, format=format_)
    logger.info("Test")
    out, err = capsys.readouterr()
    assert out == "20 Test [Not Chopped] INFO\n"
    assert err == ""


@pytest.mark.parametrize("dynamic_format", [False, True])
def test_standard_formatter_with_new_line(capsys, dynamic_format):
    def format_(x):
        return "{level.no} {message}\n"

    if not dynamic_format:
        format_ = format_(None)

    handler = StreamHandler(sys.stdout)
    formatter = Formatter("%(message)s %(levelname)s")
    handler.setFormatter(formatter)
    logger.add(handler, format=format_)
    logger.info("Test")
    out, err = capsys.readouterr()
    assert out == "20 Test\n INFO\n"
    assert err == ""


@pytest.mark.parametrize("dynamic_format", [False, True])
def test_raw_standard_formatter(capsys, dynamic_format):
    def format_(x):
        return "{level.no} {message} [Not Chopped]"

    if not dynamic_format:
        format_ = format_(None)

    handler = StreamHandler(sys.stdout)
    formatter = Formatter("%(message)s %(levelname)s")
    handler.setFormatter(formatter)
    logger.add(handler, format=format_)
    logger.opt(raw=True).info("Test")
    out, err = capsys.readouterr()
    assert out == "Test INFO\n"
    assert err == ""


@pytest.mark.parametrize("dynamic_format", [False, True])
def test_raw_standard_formatter_with_new_line(capsys, dynamic_format):
    def format_(x):
        return "{level.no} {message}\n"

    if not dynamic_format:
        format_ = format_(None)

    handler = StreamHandler(sys.stdout)
    formatter = Formatter("%(message)s %(levelname)s")
    handler.setFormatter(formatter)
    logger.add(handler, format=format_)
    logger.opt(raw=True).info("Test")
    out, err = capsys.readouterr()
    assert out == "Test INFO\n"
    assert err == ""


def test_standard_formatter_with_non_standard_level_name(capsys):
    handler = StreamHandler(sys.stdout)
    formatter = Formatter("%(levelno)s | %(levelname)s | %(message)s")
    handler.setFormatter(formatter)
    logger.add(handler, format="{message}")
    logger.success("Test")
    out, err = capsys.readouterr()
    assert out == "25 | SUCCESS | Test\n"
    assert err == ""


def test_standard_formatter_with_custom_level_name(capsys):
    handler = StreamHandler(sys.stdout)
    formatter = Formatter("%(levelno)s | %(levelname)s | %(message)s")
    handler.setFormatter(formatter)
    logger.add(handler, format="{message}")
    logger.level("CUSTOM", no=35)
    logger.log("CUSTOM", "Test")
    out, err = capsys.readouterr()
    assert out == "35 | CUSTOM | Test\n"
    assert err == ""


def test_standard_formatter_with_unregistered_level(capsys):
    handler = StreamHandler(sys.stdout)
    formatter = Formatter("%(levelno)s | %(levelname)s | %(message)s")
    handler.setFormatter(formatter)
    logger.add(handler, format="{message}")
    logger.log(45, "Test")
    out, err = capsys.readouterr()
    assert out == "45 | Level 45 | Test\n"
    assert err == ""


def test_standard_handler_with_configured_filter(capsys):
    handler = StreamHandler(sys.stdout)
    filter_ = RejectAllFilter()
    logger.add(handler, format="{message}")
    logger.info("a")
    handler.addFilter(filter_)
    logger.info("b")
    handler.removeFilter(filter_)
    logger.info("c")
    out, err = capsys.readouterr()
    assert out == "a\nc\n"
    assert err == ""


def test_standard_handler_with_configured_level(capsys):
    handler = StreamHandler(sys.stdout)
    logger.add(handler, format="{message}")
    logger.info("a")
    handler.setLevel("WARNING")
    logger.info("b")
    handler.setLevel("INFO")
    logger.info("c")
    out, err = capsys.readouterr()
    assert out == "a\nc\n"
    assert err == ""


def test_time_info_with_patched_time():
    records = []
    handler = Handler()
    handler.emit = records.append
    time_ = datetime(2020, 1, 2, 3, 4, 5, 123456, tzinfo=timezone.utc)

    logger.add(handler, format="{message}")
    logger.patch(lambda record: record.update(time=time_)).info("Test")

    (record,) = records
    assert record.created == time_.timestamp()
    assert record.msecs == 123


def test_time_info_with_enqueue():
    records = []
    times = []
    release = threading.Event()

    class BlockingHandler(Handler):
        def emit(self, record):
            release.wait(timeout=10)
            records.append(record)

    logger.add(BlockingHandler(), format="{message}", enqueue=True)
    logger.add(lambda message: times.append(message.record["time"].timestamp()))

    logger.info("First")
    logger.info("Second")
    time.sleep(0.1)
    release.set()
    logger.complete()

    assert [record.created for record in records] == times
    delay = (records[1].relativeCreated - records[0].relativeCreated) / 1000
    assert delay == pytest.approx(times[1] - times[0], abs=0.001)


def test_thread_info_with_enqueue(capsys):
    handler = StreamHandler(sys.stdout)
    handler.setFormatter(Formatter("%(threadName)s %(thread)d"))

    logger.add(handler, format="{message}", enqueue=True)

    thread = threading.Thread(target=worker, args=(logger,), name="test-thread")
    thread.start()
    thread.join()

    out, err = capsys.readouterr()
    assert out == "{} {}\n".format(thread.name, thread.ident)
    assert err == ""


@pytest.mark.skipif(os.name == "nt", reason="Windows does not support forking")
def test_process_info_with_enqueue_fork(capsys):
    handler = StreamHandler(sys.stdout)
    handler.setFormatter(Formatter("%(processName)s %(process)d"))

    context = multiprocessing.get_context("fork")

    logger.add(handler, format="{message}", enqueue=True, context=context)

    process = context.Process(target=worker, args=(logger,), name="test-process")
    process.start()
    process.join()

    out, err = capsys.readouterr()
    assert out == "{} {}\n".format(process.name, process.ident)
    assert err == ""


def test_process_info_with_enqueue_spawn(capsys):
    handler = StreamHandler(sys.stdout)
    handler.setFormatter(Formatter("%(processName)s %(process)d"))

    context = multiprocessing.get_context("spawn")

    logger.add(handler, format="{message}", enqueue=True, context=context)

    process = context.Process(target=worker, args=(logger,), name="test-process")
    process.start()
    process.join()

    out, err = capsys.readouterr()
    assert out == "{} {}\n".format(process.name, process.ident)
    assert err == ""
