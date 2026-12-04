from loguru import logger
import asyncio
import sys

logger.remove()

# We're truly only testing whether the tests succeed, we do not care about the formatting.
# These should be regular Pytest test cases, but that is not possible because the syntax is not valid in Python 3.5.
logger.add(lambda m: None, format="", diagnose=True, backtrace=True, colorize=True)

def test_decorate_async_generator():
    @logger.catch(reraise=True)
    async def generator(x, y):
        yield x
        yield y

    async def coro():
        out = []
        async for val in generator(1, 2):
            out.append(val)
        return out

    res = asyncio.run(coro())
    assert res == [1, 2]


def test_decorate_async_generator_with_error():
    @logger.catch(reraise=False)
    async def generator(x, y):
        yield x
        yield y
        raise ValueError

    async def coro():
        out = []
        async for val in generator(1, 2):
            out.append(val)
        return out

    res = asyncio.run(coro())
    assert res == [1, 2]

def test_decorate_async_generator_with_error_reraised():
    @logger.catch(reraise=True)
    async def generator(x, y):
        yield x
        yield y
        raise ValueError

    async def coro():
        out = []
        try:
            async for val in generator(1, 2):
                out.append(val)
        except ValueError:
            pass
        else:
            raise AssertionError("ValueError not raised")
        return out

    res = asyncio.run(coro())
    assert res == [1, 2]


def test_decorate_async_generator_then_async_send():
    @logger.catch
    async def generator(x, y):
        yield x
        yield y

    async def coro():
        gen = generator(1, 2)
        await gen.asend(None)
        await gen.asend(None)
        try:
            await gen.asend(None)
        except StopAsyncIteration:
            pass
        else:
            raise AssertionError("StopAsyncIteration not raised")

    asyncio.run(coro())


def test_decorate_async_generator_then_async_throw():
    @logger.catch
    async def generator(x, y):
        yield x
        yield y

    async def coro():
        gen = generator(1, 2)
        await gen.asend(None)
        try:
            await gen.athrow(ValueError)
        except StopAsyncIteration:
            pass
        else:
            raise AssertionError("StopAsyncIteration not raised")

    asyncio.run(coro())


def test_decorate_async_generator_then_async_throw_with_handled_error():
    @logger.catch
    async def generator():
        try:
            yield 1
        except ValueError:
            pass

    async def coro():
        gen = generator()
        await gen.asend(None)
        try:
            await gen.athrow(ValueError)
        except StopAsyncIteration:
            pass
        else:
            raise AssertionError("StopAsyncIteration not raised")

    asyncio.run(coro())


def test_decorate_async_generator_caller_context():
    records = []
    outputs_no_bt = []
    outputs_bt = []

    hid_rec = logger.add(lambda m: records.append(m.record))
    hid_no_bt = logger.add(
        lambda m: outputs_no_bt.append(str(m)),
        format="{message}",
        backtrace=False,
        diagnose=False,
        colorize=False,
    )
    hid_bt = logger.add(
        lambda m: outputs_bt.append(str(m)),
        format="{message}",
        backtrace=True,
        diagnose=False,
        colorize=False,
    )

    try:
        @logger.catch(reraise=False)
        async def generator():
            yield 1
            raise ValueError("boom")

        async def coro():
            out = []
            async for val in generator():
                out.append(val)
            return out

        assert asyncio.run(coro()) == [1]
    finally:
        logger.remove(hid_rec)
        logger.remove(hid_no_bt)
        logger.remove(hid_bt)

    assert len(records) == 1
    assert records[0]["name"] == "__main__"
    assert records[0]["file"].name == "decorate_async_generator.py"
    assert records[0]["function"] == "coro"
    assert "An error has been caught in function 'coro'" in records[0]["message"]

    assert len(outputs_no_bt) == 1
    assert "_collections_abc" not in outputs_no_bt[0]
    assert "in __anext__" not in outputs_no_bt[0]
    assert ", in coro\n" in outputs_no_bt[0]
    assert ", in generator\n" in outputs_no_bt[0]

    assert len(outputs_bt) == 1
    assert "_collections_abc" not in outputs_bt[0]
    assert "in __anext__" not in outputs_bt[0]
    assert any(line.startswith("> File ") and line.endswith(", in coro") for line in outputs_bt[0].splitlines())


def test_decorate_async_generator_aclose_with_error():
    records = []
    outputs = []

    hid_rec = logger.add(lambda m: records.append(m.record))
    hid_out = logger.add(
        lambda m: outputs.append(str(m)),
        format="{message}",
        backtrace=False,
        diagnose=False,
        colorize=False,
    )

    try:
        @logger.catch(reraise=False)
        async def generator():
            try:
                yield 1
            finally:
                raise RuntimeError("cleanup failed")

        async def coro():
            gen = generator()
            assert await gen.asend(None) == 1
            await gen.aclose()

        asyncio.run(coro())
    finally:
        logger.remove(hid_rec)
        logger.remove(hid_out)

    assert len(records) == 1
    assert records[0]["name"] == "__main__"
    assert records[0]["file"].name == "decorate_async_generator.py"
    assert records[0]["function"] == "coro"
    assert "An error has been caught in function 'coro'" in records[0]["message"]

    assert len(outputs) == 1
    assert "_collections_abc" not in outputs[0]
    assert "in aclose" not in outputs[0]
    assert ", in coro\n" in outputs[0]
    assert "RuntimeError: cleanup failed" in outputs[0]


def test_decorate_async_generator_aclose_with_error_reraised():
    records = []
    hid_rec = logger.add(lambda m: records.append(m.record))

    try:
        @logger.catch(reraise=True)
        async def generator():
            try:
                yield 1
            finally:
                raise RuntimeError("cleanup reraised")

        async def coro():
            gen = generator()
            assert await gen.asend(None) == 1
            try:
                await gen.aclose()
            except RuntimeError:
                pass
            else:
                raise AssertionError("RuntimeError not raised")

        asyncio.run(coro())
    finally:
        logger.remove(hid_rec)

    assert len(records) == 1
    assert records[0]["function"] == "coro"


def test_decorate_async_generator_aclose_ignored_generator_exit():
    records = []
    hid_rec = logger.add(lambda m: records.append(m.record))

    try:
        @logger.catch(reraise=False)
        async def generator():
            try:
                yield 1
            except GeneratorExit:
                yield 2

        async def coro():
            gen = generator()
            assert await gen.asend(None) == 1
            await gen.aclose()
            try:
                await gen.asend(None)
            except StopAsyncIteration:
                pass

        asyncio.run(coro())
    finally:
        logger.remove(hid_rec)

    assert len(records) == 1
    assert records[0]["function"] == "coro"
    assert records[0]["exception"].type is RuntimeError


def test_decorate_async_generator_aclose_normal_with_base_exception():
    records = []
    hid_rec = logger.add(lambda m: records.append(m.record))

    try:
        @logger.catch(BaseException)
        async def generator():
            yield 1
            yield 2

        async def coro():
            gen = generator()
            assert await gen.asend(None) == 1
            await gen.aclose()

        asyncio.run(coro())
    finally:
        logger.remove(hid_rec)

    assert records == []


test_decorate_async_generator()
test_decorate_async_generator_with_error()
test_decorate_async_generator_with_error_reraised()
test_decorate_async_generator_then_async_send()
test_decorate_async_generator_then_async_throw()
test_decorate_async_generator_then_async_throw_with_handled_error()
test_decorate_async_generator_caller_context()
test_decorate_async_generator_aclose_with_error()
test_decorate_async_generator_aclose_with_error_reraised()
test_decorate_async_generator_aclose_ignored_generator_exit()
test_decorate_async_generator_aclose_normal_with_base_exception()

logger.add(sys.stderr, format="{message}")
logger.info("Done")
