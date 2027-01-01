from __future__ import annotations

import copy
import inspect

import httpx
import pytest
import respx
from haystack import Pipeline
from haystack.utils import Secret

from replynodes_haystack import (
    ReplyNodesBrandFetcher,
    ReplyNodesCompanySearch,
    ReplyNodesCrawler,
    ReplyNodesError,
    ReplyNodesFetcher,
    ReplyNodesLogoFetcher,
    ReplyNodesToolset,
    ReplyNodesWebSearch,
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


def secret():
    return Secret.from_token(KEY)


SCRAPE = {
    "url": "https://example.com",
    "title": "Example",
    "markdown": "Hello",
    "metadata": {"description": "d"},
}
SEARCH = {
    "data": [
        {"rank": 1, "title": "T1", "snippet": "S1", "domain": "a.com", "url": "https://a.com"},
        {"rank": 2, "title": "T2", "snippet": "S2", "domain": "b.com", "url": "https://b.com"},
    ],
    "pagination": {},
    "meta": {},
}
COMPANIES = {"results": [{"name": "Acme", "domain": "acme.com", "description": "x"}]}


@respx.mock
def test_fetcher():
    route = respx.get(f"{BASE}/v1/webcontext/scrape").mock(return_value=ok(SCRAPE))
    out = ReplyNodesFetcher(api_key=secret()).run(urls=["https://example.com"])
    doc = out["documents"][0]
    assert doc.content == "Hello"
    assert doc.meta["title"] == "Example" and doc.meta["url"] == "https://example.com"
    assert doc.meta["description"] == "d"
    assert auth(route) == f"Bearer {KEY}"
    assert route.calls.last.request.url.params["url"] == "https://example.com"


@respx.mock
async def test_fetcher_async():
    respx.get(f"{BASE}/v1/webcontext/scrape").mock(return_value=ok(SCRAPE))
    out = await ReplyNodesFetcher(api_key=secret()).run_async(urls=["https://example.com"])
    assert out["documents"][0].content == "Hello"


@respx.mock
def test_fetcher_failure_modes():
    respx.get(f"{BASE}/v1/webcontext/scrape").mock(
        return_value=httpx.Response(
            429, json={"error": {"code": "rate_limited", "message": f"slow down {KEY}"}}
        )
    )
    with pytest.raises(ReplyNodesError) as ei:
        ReplyNodesFetcher(api_key=secret()).run(urls=["https://example.org"])
    assert ei.value.status == 429 and ei.value.code == "rate_limited"
    assert KEY not in str(ei.value)
    out = ReplyNodesFetcher(api_key=secret(), raise_on_failure=False).run(
        urls=["https://example.org"]
    )
    assert out["documents"] == []


@respx.mock
def test_search():
    route = respx.get(f"{BASE}/v1/web/search").mock(return_value=ok(SEARCH))
    out = ReplyNodesWebSearch(api_key=secret()).run(query="haystack", limit=2)
    assert [d.content for d in out["documents"]] == ["S1", "S2"]
    assert out["documents"][0].meta == {
        "title": "T1",
        "url": "https://a.com",
        "domain": "a.com",
        "rank": 1,
    }
    assert out["links"] == ["https://a.com", "https://b.com"]
    params = route.calls.last.request.url.params
    assert params["q"] == "haystack" and params["limit"] == "2"


@respx.mock
async def test_search_async_default_limit():
    route = respx.get(f"{BASE}/v1/web/search").mock(return_value=ok(SEARCH))
    await ReplyNodesWebSearch(api_key=secret(), limit=5).run_async(query="x")
    assert route.calls.last.request.url.params["limit"] == "5"


@respx.mock
def test_crawler():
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
    out = ReplyNodesCrawler(api_key=secret()).run(url="https://e.com", max_pages=3, max_depth=2)
    assert len(out["documents"]) == 1 and out["documents"][0].meta["depth"] == 0
    params = route.calls.last.request.url.params
    assert params["max_pages"] == "3" and params["max_depth"] == "2"


@respx.mock
def test_company_search():
    route = respx.get(f"{BASE}/v1/company/search").mock(return_value=ok(COMPANIES))
    out = ReplyNodesCompanySearch(api_key=secret()).run(
        query="carbon accounting", countries=["US", "DE"], employees_min=10, employees_max=500
    )
    assert out["companies"][0]["name"] == "Acme"
    params = route.calls.last.request.url.params
    assert params["query"] == "carbon accounting"
    assert params["countries"] == "US,DE"
    assert params["employees_min"] == "10" and params["employees_max"] == "500"


@respx.mock
def test_brand_and_logo():
    b = respx.get(f"{BASE}/v1/brand/retrieve").mock(return_value=ok({"name": "Stripe"}))
    lg = respx.get(f"{BASE}/v1/brand/logo").mock(return_value=ok({"logo": "u"}))
    assert ReplyNodesBrandFetcher(api_key=secret()).run(domain="https://www.Stripe.com/x")[
        "brand"
    ] == {"name": "Stripe"}
    assert b.calls.last.request.url.params["domain"] == "www.stripe.com"
    ReplyNodesBrandFetcher(api_key=secret()).run(url="https://stripe.com/about")
    assert b.calls.last.request.url.params["url"] == "https://stripe.com/about"
    assert "domain" not in b.calls.last.request.url.params
    assert ReplyNodesLogoFetcher(api_key=secret()).run(domain="Stripe.com")["logo"] == {"logo": "u"}
    assert lg.calls.last.request.url.params["domain"] == "stripe.com"
    with pytest.raises(ValueError):
        ReplyNodesBrandFetcher(api_key=secret()).run()
    with pytest.raises(ValueError):
        ReplyNodesLogoFetcher(api_key=secret()).run(domain="not a domain")


def test_missing_key_error():
    with pytest.raises(ReplyNodesError, match="REPLYNODES_API_KEY"):
        ReplyNodesCompanySearch().run(query="x")


@respx.mock
def test_env_key_read_at_call_time(monkeypatch):
    route = respx.get(f"{BASE}/v1/company/search").mock(return_value=ok(COMPANIES))
    comp = ReplyNodesCompanySearch()
    monkeypatch.setenv("REPLYNODES_API_KEY", KEY)
    comp.run(query="x")
    assert auth(route) == f"Bearer {KEY}"


@respx.mock
def test_network_error_has_no_key():
    respx.get(f"{BASE}/v1/company/search").mock(side_effect=httpx.ConnectError("boom " + KEY))
    with pytest.raises(ReplyNodesError) as ei:
        ReplyNodesCompanySearch(api_key=secret()).run(query="x")
    assert KEY not in str(ei.value) and KEY not in repr(ei.value)


ALL = [
    ReplyNodesFetcher,
    ReplyNodesWebSearch,
    ReplyNodesCrawler,
    ReplyNodesCompanySearch,
    ReplyNodesBrandFetcher,
    ReplyNodesLogoFetcher,
]


@pytest.mark.parametrize("cls", ALL)
def test_repr_and_serialization_never_contain_key(cls, monkeypatch):
    monkeypatch.setenv("REPLYNODES_API_KEY", KEY)
    comp = cls()
    assert KEY not in repr(comp) and KEY not in str(vars(comp))
    data = comp.to_dict()
    assert KEY not in str(data)
    assert data["init_parameters"]["api_key"] == {
        "type": "env_var",
        "env_vars": ["REPLYNODES_API_KEY"],
        "strict": False,
    }
    again = cls.from_dict(copy.deepcopy(data))
    assert isinstance(again, cls) and again.to_dict() == data


def test_token_secret_cannot_be_serialized():
    with pytest.raises(ValueError):
        ReplyNodesFetcher(api_key=secret()).to_dict()


def test_init_params_roundtrip():
    f = ReplyNodesFetcher(raise_on_failure=False, max_chars=100, include_selectors="article")
    g = ReplyNodesFetcher.from_dict(f.to_dict())
    assert g.raise_on_failure is False and g.max_chars == 100 and g.include_selectors == "article"
    c = ReplyNodesCrawler(max_pages=4, max_depth=2)
    assert ReplyNodesCrawler.from_dict(c.to_dict()).max_pages == 4


@respx.mock
def test_pipeline_runs_and_serializes(monkeypatch):
    monkeypatch.setenv("REPLYNODES_API_KEY", KEY)
    respx.get(f"{BASE}/v1/webcontext/scrape").mock(return_value=ok(SCRAPE))
    respx.get(f"{BASE}/v1/company/search").mock(return_value=ok(COMPANIES))
    pipe = Pipeline()
    pipe.add_component("fetcher", ReplyNodesFetcher())
    pipe.add_component("companies", ReplyNodesCompanySearch())
    res = pipe.run(
        {"fetcher": {"urls": ["https://example.com"]}, "companies": {"query": "carbon accounting"}}
    )
    assert res["fetcher"]["documents"][0].content == "Hello"
    assert res["companies"]["companies"][0]["domain"] == "acme.com"
    yaml = pipe.dumps()
    assert KEY not in yaml
    # `allowed_modules` exists only on Haystack 3.x; 2.x loads any importable module.
    kwargs = (
        {"allowed_modules": ["replynodes_haystack"]}
        if "allowed_modules" in inspect.signature(Pipeline.loads).parameters
        else {}
    )
    assert Pipeline.loads(yaml, **kwargs).get_component("fetcher") is not None


# ---- tools ---------------------------------------------------------------- #


def test_toolset_and_tools(monkeypatch):
    monkeypatch.setenv("REPLYNODES_API_KEY", KEY)
    ts = ReplyNodesToolset()
    names = sorted(t.name for t in ts)
    assert names == [
        "replynodes_brand",
        "replynodes_company_search",
        "replynodes_crawl",
        "replynodes_logo",
        "replynodes_scrape",
        "replynodes_web_search",
    ]
    assert len(get_replynodes_tools()) == 6
    data = ts.to_dict()
    assert KEY not in str(data)
    again = ReplyNodesToolset.from_dict(data)
    assert sorted(t.name for t in again) == names


@respx.mock
def test_tool_invocation(monkeypatch):
    monkeypatch.setenv("REPLYNODES_API_KEY", KEY)
    respx.get(f"{BASE}/v1/company/search").mock(return_value=ok(COMPANIES))
    respx.get(f"{BASE}/v1/web/search").mock(return_value=ok(SEARCH))
    tools = {t.name: t for t in get_replynodes_tools()}
    res = tools["replynodes_company_search"].invoke(query="carbon accounting")
    assert res["companies"][0]["name"] == "Acme"
    assert "Acme" in tools["replynodes_company_search"].outputs_to_string["handler"](
        res["companies"]
    )
    res = tools["replynodes_web_search"].invoke(query="x")
    assert len(res["documents"]) == 2
    params = tools["replynodes_company_search"].parameters
    assert "query" in params["properties"]
