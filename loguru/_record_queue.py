from multiprocessing.reduction import ForkingPickler


class RecordQueue:
    """Publish records in pipe order, including the final stop frame."""

    def __init__(self, context):
        self._lock = context.Lock()
        self._receiver, self._sender = context.Pipe(duplex=False)
        self._closed = context.RawValue("b", False)

    def put(self, item):
        payload = ForkingPickler.dumps(item)
        with self._lock:
            if self._closed.value:
                return False
            self._sender.send_bytes(payload)
            return True

    def finish(self):
        with self._lock:
            self._sender.send_bytes(b"")
            self._closed.value = True

    def receive(self):
        return self._receiver.recv_bytes()

    def close(self):
        self._receiver.close()
        self._sender.close()
