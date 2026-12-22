import io
import json

import aiofiles
import httpx
import pytest

from ant_nest import pipelines as pls
from ant_nest.exceptions import Dropped


@pytest.mark.asyncio
async def test_pipeline():
    pl = pls.Pipeline()
    pl.process(httpx.Request("GET", "https://test.com"))


def test_response_filter_error_pipeline():
    pl = pls.ResponseFilterErrorPipeline()
    res = httpx.Response(
        200, request=httpx.Request("Get", "https://test.com"), content=b""
    )
    err_res = httpx.Response(
        403, request=httpx.Request("Get", "https://test.com"), content=b""
    )
    assert res is pl.process(res)
    with pytest.raises(Dropped):
        pl.process(err_res)


def test_request_duplicate_filter_pipeline():
    pl = pls.RequestDuplicateFilterPipeline()
    req = httpx.Request("GET", "http://test.com")
    assert pl.process(req) is req
    with pytest.raises(Dropped):
        pl.process(httpx.Request("GET", "http://test.com"))
    # different method or body
    pl.process(httpx.Request("POST", "http://test.com", content=b"1"))
    pl.process(httpx.Request("POST", "http://test.com", content=b"2"))
    with pytest.raises(Dropped):
        pl.process(httpx.Request("POST", "http://test.com", content=b"2"))
    # streaming body can`t be compared
    for _ in range(2):
        pl.process(
            httpx.Request("POST", "http://test.com", files={"f": io.BytesIO(b"1")})
        )


def test_item_print_pipeline(item_cls):
    pl = pls.ItemPrintPipeline()
    item = item_cls()
    item.count = 3
    item.info = "hi"
    assert pl.process(item) is item


def test_item_filed_replace_pipeline(item_cls):
    pl = pls.ItemFieldReplacePipeline(["info"])
    item = item_cls()
    item.info = "hi\n,\t\r ant\n"
    pl.process(item)
    assert item.info == "hi, ant"


@pytest.mark.asyncio
async def test_item_base_file_dump_pipeline():
    pl = pls.ItemBaseFileDumpPipeline()
    await pl.dump("/dev/null", "Hello World")
    await pl.dump("/dev/null", b"Hello World")
    await pl.dump("/dev/null", io.StringIO("Hello World"))
    await pl.dump("/dev/null", io.BytesIO(b"Hello World"))
    await pl.dump("/dev/null", open("./tests/test.html"), buffer_size=4)
    async with aiofiles.open("./tests/test.html") as f:
        await pl.dump("/dev/null", f)
    async with aiofiles.open("./tests/test.html", "rb") as f:
        await pl.dump("/dev/null", f, buffer_size=4)

    with pytest.raises(ValueError, match="NoneType"):
        await pl.dump("/dev/null", None)


@pytest.mark.asyncio
async def test_item_json_dump_pipeline(item_cls, tmp_path):
    pl = pls.ItemJsonDumpPipeline(to_dict=lambda x: x.__dict__, file_dir=str(tmp_path))
    item = item_cls()
    item.count = 1
    assert pl.process(item) is item
    item = item_cls()
    item.info = "hi"
    pl.process(item)
    await pl.on_spider_close()
    assert json.loads((tmp_path / "Item.json").read_text()) == [
        {"count": 1},
        {"info": "hi"},
    ]


def test_request_user_agent_pipeline():
    pl = pls.RequestUserAgentPipeline(user_agent="ant")
    req = httpx.Request("GET", "https://www.hi.com")
    assert pl.process(req) is req
    assert req.headers["User-Agent"] == "ant"


def test_request_random_user_agent_pipeline():
    pl = pls.RequestRandomUserAgentPipeline()
    req = httpx.Request("GET", "https://www.hi.com")
    assert pl.process(req) is req
    assert req.headers.get("User-Agent") is not None

    with pytest.raises(ValueError):
        pls.RequestRandomUserAgentPipeline(system="something")

    with pytest.raises(ValueError):
        pls.RequestRandomUserAgentPipeline(browser="something")

    pl = pls.RequestRandomUserAgentPipeline(system="UnixLike", browser="Firefox")
    user_agent = pl.create()
    assert "X11" in user_agent
    assert "Firefox" in user_agent


@pytest.mark.parametrize(
    "pipeline_cls,systems",
    [
        (pls.RequestRandomComputerUserAgentPipeline, ("X11", "Macintosh", "Windows")),
        (
            pls.RequestRandomMobileUserAgentPipeline,
            ("Android", "iPhone", "iPod", "iPad"),
        ),
    ],
)
def test_request_random_platform_user_agent_pipeline(pipeline_cls, systems):
    pl = pipeline_cls()
    for _ in range(50):
        req = pl.process(httpx.Request("GET", "https://www.hi.com"))
        assert req.headers["User-Agent"].startswith(
            tuple(f"Mozilla/5.0 ({system}" for system in systems)
        )
