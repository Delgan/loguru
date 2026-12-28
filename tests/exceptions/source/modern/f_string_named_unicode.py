# fmt: off
import sys

from loguru import logger

logger.remove()
logger.add(sys.stderr, format="", colorize=True, backtrace=False, diagnose=True)


def named_escapes():
    f"\N{BULLET}" + f"\N{DEGREE SIGN}\N{BULLET}" + f"{{ \N{BULLET} }}" and literal_backslashes()


def literal_backslashes():
    rf"\N{{BULLET}}" + f"\\N{{BULLET}}" + f"\\\N{BULLET}" and unclosed_escape()


def unclosed_escape():
    rf"\N{{" + f"\\N{{" and divide_by_zero()


def divide_by_zero():
    f"\N{BULLET} {1 / 0}"


with logger.catch():
    named_escapes()
