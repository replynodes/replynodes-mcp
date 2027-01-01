from __future__ import annotations

import httpx
import pytest
import respx
from pydantic import ValidationError

from crewai_replynodes import (
    ReplyNodesBrandTool,
    ReplyNodesCompanySearchTool,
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


def ok(data):
    return httpx.Response(200, json={"data": data, "meta": {}}, headers={"x-request-id": "req_1"})


def auth(route):
    return route.calls.last.request.headers["authorization"]


SEARCH = {
    "data": [
        {"rank": 1, "title": "T1", "snippet": "S1", "domain": "a.com", "url": "https://a.com"}
    ],
    "pagination": {},
    "meta": {"availability": "partial", "engines_failed": ["bing"]},
}


@respx.mock
def test_scrape():
    route = respx.get(f"{BASE}/v1/webcontext/scrape").mock(
        return_value=ok({"title": "Example", "markdown": "Hello", "truncated": False})
    )
    out = ReplyNodesScrapeTool(replynodes_api_key=KEY).run(url="https://example.com", max_chars=50)
    assert out == "# Example\n\nHello"
    assert auth(route) == f"Bearer {KEY}"
    params = route.calls.last.request.url.params
    assert params["url"] == "https://example.com" and params["max_chars"] == "50"
    assert "include_selectors" not in params


@respx.mock
def test_search():
    route = respx.get(f"{BASE}/v1/web/search").mock(return_value=ok(SEARCH))
    out = ReplyNodesSearchTool(replynodes_api_key=KEY).run(query="crewai", limit=3)
    assert '"snippet": "S1"' in out and '"availability": "partial"' in out
    params = route.calls.last.request.url.params
    assert params["q"] == "crewai" and params["limit"] == "3"


@respx.mock
def test_crawl():
    route = respx.get(f"{BASE}/v1/webcontext/crawl").mock(
        return_value=ok(
            {
                "url": "https://e.com",
                "total": 1,
                "completed": 1,
                "errors": 0,
                "pages": [{"url": "https://e.com", "depth": 0, "title": "A", "markdown": "a"}],
            }
        )
    )
    out = ReplyNodesCrawlTool(replynodes_api_key=KEY).run(
        url="https://e.com", max_pages=2, max_depth=1
    )
    assert '"markdown": "a"' in out
    assert route.calls.last.request.url.params["max_pages"] == "2"


@respx.mock
def test_company_search():
    route = respx.get(f"{BASE}/v1/company/search").mock(
        return_value=ok({"results": [{"name": "Acme", "domain": "acme.com"}]})
    )
    out = ReplyNodesCompanySearchTool(replynodes_api_key=KEY).run(
        query="carbon accounting", countries="US,DE", employees_min=5, employees_max=100
    )
    assert "Acme" in out
    params = route.calls.last.request.url.params
    assert params["query"] == "carbon accounting" and params["countries"] == "US,DE"
    assert params["employees_min"] == "5" and params["employees_max"] == "100"
    assert auth(route) == f"Bearer {KEY}"


@respx.mock
def test_brand_and_logo():
    b = respx.get(f"{BASE}/v1/brand/retrieve").mock(return_value=ok({"name": "Stripe"}))
    lg = respx.get(f"{BASE}/v1/brand/logo").mock(return_value=ok({"logo": "u"}))
    tool = ReplyNodesBrandTool(replynodes_api_key=KEY)
    assert "Stripe" in tool.run(domain="https://Stripe.com/pricing")
    assert b.calls.last.request.url.params["domain"] == "stripe.com"
    tool.run(url="https://stripe.com/about")
    assert b.calls.last.request.url.params["url"] == "https://stripe.com/about"
    ReplyNodesLogoTool(replynodes_api_key=KEY).run(domain="https://www.Stripe.com/x")
    assert lg.calls.last.request.url.params["domain"] == "www.stripe.com"


def test_schema_validation():
    with pytest.raises(ValidationError):
        ReplyNodesBrandTool.model_fields["args_schema"].default(domain=None, url=None)
    with pytest.raises(ValidationError):
        ReplyNodesLogoTool.model_fields["args_schema"].default(domain="not a domain")
    with pytest.raises(ValidationError):
        ReplyNodesCrawlTool.model_fields["args_schema"].default(
            url="https://example.org", max_pages=99
        )


@respx.mock
def test_api_error_redacts_key():
    respx.get(f"{BASE}/v1/company/search").mock(
        return_value=httpx.Response(
            401,
            json={"error": {"code": "unauthorized", "message": f"bad key {KEY}"}},
            headers={"x-request-id": "r9"},
        )
    )
    with pytest.raises(ReplyNodesError) as ei:
        ReplyNodesCompanySearchTool(replynodes_api_key=KEY).run(query="x")
    assert (
        ei.value.status == 401 and ei.value.code == "unauthorized" and ei.value.request_id == "r9"
    )
    assert KEY not in str(ei.value)


@respx.mock
def test_network_error_has_no_key():
    respx.get(f"{BASE}/v1/web/search").mock(side_effect=httpx.ConnectError("boom " + KEY))
    with pytest.raises(ReplyNodesError) as ei:
        ReplyNodesSearchTool(replynodes_api_key=KEY).run(query="x")
    assert KEY not in str(ei.value)


def test_missing_key():
    with pytest.raises(ReplyNodesError, match="REPLYNODES_API_KEY"):
        ReplyNodesScrapeTool().run(url="https://example.com")


@respx.mock
def test_env_key_at_call_time(monkeypatch):
    route = respx.get(f"{BASE}/v1/brand/logo").mock(return_value=ok({}))
    tool = ReplyNodesLogoTool()
    monkeypatch.setenv("REPLYNODES_API_KEY", KEY)
    tool.run(domain="stripe.com")
    assert auth(route) == f"Bearer {KEY}"


def test_get_tools_metadata_and_key_hidden():
    tools = get_replynodes_tools(api_key=KEY)
    assert len(tools) == 6
    assert len({t.name for t in tools}) == 6
    for t in tools:
        assert t.description and t.args_schema
        assert [e.name for e in t.env_vars] == ["REPLYNODES_API_KEY"]
        assert KEY not in repr(t) and KEY not in str(t)
        assert KEY not in str(t.model_dump())
        assert KEY not in str(t.to_structured_tool().args_schema.model_json_schema())


def test_usable_in_crewai_agent(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-dummy")
    from crewai import Agent

    agent = Agent(
        role="Researcher",
        goal="research",
        backstory="b",
        tools=get_replynodes_tools(api_key=KEY),
        llm="gpt-4o-mini",
    )
    assert len(agent.tools) == 6
    assert KEY not in repr(agent)
