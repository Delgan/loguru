from loguru import logger
import asyncio
import sys

logger.remove()

# These should be regular Pytest test cases, but that is not possible because the syntax is not valid in Python 3.5.
messages = []
logger.add(messages.append, format="{message} {extra}")


@logger.contextualize(foo=123)
async def generator(x, y):
    logger.info("Start")
    try:
        yield x
        yield y
    except ValueError:
        logger.info("Thrown")


@logger.contextualize(foo=123)
async def nested():
    with logger.contextualize(bar=456):
        logger.info("Before")
        yield
        logger.info("After")
    logger.info("End")


async def coro():
    out = []
    async for val in generator(1, 2):
        out.append(val)

    gen = generator(3, 4)
    await gen.asend(None)
    try:
        await gen.athrow(ValueError)
    except StopAsyncIteration:
        pass
    else:
        raise AssertionError("StopAsyncIteration not raised")

    async for _ in nested():
        logger.info("Between")

    return out


assert asyncio.run(coro()) == [1, 2]
logger.info("Outside")

assert messages == [
    "Start {'foo': 123}\n",
    "Start {'foo': 123}\n",
    "Thrown {'foo': 123}\n",
    "Before {'foo': 123, 'bar': 456}\n",
    "Between {}\n",
    "After {'foo': 123, 'bar': 456}\n",
    "End {'foo': 123}\n",
    "Outside {}\n",
]

logger.add(sys.stderr, format="{message}")
logger.info("Done")
