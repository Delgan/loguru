import os
import threading
import weakref

if not hasattr(os, "register_at_fork"):

    def create_logger_lock():
        return threading.Lock()

    def create_handler_lock():
        return threading.Lock()

    def create_queue_lock():
        return threading.Lock()

else:
    # While forking, we need to sanitize all locks to make sure the child process doesn't run into
    # a deadlock (if a lock already acquired is inherited) and to protect sink from corrupted state.
    # The locks must be acquired in the same order as they are nested in the code, otherwise the
    # forking thread may hold one lock while waiting for another that can't be released. Logger
    # locks are acquired before handler ones (e.g. "remove()" calls "Handler.stop()" while holding
    # the logger lock). Likewise, handler locks are acquired before queue locks: a thread logging
    # with "enqueue=True" holds the handler lock while it waits for the writer thread to make room
    # in the queue, and the writer thread needs the queue lock to make progress.

    logger_locks = weakref.WeakSet()
    handler_locks = weakref.WeakSet()
    queue_locks = weakref.WeakSet()

    def acquire_locks():
        for lock in logger_locks:
            lock.acquire()

        for lock in handler_locks:
            lock.acquire()

        for lock in queue_locks:
            lock.acquire()

    def release_locks():
        for lock in logger_locks:
            lock.release()

        for lock in handler_locks:
            lock.release()

        for lock in queue_locks:
            lock.release()

    os.register_at_fork(
        before=acquire_locks,
        after_in_parent=release_locks,
        after_in_child=release_locks,
    )

    def create_logger_lock():
        lock = threading.Lock()
        logger_locks.add(lock)
        return lock

    def create_handler_lock():
        lock = threading.Lock()
        handler_locks.add(lock)
        return lock

    def create_queue_lock():
        lock = threading.Lock()
        queue_locks.add(lock)
        return lock
