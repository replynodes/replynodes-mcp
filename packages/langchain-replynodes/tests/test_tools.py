from __future__ import annotations

import httpx
import pytest
import respx
from pydantic import ValidationError

from langchain_replynodes import (
    ReplyNodesBrandTool,
    ReplyNodesCrawlTool,
    ReplyNodesError,
    ReplyNodesLogoTool,
    ReplyNodesScrapeTool,
    ReplyNodesSearchTool,
    get_replynodes_tools,
)

BASE = "https://api.replynodes.com"
KEY = "rn_test_secret_key_123"


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.delenv("REPLYNODES_API_KEY", raising=False)


def ok(data, request_id="req_1"):
    return httpx.Response(
        200,
        json={"data": data, "meta": {"request_id": request_id}},
        headers={"x-request-id": request_id},
    )


SCRAPE = {
    "url": "https://example.com",
    "title": "Example",
    "markdown": "Hello world",
    "metadata": {},
    "links": [],
    "images": [],
    "truncated": False,
    "markdown_chars": 11,
}
SEARCH = {
    "data": [
        {
            "id": "a",
            "platform": "web-search",
            "rank": 1,
            "title": "T1",
            "snippet": "S1",
            "domain": "a.com",
            "url": "https://a.com",
            "engines": ["brave"],
        },
    ],
    "pagination": {"page": 1, "next_page": None, "has_more": None},
    "meta": {"contract_version": "v2", "availability": "partial", "engines_failed": ["bing"]},
}
CRAWL = {
    "url": "https://example.com",
    "total": 2,
    "completed": 1,
    "errors": 1,
    "pages": [
        {
            "url": "https://example.com",
            "depth": 0,
            "title": "Home",
            "markdown": "# Home",
            "metadata": {},
        },
        {
            "url": "https://example.com/x",
            "depth": 1,
            "title": None,
            "markdown": None,
            "metadata": {},
            "error": "boom",
        },
    ],
}


def auth(route):
    return route.calls.last.request.headers["authorization"]


@respx.mock
def test_scrape_sync():
    route = respx.get(f"{BASE}/v1/webcontext/scrape").mock(return_value=ok(SCRAPE))
    tool = ReplyNodesScrapeTool(replynodes_api_key=KEY)
    out = tool.invoke({"url": "https://example.com", "exclude_selectors": "nav", "max_chars": 500})
    assert out == "# Example\n\nHello world"
    req = route.calls.last.request
    assert dict(req.url.params) == {
        "url": "https://example.com",
        "exclude_selectors": "nav",
        "max_chars": "500",
    }
    assert auth(route) == f"Bearer {KEY}"


@respx.mock
async def test_scrape_async():
    route = respx.get(f"{BASE}/v1/webcontext/scrape").mock(return_value=ok(SCRAPE))
    out = await ReplyNodesScrapeTool(replynodes_api_key=KEY).ainvoke({"url": "https://example.com"})
    assert "Hello world" in out
    assert auth(route) == f"Bearer {KEY}"


@respx.mock
def test_scrape_truncated_note():
    respx.get(f"{BASE}/v1/webcontext/scrape").mock(
        return_value=ok({**SCRAPE, "truncated": True, "markdown_chars": 9999})
    )
    out = ReplyNodesScrapeTool(replynodes_api_key=KEY).invoke({"url": "https://example.com"})
    assert "truncated" in out and "9999" in out


@respx.mock
def test_search_sync_nested_shape():
    route = respx.get(f"{BASE}/v1/web/search").mock(return_value=ok(SEARCH))
    out = ReplyNodesSearchTool(replynodes_api_key=KEY).invoke(
        {"query": "langchain", "limit": 5, "page": 2, "language": "en-GB", "time_range": "week"}
    )
    assert dict(route.calls.last.request.url.params) == {
        "q": "langchain",
        "limit": "5",
        "page": "2",
        "language": "en-GB",
        "time_range": "week",
    }
    assert '"title": "T1"' in out and '"availability": "partial"' in out and "bing" in out
    assert auth(route) == f"Bearer {KEY}"


@respx.mock
async def test_search_async():
    respx.get(f"{BASE}/v1/web/search").mock(return_value=ok(SEARCH))
    out = await ReplyNodesSearchTool(replynodes_api_key=KEY).ainvoke({"query": "x"})
    assert "https://a.com" in out


@respx.mock
def test_crawl_sync_and_async_params():
    route = respx.get(f"{BASE}/v1/webcontext/crawl").mock(return_value=ok(CRAWL))
    tool = ReplyNodesCrawlTool(replynodes_api_key=KEY)
    out = tool.invoke({"url": "https://example.com", "max_pages": 3, "max_depth": 2})
    assert dict(route.calls.last.request.url.params) == {
        "url": "https://example.com",
        "max_pages": "3",
        "max_depth": "2",
    }
    assert "# Home" in out and '"error": "boom"' in out
    assert auth(route) == f"Bearer {KEY}"


@respx.mock
async def test_crawl_async():
    respx.get(f"{BASE}/v1/webcontext/crawl").mock(return_value=ok(CRAWL))
    out = await ReplyNodesCrawlTool(replynodes_api_key=KEY).ainvoke({"url": "https://example.com"})
    assert '"total": 2' in out


@respx.mock
def test_brand_by_domain_and_url():
    route = respx.get(f"{BASE}/v1/brand/retrieve").mock(
        return_value=ok({"domain": "apple.com", "url": "https://apple.com", "name": "Apple"})
    )
    tool = ReplyNodesBrandTool(replynodes_api_key=KEY)
    assert '"name": "Apple"' in tool.invoke({"domain": "apple.com"})
    assert dict(route.calls.last.request.url.params) == {"domain": "apple.com"}
    tool.invoke({"url": "https://apple.com/mac"})
    assert dict(route.calls.last.request.url.params) == {"url": "https://apple.com/mac"}
    assert auth(route) == f"Bearer {KEY}"


def test_brand_requires_domain_or_url():
    with pytest.raises(ValidationError):
        ReplyNodesBrandTool(replynodes_api_key=KEY).invoke({})


@respx.mock
async def test_brand_async():
    respx.get(f"{BASE}/v1/brand/retrieve").mock(
        return_value=ok({"domain": "a.com", "url": "u", "name": "A"})
    )
    assert '"name": "A"' in await ReplyNodesBrandTool(replynodes_api_key=KEY).ainvoke(
        {"domain": "a.com"}
    )


LOGO = {
    "url": "https://stripe.com",
    "brand": {
        "name": "Stripe",
        "logo_url": "https://s/logo.svg",
        "logos": [{"kind": "logo.svg", "url": "https://s/logo.svg"}],
        "favicon_url": "https://s/f.ico",
    },
}


@respx.mock
def test_logo_sync_normalizes_domain():
    route = respx.get(f"{BASE}/v1/brand/logo").mock(return_value=ok(LOGO))
    out = ReplyNodesLogoTool(replynodes_api_key=KEY).invoke(
        {"domain": "https://Stripe.com/pricing"}
    )
    assert dict(route.calls.last.request.url.params) == {"domain": "stripe.com"}
    assert "logo.svg" in out
    assert auth(route) == f"Bearer {KEY}"


@respx.mock
async def test_logo_async():
    respx.get(f"{BASE}/v1/brand/logo").mock(return_value=ok(LOGO))
    assert "Stripe" in await ReplyNodesLogoTool(replynodes_api_key=KEY).ainvoke(
        {"domain": "stripe.com"}
    )


# ---- key handling ---------------------------------------------------------


@respx.mock
def test_env_key_read_at_call_time(monkeypatch):
    route = respx.get(f"{BASE}/v1/webcontext/scrape").mock(return_value=ok(SCRAPE))
    tool = ReplyNodesScrapeTool()  # constructed before env var is set
    monkeypatch.setenv("REPLYNODES_API_KEY", "rn_from_env")
    tool.invoke({"url": "https://example.com"})
    assert auth(route) == "Bearer rn_from_env"


@respx.mock
def test_constructor_key_wins_over_env(monkeypatch):
    monkeypatch.setenv("REPLYNODES_API_KEY", "rn_from_env")
    route = respx.get(f"{BASE}/v1/webcontext/scrape").mock(return_value=ok(SCRAPE))
    ReplyNodesScrapeTool(replynodes_api_key=KEY).invoke({"url": "https://example.com"})
    assert auth(route) == f"Bearer {KEY}"


@respx.mock
def test_missing_key_message_no_http_call():
    route = respx.get(f"{BASE}/v1/webcontext/scrape").mock(return_value=ok(SCRAPE))
    out = ReplyNodesScrapeTool().invoke({"url": "https://example.com"})  # handle_tool_error=True
    assert "REPLYNODES_API_KEY" in out and "platform.replynodes.com/api-keys" in out
    assert not route.called
    with pytest.raises(ReplyNodesError):
        ReplyNodesScrapeTool()._run(url="https://example.com")


def test_key_not_in_repr_or_dump():
    tool = ReplyNodesScrapeTool(replynodes_api_key=KEY)
    assert KEY not in repr(tool) and KEY not in str(tool)
    assert KEY not in str(tool.model_dump())
    assert all(KEY not in repr(t) for t in get_replynodes_tools(KEY))


# ---- errors ---------------------------------------------------------------


@respx.mock
def test_api_error_mapped():
    respx.get(f"{BASE}/v1/web/search").mock(
        return_value=httpx.Response(
            429,
            json={
                "error": {
                    "code": "rate_limited",
                    "message": f"Slow down {KEY}",
                    "request_id": "req_9",
                }
            },
        )
    )
    tool = ReplyNodesSearchTool(replynodes_api_key=KEY, handle_tool_error=False)
    with pytest.raises(ReplyNodesError) as ei:
        tool.invoke({"query": "x"})
    e = ei.value
    assert (e.status, e.code, e.request_id) == (429, "rate_limited", "req_9")
    assert KEY not in str(e) and "[redacted]" in str(e)


@respx.mock
def test_api_error_returned_to_model_by_default():
    respx.get(f"{BASE}/v1/brand/logo").mock(
        return_value=httpx.Response(
            404,
            json={"error": {"code": "not_found", "message": "No such domain", "request_id": "r1"}},
        )
    )
    out = ReplyNodesLogoTool(replynodes_api_key=KEY).invoke({"domain": "nope.invalid"})
    assert "not_found" in out and "r1" in out and "404" in out


@respx.mock
async def test_api_error_async():
    respx.get(f"{BASE}/v1/webcontext/crawl").mock(
        return_value=httpx.Response(
            502,
            json={"error": {"code": "upstream_unavailable", "message": "down", "request_id": "r2"}},
        )
    )
    tool = ReplyNodesCrawlTool(replynodes_api_key=KEY, handle_tool_error=False)
    with pytest.raises(ReplyNodesError) as ei:
        await tool.ainvoke({"url": "https://example.com"})
    assert ei.value.code == "upstream_unavailable" and ei.value.status == 502


@respx.mock
def test_non_json_error_body():
    respx.get(f"{BASE}/v1/webcontext/scrape").mock(return_value=httpx.Response(500, text="oops"))
    tool = ReplyNodesScrapeTool(replynodes_api_key=KEY, handle_tool_error=False)
    with pytest.raises(ReplyNodesError) as ei:
        tool.invoke({"url": "https://example.com"})
    assert ei.value.status == 500


@respx.mock
def test_timeout_and_network_errors():
    respx.get(f"{BASE}/v1/webcontext/scrape").mock(side_effect=httpx.ReadTimeout("t"))
    tool = ReplyNodesScrapeTool(replynodes_api_key=KEY, handle_tool_error=False, timeout=1)
    with pytest.raises(ReplyNodesError) as ei:
        tool.invoke({"url": "https://example.com"})
    assert ei.value.code == "timeout"
    respx.get(f"{BASE}/v1/webcontext/scrape").mock(side_effect=httpx.ConnectError("c"))
    with pytest.raises(ReplyNodesError) as ei:
        tool.invoke({"url": "https://example.com"})
    assert ei.value.code == "network_error"


def test_arg_validation():
    tool = ReplyNodesSearchTool(replynodes_api_key=KEY)
    with pytest.raises(ValidationError):
        tool.invoke({"query": "x", "limit": 99})


def test_get_replynodes_tools():
    tools = get_replynodes_tools(KEY, timeout=5)
    assert [t.name for t in tools] == [
        "replynodes_scrape",
        "replynodes_web_search",
        "replynodes_crawl",
        "replynodes_brand",
        "replynodes_logo",
    ]
    assert all(t.timeout == 5 for t in tools)
    assert all(t.args_schema and t.description for t in tools)


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("https://user:pw@Stripe.com:8443/pricing?x=1", "stripe.com"),
        ("stripe.com:8080", "stripe.com"),
        ("user@stripe.com/path", "stripe.com"),
        ("Stripe.com.", "stripe.com"),
    ],
)
def test_logo_domain_normalized(raw, expected):
    from langchain_replynodes.tools import LogoInput

    assert LogoInput(domain=raw).domain == expected


@pytest.mark.parametrize("raw", ["", "  ", "http://", "stripe com", "localhost", "/"])
def test_logo_domain_rejected(raw):
    from langchain_replynodes.tools import LogoInput

    with pytest.raises(ValidationError):
        LogoInput(domain=raw)


def test_search_query_byte_limit():
    tool = ReplyNodesSearchTool(replynodes_api_key=KEY)
    with pytest.raises(ValidationError):
        tool.invoke({"query": "é" * 300})
