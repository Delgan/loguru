import collections
import multiprocessing
import os
from multiprocessing.reduction import ForkingPickler
from multiprocessing.util import Finalize
from threading import Condition, Lock, Thread


class RecordQueue:
    """A multiprocessing-safe queue used to transfer records without blocking producers."""

    def __init__(self, multiprocessing_context, error_interceptor, handler_id):
        self._error_interceptor = error_interceptor
        self._handler_id = handler_id

        if multiprocessing_context is None:
            multiprocessing_context = multiprocessing

        self._lock = multiprocessing_context.Lock()
        self._receiver, self._sender = multiprocessing_context.Pipe(duplex=False)
        self._is_closed = multiprocessing_context.Event()

        self._sentinel_stop = object()
        self._sentinel_close = object()

        self._init_process_state()

    def _init_process_state(self):
        self._buffer = collections.deque()
        self._condition = Condition()
        self._init_lock = Lock()
        self._broker_thread = None
        self._broker_pid = None
        self._finalize = None

    def put(self, item):
        """Serialize and enqueue an item without waiting for pipe capacity."""
        payload = ForkingPickler.dumps(item)
        self._ensure_broker()
        with self._condition:
            self._buffer.append(payload)
            self._condition.notify()

    def get(self):
        """Get the next item, blocking until one is available."""
        return ForkingPickler.loads(self._receiver.recv_bytes())

    def put_final(self, item):
        """Enqueue one last item and prevent items after it from being written."""
        payload = ForkingPickler.dumps(item)
        self._ensure_broker()
        with self._condition:
            self._buffer.append(self._sentinel_close)
            self._buffer.append(payload)
            self._condition.notify()

    def stop(self):
        """Flush items pending in this process and stop its broker thread."""
        if self._broker_pid != os.getpid() or self._broker_thread is None:
            return
        if self._broker_thread.is_alive():
            with self._condition:
                self._buffer.append(self._sentinel_stop)
                self._condition.notify()
            self._broker_thread.join()
        finalize = self._finalize
        self._finalize = None
        if finalize is not None:
            finalize.cancel()

    def close(self):
        """Close the pipe ends owned by this process."""
        self._buffer.clear()
        self._receiver.close()
        self._sender.close()

    def is_closed(self):
        """Return whether the queue was closed by the owner process."""
        return self._is_closed.is_set()

    def _ensure_broker(self):
        pid = os.getpid()
        if (
            self._broker_pid == pid
            and self._broker_thread is not None
            and self._broker_thread.is_alive()
        ):
            return

        with self._init_lock:
            if (
                self._broker_pid == pid
                and self._broker_thread is not None
                and self._broker_thread.is_alive()
            ):
                return

            # After a fork, buffered items are still handled by the parent process broker.
            self._buffer = collections.deque()
            self._condition = Condition()
            self._broker_pid = pid
            self._finalize = Finalize(self, self.stop, exitpriority=0)
            self._broker_thread = Thread(
                target=self._threaded_broker,
                daemon=True,
                name="loguru-broker-%d" % self._handler_id,
            )
            self._broker_thread.start()

    def _threaded_broker(self):
        is_final = False

        while True:
            with self._condition:
                while not self._buffer:
                    self._condition.wait()
                entry = self._buffer.popleft()

            if entry is self._sentinel_close:
                is_final = True
                continue

            if entry is self._sentinel_stop:
                break

            payload = entry

            try:
                with self._lock:
                    if self._is_closed.is_set():
                        continue
                    self._sender.send_bytes(payload)
                    if is_final:
                        self._is_closed.set()
            except Exception:
                self._error_interceptor.print(None)

    def __getstate__(self):
        state = self.__dict__.copy()
        state["_buffer"] = None
        state["_condition"] = None
        state["_init_lock"] = None
        state["_broker_thread"] = None
        state["_broker_pid"] = None
        state["_finalize"] = None
        return state

    def __setstate__(self, state):
        self.__dict__.update(state)
        self._init_process_state()
