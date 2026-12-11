import multiprocessing
from multiprocessing.reduction import ForkingPickler

from loguru._record_queue import RecordQueue


def test_finish_delivers_accepted_records_before_stop():
    queue = RecordQueue(multiprocessing.get_context("spawn"))
    try:
        assert queue.put("before")
        queue.finish()
        assert not queue.put("after")
        assert ForkingPickler.loads(queue.receive()) == "before"
        assert queue.receive() == b""
    finally:
        queue.close()
