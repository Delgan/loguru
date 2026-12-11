import multiprocessing
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

from loguru import _record_queue
from loguru._error_interceptor import ErrorInterceptor


@pytest.fixture
def record_queue():
    queue = _record_queue.RecordQueue(
        multiprocessing.get_context("spawn"), ErrorInterceptor(True, 1), 1
    )
    yield queue
    queue.stop()
    queue.close()


def test_stop_before_first_record(record_queue):
    record_queue.stop()
    record_queue.put("record")
    record_queue.stop()
    assert record_queue._receiver.poll(10)
    assert record_queue.get() == "record"


def test_concurrent_first_records_share_one_broker(record_queue, monkeypatch):
    ready = threading.Barrier(2, timeout=10)
    lock = threading.Lock()
    brokers = []

    class SynchronizedLock:
        def __enter__(self):
            ready.wait()
            lock.acquire()

        def __exit__(self, *args):
            lock.release()

    def create_broker(**kwargs):
        broker = threading.Thread(**kwargs)
        brokers.append(broker)
        return broker

    monkeypatch.setattr(record_queue, "_init_lock", SynchronizedLock())
    monkeypatch.setattr(_record_queue, "Thread", create_broker)

    with ThreadPoolExecutor(max_workers=2) as workers:
        first = workers.submit(record_queue.put, "first")
        second = workers.submit(record_queue.put, "second")
        first.result(timeout=10)
        second.result(timeout=10)
    record_queue.stop()
    assert len(brokers) == 1
    records = []
    for _ in range(2):
        assert record_queue._receiver.poll(10)
        records.append(record_queue.get())
    assert sorted(records) == ["first", "second"]


def test_broker_reports_pipe_write_error(record_queue, capsys):
    record_queue._receiver.close()
    record_queue.put("undeliverable")
    record_queue.stop()
    assert "Logging error in Loguru Handler #1" in capsys.readouterr().err
