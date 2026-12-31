import pytest
import requests

from provider.replynodes import ReplyNodesProvider
from dify_plugin.errors.tool import ToolProviderCredentialValidationError
from tests.conftest import KEY, fake_response, make_tool, run_tool
from tools.replynodes_brand import BrandTool
from tools.replynodes_crawl import CrawlTool
from tools.replynodes_logo import LogoTool
from tools.replynodes_scrape import ScrapeTool
from tools.replynodes_search import SearchTool


def call_args(get):
    args, kwargs = get.call_args
    return args[0], kwargs


def test_scrape(get):
    body = {"data": {"markdown": "Hello", "title": "T"}, "meta": {}}
    get.return_value = fake_response(200, body)
    data, text = run_tool(make_tool(ScrapeTool), {"url": "https://example.com/a", "max_chars": 500, "include_selectors": "main"})
    url, kw = call_args(get)
    assert url == "https://api.replynodes.com/v1/webcontext/scrape"
    assert kw["params"] == {"url": "https://example.com/a", "include_selectors": "main", "max_chars": 500}
    assert kw["headers"]["Authorization"] == f"Bearer {KEY}"
    assert kw["timeout"] > 0
    assert data == body
    assert text == "# T\n\nHello"


@pytest.mark.parametrize("bad", ["", "ftp://x.com", "javascript:alert(1)", "example.com", "file:///etc/passwd", "https://"])
def test_scrape_rejects_bad_url(get, bad):
    with pytest.raises(Exception, match="url"):
        run_tool(make_tool(ScrapeTool), {"url": bad})
    get.assert_not_called()


def test_scrape_max_chars_range(get):
    with pytest.raises(Exception, match="max_chars"):
        run_tool(make_tool(ScrapeTool), {"url": "https://a.com", "max_chars": 0})
    get.assert_not_called()


def test_search_shape_and_params(get):
    body = {"data": {"data": [{"title": "A", "snippet": "sa", "url": "https://a.com", "domain": "a.com"},
                              {"title": None, "snippet": None, "url": "https://b.com"}],
                     "pagination": {"page": 1}, "meta": {}}, "meta": {}}
    get.return_value = fake_response(200, body)
    data, text = run_tool(make_tool(SearchTool), {"query": "cats", "limit": 5, "page": 2, "language": "en-GB", "time_range": "week"})
    url, kw = call_args(get)
    assert url.endswith("/v1/web/search")
    assert kw["params"] == {"q": "cats", "limit": 5, "page": 2, "language": "en-GB", "time_range": "week"}
    assert data == body
    assert "1. [A](https://a.com)" in text and "sa" in text and "2. [https://b.com]" in text


def test_search_any_time_omits_time_range_and_empty(get):
    get.return_value = fake_response(200, {"data": {"data": [], "pagination": {}, "meta": {}}, "meta": {}})
    _, text = run_tool(make_tool(SearchTool), {"query": "x", "time_range": "any"})
    assert "time_range" not in call_args(get)[1]["params"]
    assert text == "No results."


@pytest.mark.parametrize("params", [{"query": " "}, {"query": "x", "limit": 51}, {"query": "x", "page": 3}, {"query": "x", "language": "fr"}])
def test_search_validation(get, params):
    with pytest.raises(Exception):
        run_tool(make_tool(SearchTool), params)
    get.assert_not_called()


def test_crawl(get):
    body = {"data": {"pages": [{"url": "https://a.com", "depth": 1, "title": "Home", "markdown": "md1"},
                               {"url": "https://a.com/x", "depth": 2, "title": None, "markdown": "md2"}]}, "meta": {}}
    get.return_value = fake_response(200, body)
    data, text = run_tool(make_tool(CrawlTool), {"url": "http://a.com", "max_pages": 2, "max_depth": 2})
    url, kw = call_args(get)
    assert url.endswith("/v1/webcontext/crawl")
    assert kw["params"] == {"url": "http://a.com", "max_pages": 2, "max_depth": 2}
    assert kw["timeout"] >= 60
    assert data == body and "## Home" in text and "md2" in text


@pytest.mark.parametrize("params", [{"url": "gopher://a.com"}, {"url": "https://a.com", "max_pages": 51}, {"url": "https://a.com", "max_depth": 4}])
def test_crawl_validation(get, params):
    with pytest.raises(Exception):
        run_tool(make_tool(CrawlTool), params)
    get.assert_not_called()


def test_brand_by_domain_and_url(get):
    body = {"data": {"name": "Acme", "description": "Rockets", "domain": "acme.com", "url": "https://acme.com"}, "meta": {}}
    get.return_value = fake_response(200, body)
    data, text = run_tool(make_tool(BrandTool), {"domain": "Acme.com"})
    assert call_args(get)[1]["params"] == {"domain": "acme.com"}
    assert "Acme" in text and data == body
    run_tool(make_tool(BrandTool), {"url": "https://acme.com/about"})
    assert call_args(get)[1]["params"] == {"url": "https://acme.com/about"}


@pytest.mark.parametrize("params", [{}, {"domain": "a.com", "url": "https://a.com"}, {"domain": "https://a.com"}, {"url": "a.com"}])
def test_brand_validation(get, params):
    with pytest.raises(Exception):
        run_tool(make_tool(BrandTool), params)
    get.assert_not_called()


def test_logo(get):
    body = {"data": {"url": "https://acme.com", "brand": {"logo_url": "https://acme.com/l.svg", "logos": []}}, "meta": {}}
    get.return_value = fake_response(200, body)
    data, text = run_tool(make_tool(LogoTool), {"domain": "acme.com"})
    url, kw = call_args(get)
    assert url.endswith("/v1/brand/logo") and kw["params"] == {"domain": "acme.com"}
    assert "https://acme.com/l.svg" in text and data == body


@pytest.mark.parametrize("bad", ["", "https://acme.com", "acme.com/path", "acme.com:8080", "user@acme.com", "localhost", "-a.com", "a b.com"])
def test_logo_requires_bare_domain(get, bad):
    with pytest.raises(Exception):
        run_tool(make_tool(LogoTool), {"domain": bad})
    get.assert_not_called()


@pytest.mark.parametrize("status,hint", [(401, "Invalid or missing"), (429, "Rate limit"), (502, "upstream")])
def test_api_errors_do_not_leak_key(get, status, hint):
    get.return_value = fake_response(status, {"error": {"code": "c", "message": f"upstream said {KEY} bad", "request_id": "req_1"}})
    with pytest.raises(Exception) as ei:
        run_tool(make_tool(LogoTool), {"domain": "acme.com"})
    msg = str(ei.value)
    assert KEY not in msg and "req_1" in msg and str(status) in msg


def test_non_json_error_and_missing_key(get):
    get.return_value = fake_response(503, None)
    with pytest.raises(Exception, match="503"):
        run_tool(make_tool(LogoTool), {"domain": "acme.com"})
    with pytest.raises(Exception, match="API key is not set"):
        run_tool(make_tool(LogoTool, key=""), {"domain": "acme.com"})


def test_network_errors_do_not_leak_key(get):
    get.side_effect = requests.ConnectionError(f"failed for Bearer {KEY}")
    with pytest.raises(Exception) as ei:
        run_tool(make_tool(LogoTool), {"domain": "acme.com"})
    assert KEY not in str(ei.value) and "ConnectionError" in str(ei.value)
    get.side_effect = requests.Timeout()
    with pytest.raises(Exception, match="timed out"):
        run_tool(make_tool(LogoTool), {"domain": "acme.com"})


def test_provider_validation_ok(get):
    get.return_value = fake_response(200, {"data": {"status": "active"}})
    ReplyNodesProvider()._validate_credentials({"replynodes_api_key": KEY})
    url, kw = call_args(get)
    assert url.endswith("/v1/agent/status") and kw["timeout"] > 0


def test_provider_validation_rejects(get):
    with pytest.raises(ToolProviderCredentialValidationError):
        ReplyNodesProvider()._validate_credentials({})
    get.assert_not_called()
    get.return_value = fake_response(401, {"error": {"code": "unauthorized", "message": "bad key", "request_id": "r"}})
    with pytest.raises(ToolProviderCredentialValidationError) as ei:
        ReplyNodesProvider()._validate_credentials({"replynodes_api_key": KEY})
    assert KEY not in str(ei.value)


def test_crawl_surfaces_page_error(get):
    body = {"data": {"pages": [{"url": "https://a.com/x", "depth": 1, "title": None, "markdown": None, "error": "timeout"}]}, "meta": {}}
    get.return_value = fake_response(200, body)
    _, text = run_tool(make_tool(CrawlTool), {"url": "https://a.com"})
    assert "page error: timeout" in text
