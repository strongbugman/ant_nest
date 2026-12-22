import httpx
import pytest

from ant_nest import ant as ant_module


@pytest.fixture()
def item_cls():
    class Item:
        pass

    yield Item


@pytest.fixture()
def http_requests(monkeypatch):
    """Serve every ant request locally, return the received requests"""
    requests = []

    async def handle(request: httpx.Request) -> httpx.Response:
        await request.aread()
        requests.append(request)
        if request.url.path == "/redirect":
            return httpx.Response(302, headers={"location": "/anything"})
        if request.method == "HEAD":
            return httpx.Response(200)
        return httpx.Response(200, json={"method": request.method})

    monkeypatch.setitem(
        ant_module.settings.HTTPX_CONFIG, "transport", httpx.MockTransport(handle)
    )
    return requests
