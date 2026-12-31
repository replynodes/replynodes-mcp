from __future__ import annotations

import httpx
import pytest
import respx
from langchain_core.documents import Document

from langchain_replynodes import ReplyNodesError, ReplyNodesLoader

from .test_tools import BASE, CRAWL, KEY, SCRAPE, ok


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.delenv("REPLYNODES_API_KEY", raising=False)


@respx.mock
def test_scrape_loader():
    data = {**SCRAPE, "metadata": {"description": "d", "site_name": "Ex", "author": None}}
    route = respx.get(f"{BASE}/v1/webcontext/scrape").mock(return_value=ok(data, "req_7"))
    docs = ReplyNodesLoader(["https://example.com"], api_key=KEY, max_chars=100).load()
    assert len(docs) == 1 and isinstance(docs[0], Document)
    assert docs[0].page_content == "Hello world"
    assert docs[0].metadata == {
        "source": "https://example.com",
        "title": "Example",
        "description": "d",
        "site_name": "Ex",
        "request_id": "req_7",
        "truncated": False,
    }
    assert dict(route.calls.last.request.url.params) == {
        "url": "https://example.com",
        "max_chars": "100",
    }
    assert route.calls.last.request.headers["authorization"] == f"Bearer {KEY}"


@respx.mock
def test_crawl_loader_skips_failed_pages():
    route = respx.get(f"{BASE}/v1/webcontext/crawl").mock(return_value=ok(CRAWL))
    docs = ReplyNodesLoader("https://example.com", mode="crawl", api_key=KEY, max_pages=2).load()
    assert [d.page_content for d in docs] == ["# Home"]
    assert docs[0].metadata["depth"] == 0 and docs[0].metadata["source"] == "https://example.com"
    assert dict(route.calls.last.request.url.params) == {
        "url": "https://example.com",
        "max_pages": "2",
    }


@respx.mock
async def test_async_loader_multiple_urls(monkeypatch):
    monkeypatch.setenv("REPLYNODES_API_KEY", "rn_env")
    route = respx.get(f"{BASE}/v1/webcontext/scrape").mock(return_value=ok(SCRAPE))
    docs = [d async for d in ReplyNodesLoader(["https://a.com", "https://b.com"]).alazy_load()]
    assert len(docs) == 2 and route.call_count == 2
    assert route.calls.last.request.headers["authorization"] == "Bearer rn_env"


def test_loader_missing_key_and_repr():
    loader = ReplyNodesLoader("https://example.com", api_key=None)
    with pytest.raises(ReplyNodesError, match="REPLYNODES_API_KEY"):
        loader.load()
    assert KEY not in repr(ReplyNodesLoader("https://x.com", api_key=KEY))


@respx.mock
def test_loader_api_error():
    respx.get(f"{BASE}/v1/webcontext/scrape").mock(
        return_value=httpx.Response(
            400,
            json={"error": {"code": "invalid_request", "message": "bad url", "request_id": "r3"}},
        )
    )
    with pytest.raises(ReplyNodesError) as ei:
        ReplyNodesLoader("nope", api_key=KEY).load()
    assert (ei.value.status, ei.value.code, ei.value.request_id) == (400, "invalid_request", "r3")


def test_bad_mode():
    with pytest.raises(ValueError):
        ReplyNodesLoader("https://x.com", mode="map")  # type: ignore[arg-type]
