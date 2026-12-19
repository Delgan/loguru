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
    assert result == parse("<red>2**8 = 256</red>\n")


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
    assert result == parse("2**8 = 256")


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
    assert result == parse("<red>2**8 = 256</red>")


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
@pytest.mark.parametrize(
    "options",
    [{}, {"colors": True}, {"raw": True}, {"raw": True, "colors": True}],
)
class TestTemplateStringBracesInValues:
    def test_braces_in_value_not_formatted_with_kwargs(self, writer, options):
        logger.add(writer, format="{message}", colorize=False)

        text = "ref {order_id}"
        logger.opt(**options).info(Template("Got ", Interpolation(text)), order_id=42)

        assert writer.read().strip() == parse("Got ref {order_id}")

    def test_dict_value_not_formatted_with_kwargs(self, writer, options):
        logger.add(writer, format="{message}", colorize=False)

        payload = {"id": 7}
        logger.opt(**options).info(Template("Got ", Interpolation(payload)), order_id=42)

        assert writer.read().strip() == parse("Got {'id': 7}")

    def test_placeholder_in_literal_still_formatted(self, writer, options):
        logger.add(writer, format="{message}", colorize=False)

        text = "{order_id}"
        logger.opt(**options).info(
            # Equivalent to t"Order {{order_id}}: {text}", as t-strings unescape literal braces.
            Template("Order {order_id}: ", Interpolation(text)),
            order_id=42,
        )

        assert writer.read().strip() == parse("Order 42: {order_id}")

    def test_braces_in_value_not_formatted_with_args(self, writer, options):
        logger.add(writer, format="{message}", colorize=False)

        text = "{0} {{x}}"
        # Equivalent to t"{0}{text}", as t-strings unescape literal braces.
        logger.opt(**options).info(Template("{0}", Interpolation(text)), "a")

        assert writer.read().strip() == parse("a{0} {{x}}")

    def test_unmatched_brace_in_value_with_kwargs(self, writer, options):
        logger.add(writer, format="{message}", colorize=False)

        text = "open { brace"
        logger.opt(**options).info(Template(Interpolation(text)), key="value")

        assert writer.read().strip() == parse("open { brace")

    def test_nested_template_value_braces_with_kwargs(self, writer, options):
        logger.add(writer, format="{message}", colorize=False)

        inner_value = "{key}"
        inner = Template("{key}=", Interpolation(inner_value))
        logger.opt(**options).info(Template("outer ", Interpolation(inner)), key="K")

        assert writer.read().strip() == parse("outer K={key}")

    def test_template_field_kept_unescaped(self, writer, options):
        records = []
        logger.add(lambda m: records.append(m.record), format="{message}", colorize=False)

        text = "{key}"
        logger.opt(**options).info(Template("a ", Interpolation(text)), key="K")

        assert records[0]["template"] == "a {key}"

    def test_braces_in_value_without_args(self, writer, options):
        logger.add(writer, format="{message}", colorize=False)

        text = "{key} {{x}}"
        logger.opt(**options).info(Template(Interpolation(text)))

        assert writer.read().strip() == parse("{key} {{x}}")
