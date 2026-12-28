import sys
from unittest.mock import MagicMock

import pytest

from loguru import logger

from .conftest import parse

if sys.version_info >= (3, 14):
    from string.templatelib import Interpolation, Template


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string(writer):
    logger.add(writer, format="{message}", colorize=False)

    # We can't just use t"2**8 = {2**8}", because its a syntax error before python-3.14.
    logger.info(Template("2**8 = ", Interpolation(2**8)))

    result = writer.read()
    assert result == "2**8 = 256\n"


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string_is_lazy(writer):
    logger.add(writer, level="INFO", format="{message}", colorize=False)

    debug_tracker = MagicMock()
    debug_tracker.__str__.return_value = "xxx"

    info_tracker = MagicMock()
    info_tracker.__str__.return_value = "xxx"

    logger.debug(Template("debug = ", Interpolation(debug_tracker)))
    logger.info(Template("info = ", Interpolation(info_tracker)))

    result = writer.read()
    assert len(result.strip().split("\n")) == 1
    assert result == "info = xxx\n"
    assert not debug_tracker.__str__.called
    assert info_tracker.__str__.called


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string_with_conversion_spec(writer):
    logger.add(writer, format="{message}", colorize=False)

    logger.info(Template("2**8 = ", Interpolation("2**8", "2**8", "r")))

    result = writer.read()
    assert result == "2**8 = '2**8'\n"


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string_with_format_spec(writer):
    logger.add(writer, format="{message}", colorize=False)

    logger.info(Template("2**8 = ", Interpolation(2**8, "2**8", None, ".2f")))

    result = writer.read()
    assert result == "2**8 = 256.00\n"


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string_with_two_consecutive_interpolations(writer):
    logger.add(writer, format="{message}", colorize=False)

    logger.info(Template("2**8 = ", Interpolation(5 * 5), Interpolation(2 * 3)))

    result = writer.read()
    assert result == "2**8 = 256\n"


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string_with_two_consecutive_strings(writer):
    logger.add(writer, format="{message}", colorize=False)

    logger.info(Template("2**8", " = ", Interpolation(2**8)))

    result = writer.read()
    assert result == "2**8 = 256\n"


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string_without_string(writer):
    logger.add(writer, format="{message}", colorize=False)

    logger.info(Template(Interpolation(2**8)))

    result = writer.read()
    assert result == "256\n"


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string_without_interpolation(writer):
    logger.add(writer, format="{message}", colorize=False)

    logger.info(Template("256"))

    result = writer.read()
    assert result == "256\n"


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string_nested(writer):
    inner = Template(Interpolation(2**8))
    template = Template("2**8 = ", Interpolation(inner))

    logger.add(writer, format="{message}", colorize=False)

    logger.info(template)

    result = writer.read()
    assert result == "2**8 = 256\n"


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string_with_colors(writer):
    logger.add(writer, format="{message}", colorize=True)

    logger.opt(colors=True).info(Template("<red>2**8 = ", Interpolation(2**8), "</red>"))

    result = writer.read()
    assert result == parse("<red>2**8 = 256</red>\n")


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string_with_colors_and_args(writer):
    logger.add(writer, format="{message}", colorize=True)

    logger.opt(colors=True).info(
        Template("<red>{calc} = ", Interpolation(2**8), "</red>"),
        calc="2**8",
    )

    result = writer.read()
    assert result == parse("<red>{calc} = 256</red>\n")


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string_with_raw(writer):
    logger.add(writer, format="{time} {message}", colorize=True)

    logger.opt(raw=True).info(Template("2**8 = ", Interpolation(2**8)))

    result = writer.read()
    assert result == parse("2**8 = 256")


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string_with_raw_and_args(writer):
    logger.add(writer, format="{time} {message}", colorize=True)

    logger.opt(raw=True).info(
        Template("{calc} = ", Interpolation(2**8)),
        calc="2**8",
    )

    result = writer.read()
    assert result == parse("{calc} = 256")


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string_with_raw_and_colors(writer):
    logger.add(writer, format="{time} {message}", colorize=True)

    logger.opt(raw=True, colors=True).info(Template("<red>2**8 = ", Interpolation(2**8), "</red>"))

    result = writer.read()
    assert result == parse("<red>2**8 = 256</red>")


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string_with_raw_and_colors_and_args(writer):
    logger.add(writer, format="{time} {message}", colorize=True)

    logger.opt(raw=True, colors=True).info(
        Template("<red>{calc} = ", Interpolation(2**8), "</red>"),
        calc="2**8",
    )

    result = writer.read()
    assert result == parse("<red>{calc} = 256</red>")


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string_with_interpolated_colors(writer):
    logger.add(writer, format="{message}", colorize=True)

    logger.opt(colors=True).info(
        Template(Interpolation("<red>"), "2**8 = 256", Interpolation("</red>"))
    )

    result = writer.read()
    assert result == parse("<red>2**8 = 256</red>\n")


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string_in_catch_message(writer):
    logger.add(writer, format=lambda _: "{level}: {message}\n", colorize=False)

    with logger.catch(message=Template("2**8 = ", Interpolation(2**8))):
        raise ValueError("An error occurred")

    result = writer.read()
    assert result == "ERROR: 2**8 = 256\n"


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
@pytest.mark.parametrize("colors", [True, False])
@pytest.mark.parametrize("value", ["ref {order_id}", "{}", "{", "}", "{{}}", {"id": 7}])
def test_template_string_value_with_braces_and_kwargs(writer, value, colors):
    logger.add(writer, format="{message} {extra[order_id]}", colorize=False)

    logger.opt(colors=colors).info(Template("Got ", Interpolation(value)), order_id=42)

    result = writer.read()
    assert result == "Got %s 42\n" % value


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
@pytest.mark.parametrize("colors", [True, False])
def test_template_string_value_with_braces_and_args(writer, colors):
    logger.add(writer, format="{message}", colorize=False)

    logger.opt(colors=colors).info(Template("Got {} ", Interpolation({"id": 7})), 42)

    result = writer.read()
    assert result == "Got {} {'id': 7}\n"


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
@pytest.mark.parametrize("colors", [True, False])
def test_template_string_value_with_braces_and_record(writer, colors):
    logger.add(writer, format="{message}", colorize=False)

    logger.opt(record=True, colors=colors).info(Template("Got ", Interpolation({"id": 7})))

    result = writer.read()
    assert result == "Got {'id': 7}\n"


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string_nested_value_with_braces_and_kwargs(writer):
    inner = Template("ref ", Interpolation("{order_id}"))

    logger.add(writer, format="{message}", colorize=False)

    logger.info(Template("Got ", Interpolation(inner)), order_id=42)

    result = writer.read()
    assert result == "Got ref {order_id}\n"


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string_with_lazy_kwargs(writer):
    logger.add(writer, format="{message} {extra[order_id]}", colorize=False)

    logger.opt(lazy=True).info(Template("Got ", Interpolation("{order_id}")), order_id=lambda: 42)

    result = writer.read()
    assert result == "Got {order_id} 42\n"


@pytest.mark.skipif(sys.version_info < (3, 14), reason="Template Strings not supported")
def test_template_string_with_kwargs_not_captured():
    records = []
    logger.add(lambda message: records.append(message.record))

    logger.opt(capture=False).info(Template("Got ", Interpolation("{order_id}")), order_id=42)

    assert records[0]["message"] == "Got {order_id}"
    assert records[0]["template"] == "Got {order_id}"
    assert records[0]["extra"] == {}
