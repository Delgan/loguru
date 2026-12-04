import sys

from loguru import logger

logger.remove()
logger.add(sys.stderr, format="", diagnose=False, backtrace=False, colorize=False)


class FalsyError(Exception):
    def __bool__(self):
        return False


def cause():
    try:
        1 / 0
    except ZeroDivisionError as e:
        raise FalsyError("Explicit") from e


def context():
    try:
        1 / 0
    except ZeroDivisionError:
        raise FalsyError("Implicit")


with logger.catch():
    cause()

with logger.catch():
    context()
