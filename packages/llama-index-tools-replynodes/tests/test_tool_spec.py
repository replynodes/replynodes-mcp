from __future__ import annotations

import copy
import pickle

import httpx
import pytest
import respx
from llama_index.core.tools.tool_spec.base import BaseToolSpec

from llama_index.tools.replynodes import ReplyNodesError, ReplyNodesToolSpec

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
    "meta": {},
}
COMPANIES = {"results": [{"name": "Acme", "domain": "acme.com"}]}


def test_is_tool_spec_and_tool_list():
    assert issubclass(ReplyNodesToolSpec, BaseToolSpec)
    tools = ReplyNodesToolSpec(api_key=KEY).to_tool_list()
    assert [t.metadata.name for t in tools] == [
        "scrape",
        "web_search",
        "crawl",
        "company_search",
        "brand",
        "logo",
    ]
    for t in tools:
        assert t.metadata.description and t.async_fn is not None
    props = tools[3].metadata.get_parameters_dict()["properties"]
    assert {"query", "countries", "employees_min", "employees_max"} <= set(props)


@respx.mock
def test_scrape_sync_and_async():
    route = respx.get(f"{BASE}/v1/webcontext/scrape").mock(
        return_value=ok({"title": "Example", "markdown": "Hello"})
    )
    spec = ReplyNodesToolSpec(api_key=KEY)
    docs = spec.scrape("https://example.com", max_chars=10)
    assert docs[0].text == "Hello"
    assert docs[0].metadata == {"url": "https://example.com", "title": "Example"}
    assert auth(route) == f"Bearer {KEY}"
    assert route.calls.last.request.url.params["max_chars"] == "10"


@respx.mock
async def test_scrape_async():
    respx.get(f"{BASE}/v1/webcontext/scrape").mock(
        return_value=ok({"title": "Example", "markdown": "Hello"})
    )
    docs = await ReplyNodesToolSpec(api_key=KEY).ascrape("https://example.com")
    assert docs[0].text == "Hello"


@respx.mock
def test_search():
    route = respx.get(f"{BASE}/v1/web/search").mock(return_value=ok(SEARCH))
    docs = ReplyNodesToolSpec(api_key=KEY).web_search("llama", limit=4)
    assert docs[0].text == "S1" and docs[0].metadata["url"] == "https://a.com"
    params = route.calls.last.request.url.params
    assert params["q"] == "llama" and params["limit"] == "4"


@respx.mock
async def test_search_async():
    respx.get(f"{BASE}/v1/web/search").mock(return_value=ok(SEARCH))
    docs = await ReplyNodesToolSpec(api_key=KEY).aweb_search("llama")
    assert len(docs) == 1


@respx.mock
def test_crawl():
    route = respx.get(f"{BASE}/v1/webcontext/crawl").mock(
        return_value=ok(
            {
                "pages": [
                    {"url": "https://e.com", "depth": 0, "title": "A", "markdown": "a"},
                    {"url": "https://e.com/x", "depth": 1, "error": "boom"},
                ]
            }
        )
    )
    docs = ReplyNodesToolSpec(api_key=KEY).crawl("https://e.com", max_pages=2, max_depth=1)
    assert len(docs) == 1 and docs[0].metadata["depth"] == 0
    assert route.calls.last.request.url.params["max_depth"] == "1"


@respx.mock
async def test_company_search_sync_async():
    route = respx.get(f"{BASE}/v1/company/search").mock(return_value=ok(COMPANIES))
    spec = ReplyNodesToolSpec(api_key=KEY)
    out = spec.company_search("carbon accounting", countries="US,DE", employees_min=5)
    assert out[0]["name"] == "Acme"
    params = route.calls.last.request.url.params
    assert params["query"] == "carbon accounting" and params["countries"] == "US,DE"
    assert params["employees_min"] == "5" and "employees_max" not in params
    assert (await spec.acompany_search("x", employees_max=9))[0]["domain"] == "acme.com"
    assert route.calls.last.request.url.params["employees_max"] == "9"


@respx.mock
async def test_brand_and_logo():
    b = respx.get(f"{BASE}/v1/brand/retrieve").mock(return_value=ok({"name": "Stripe"}))
    lg = respx.get(f"{BASE}/v1/brand/logo").mock(return_value=ok({"logo": "u"}))
    spec = ReplyNodesToolSpec(api_key=KEY)
    assert spec.brand(domain="https://Stripe.com/x") == {"name": "Stripe"}
    assert b.calls.last.request.url.params["domain"] == "stripe.com"
    await spec.abrand(url="https://stripe.com/about")
    assert b.calls.last.request.url.params["url"] == "https://stripe.com/about"
    assert spec.logo("Stripe.com") == {"logo": "u"}
    assert (await spec.alogo("stripe.com")) == {"logo": "u"}
    assert lg.calls.last.request.url.params["domain"] == "stripe.com"
    with pytest.raises(ValueError):
        spec.brand()
    with pytest.raises(ValueError):
        spec.logo("not a domain")


@respx.mock
def test_tool_call_via_function_tool(monkeypatch):
    monkeypatch.setenv("REPLYNODES_API_KEY", KEY)
    route = respx.get(f"{BASE}/v1/company/search").mock(return_value=ok(COMPANIES))
    tool = ReplyNodesToolSpec().to_tool_list()[3]
    out = tool.call(query="carbon accounting")
    assert "Acme" in str(out)
    assert auth(route) == f"Bearer {KEY}"


@respx.mock
def test_errors_redact_key():
    respx.get(f"{BASE}/v1/company/search").mock(
        return_value=httpx.Response(
            401,
            json={"error": {"code": "unauthorized", "message": f"bad {KEY}"}},
            headers={"x-request-id": "r1"},
        )
    )
    with pytest.raises(ReplyNodesError) as ei:
        ReplyNodesToolSpec(api_key=KEY).company_search("x")
    assert ei.value.status == 401 and ei.value.request_id == "r1" and KEY not in str(ei.value)
    respx.get(f"{BASE}/v1/web/search").mock(side_effect=httpx.ConnectError("x " + KEY))
    with pytest.raises(ReplyNodesError) as ei:
        ReplyNodesToolSpec(api_key=KEY).web_search("x")
    assert KEY not in str(ei.value)


def test_missing_key():
    with pytest.raises(ReplyNodesError, match="REPLYNODES_API_KEY"):
        ReplyNodesToolSpec().scrape("https://example.com")


def test_key_not_in_repr_or_pickle():
    spec = ReplyNodesToolSpec(api_key=KEY)
    assert KEY not in repr(spec) and KEY not in str(spec)
    assert KEY.encode() not in pickle.dumps(spec)


@respx.mock
def test_deepcopy_keeps_explicit_api_key():
    spec = ReplyNodesToolSpec(api_key=KEY, timeout=7)
    clone = copy.deepcopy(spec)
    assert clone is not spec and clone.timeout == 7
    route = respx.get(f"{BASE}/v1/webcontext/scrape").mock(
        return_value=httpx.Response(200, json={"data": {"url": "https://n8n.io", "markdown": "x"}})
    )
    clone.scrape("https://n8n.io")
    assert route.calls.last.request.headers["authorization"] == f"Bearer {KEY}"
