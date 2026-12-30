# fmt: off
import sys

from loguru import logger

logger.remove()
logger.add(sys.stderr, format="", colorize=True, backtrace=False, diagnose=True)


def fail():
    return 1 / 0


def func(x):
    return 1 / x


def debug_specifier():
    x = 7
    f"{x=}" and fail()


def debug_specifier_with_spaces():
    x = 7
    f"{x = }" and fail()


def debug_specifier_with_conversion():
    x = 7
    f"{x=!r}" and fail()


def debug_specifier_with_format_spec():
    x = 3.14
    f"{x=:.1f}" and fail()


def keyword_argument():
    x = 99
    y = 0
    f"{func(x=y)}"


with logger.catch():
    debug_specifier()

with logger.catch():
    debug_specifier_with_spaces()

with logger.catch():
    debug_specifier_with_conversion()

with logger.catch():
    debug_specifier_with_format_spec()

with logger.catch():
    keyword_argument()
