import asyncio

import pytest

from ant_nest import ant as ant_module
from ant_nest.ant import Ant, CliAnt
from ant_nest.pipelines import Pipeline


@pytest.mark.asyncio
async def test_ant(http_requests):
    class TestPipeline(Pipeline):
        def __init__(self):
            super().__init__()
            self.count = 0

        async def on_spider_open(self):
            pass

        async def on_spider_close(self):
            raise Exception("This exception will be suppressed")

        def process(self, obj):
            self.count += 1
            return obj

    class TestAnt(Ant):
        item_pipelines = [TestPipeline()]
        finished = False

        async def run(self):
            await self.request("http://test.com")
            await self.collect(object())
            self.finished = True

    ant = TestAnt()
    assert ant.name == "TestAnt"
    await ant.main()
    # exceptions in "run" are suppressed, so check the results outside
    assert ant.finished
    assert ant.item_pipelines[0].count == 1
    assert len(http_requests) == 1

    class Test2Ant(TestAnt):
        async def run(self):
            raise Exception("This exception will be suppressed")

    await Test2Ant().main()


@pytest.mark.asyncio
async def test_close_with_broken_pipeline():
    class BrokenPipeline(Pipeline):
        def on_spider_close(self):
            raise TypeError("Test error")

    class ClosePipeline(Pipeline):
        closed = False

        def on_spider_close(self):
            self.closed = True

    class TestAnt(Ant):
        item_pipelines = [BrokenPipeline(), BrokenPipeline(), ClosePipeline()]

        async def run(self):
            pass

    ant = TestAnt()
    with pytest.raises(TypeError):
        await ant.close()
    await asyncio.sleep(0)
    assert ant.item_pipelines[-1].closed
    assert ant.client.is_closed
    assert ant.reporter._log_task.cancelled()


@pytest.mark.asyncio
async def test_spawn_in_task():
    class TestAnt(Ant):
        def __init__(self):
            super().__init__()
            self.pages = []

        async def crawl(self, page):
            await asyncio.sleep(0.01)
            self.pages.append(page)
            if page < 3:
                self.pool.spawn(self.crawl(page + 1))

        async def run(self):
            self.pool.spawn(self.crawl(1))

    ant = TestAnt()
    await ant.main()
    assert ant.pages == [1, 2, 3]
    # the pool is closed at last
    assert not ant.pool.running


@pytest.mark.asyncio
async def test_auth(http_requests, monkeypatch):
    monkeypatch.setitem(ant_module.settings.HTTPX_CONFIG, "auth", ("user", "pwd"))
    ant = CliAnt()
    await ant.request("http://test.com")
    assert http_requests[-1].headers["authorization"].startswith("Basic ")
    await ant.request("http://test.com", auth=None)
    assert "authorization" not in http_requests[-1].headers
    await ant.close()


@pytest.mark.asyncio
async def test_pipelines():
    class TestPipeline(Pipeline):
        async def process(self, obj):
            raise TypeError("Test error")

        def on_spider_open(self):
            raise TypeError("Test error")

        def on_spider_close(self):
            raise TypeError("Test error")

    class TestAnt(Ant):
        item_pipelines = [TestPipeline()]

        async def run(self):
            return None

    pls = [Pipeline() for x in range(10)]
    obj = object()
    ant = TestAnt()
    assert obj is await ant._pipe(obj, pls)
    # with exception
    pls[5] = TestPipeline()
    with pytest.raises(TypeError):
        await ant._pipe(obj, pls)
    # exception will be ignored in "open" and "close" method
    with pytest.raises(TypeError):
        await ant.open()
    with pytest.raises(TypeError):
        await ant.close()


@pytest.mark.asyncio
async def test_request(http_requests):
    base_url = "http://test.com/"

    ant = CliAnt()
    res = await ant.request(base_url)
    assert res.status_code == 200
    # redirect
    res = await ant.request(base_url + "redirect")
    assert res.status_code == 200
    assert res.url.path == "/anything"
    # method
    for method in ["GET", "POST", "DELETE", "PUT", "PATCH", "HEAD"]:
        res = await ant.request(base_url + "anything", method=method)
        assert res.status_code == 200
        if method != "HEAD":
            assert res.json()["method"] == method
        else:
            assert res.text == ""
    # with stream
    res = await ant.request(base_url + "anything", stream=True)
    assert res.status_code == 200
    async for _ in res.aiter_bytes():
        pass
    assert res.is_stream_consumed

    await ant.close()


@pytest.mark.asyncio
async def test_ant_main():
    """Pipeline closed before scheduled coroutines done?"""

    class TestPipeline(Pipeline):
        awake = True

        async def on_spider_close(self):
            self.awake = False

    class TestAnt(Ant):
        item_pipelines = [TestPipeline()]

        in_error = False

        async def run(self):
            self.pool.spawn(self.long_cor())

        async def long_cor(self):
            await asyncio.sleep(1)
            self.in_error = not self.item_pipelines[0].awake

    ant = TestAnt()
    await ant.main()
    assert not ant.in_error
