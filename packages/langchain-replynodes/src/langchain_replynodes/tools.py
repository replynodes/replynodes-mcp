"""LangChain tools for the ReplyNodes API."""

from __future__ import annotations

import json
import re
from typing import Any, Literal
from urllib.parse import urlparse

from langchain_core.callbacks import (
    AsyncCallbackManagerForToolRun,
    CallbackManagerForToolRun,
)
from langchain_core.tools import BaseTool
from pydantic import BaseModel, Field, SecretStr, field_validator, model_validator

from langchain_replynodes._client import (
    DEFAULT_BASE_URL,
    DEFAULT_TIMEOUT,
    ReplyNodesError,
    arequest,
    request,
)

# --------------------------------------------------------------------------- #
# Argument schemas
# --------------------------------------------------------------------------- #


class ScrapeInput(BaseModel):
    url: str = Field(description="Public http(s) URL of the page to fetch.")
    include_selectors: str | None = Field(
        default=None,
        description="Optional comma-separated CSS selectors to keep, e.g. 'article,.content'.",
    )
    exclude_selectors: str | None = Field(
        default=None,
        description="Optional comma-separated CSS selectors to drop, e.g. 'nav,.sidebar,footer'.",
    )
    max_chars: int | None = Field(
        default=None, ge=1, le=1048576, description="Optional cap on Markdown length."
    )


class SearchInput(BaseModel):
    query: str = Field(min_length=1, description="Search query text (max 512 bytes).")
    limit: int | None = Field(
        default=None, ge=1, le=50, description="Maximum number of results (1-50, default 10)."
    )
    page: int | None = Field(default=None, ge=1, le=2, description="Result page, 1 or 2.")
    language: Literal["en-US", "en-GB"] | None = Field(default=None, description="Result language.")
    time_range: Literal["week"] | None = Field(
        default=None, description="Set to 'week' to restrict to the past week."
    )

    @field_validator("query")
    @classmethod
    def _query_bytes(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 512:
            raise ValueError("query must be at most 512 bytes.")
        return v


class CrawlInput(BaseModel):
    url: str = Field(description="Start URL. Only same-origin links are followed.")
    max_pages: int | None = Field(default=None, ge=1, le=50, description="Maximum pages (1-50).")
    max_depth: int | None = Field(default=None, ge=1, le=3, description="Maximum link depth (1-3).")


class BrandInput(BaseModel):
    domain: str | None = Field(default=None, description="Company domain, e.g. 'apple.com'.")
    url: str | None = Field(
        default=None, description="One specific page URL to extract brand details from."
    )

    @model_validator(mode="after")
    def _one_of(self) -> BrandInput:
        if not self.domain and not self.url:
            raise ValueError("Provide either domain or url.")
        return self


_DOMAIN_RE = re.compile(
    r"^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9-]{2,63}$"
)


def _bare_domain(value: str) -> str:
    """Reduce 'https://user@www.Stripe.com:443/pricing?x=1' style input to 'www.stripe.com'.

    The API accepts a bare domain only (no scheme, port, path or credentials).
    Raises ValueError if the result is not a valid domain name.
    """
    value = value.strip()
    if "://" not in value:
        value = "//" + value
    try:
        host = urlparse(value).hostname or ""
    except ValueError as exc:
        raise ValueError("domain must be a bare domain such as 'stripe.com'.") from exc
    host = host.rstrip(".").lower()
    if not _DOMAIN_RE.match(host):
        raise ValueError("domain must be a bare domain such as 'stripe.com'.")
    return host


class LogoInput(BaseModel):
    domain: str = Field(description="Bare company domain, e.g. 'stripe.com'.")

    @model_validator(mode="after")
    def _normalize(self) -> LogoInput:
        self.domain = _bare_domain(self.domain)
        return self


# --------------------------------------------------------------------------- #
# Base tool
# --------------------------------------------------------------------------- #


def _dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2)


class _ReplyNodesTool(BaseTool):
    """Shared configuration for all ReplyNodes tools."""

    replynodes_api_key: SecretStr | None = Field(default=None, repr=False, exclude=True)
    """API key. Falls back to the REPLYNODES_API_KEY environment variable at call time."""
    base_url: str = DEFAULT_BASE_URL
    timeout: float = DEFAULT_TIMEOUT
    handle_tool_error: bool = True
    """Return API errors to the model as text instead of raising."""

    _path: str = ""

    def _key(self) -> str | None:
        return self.replynodes_api_key.get_secret_value() if self.replynodes_api_key else None

    def _params(self, **kwargs: Any) -> dict[str, Any]:
        return kwargs

    def _format(self, body: dict[str, Any]) -> str:
        return _dumps(body.get("data"))

    def _run(
        self, *args: Any, run_manager: CallbackManagerForToolRun | None = None, **kwargs: Any
    ) -> str:
        body = request(
            self._path,
            self._params(**kwargs),
            api_key=self._key(),
            base_url=self.base_url,
            timeout=self.timeout,
        )
        return self._format(body)

    async def _arun(
        self, *args: Any, run_manager: AsyncCallbackManagerForToolRun | None = None, **kwargs: Any
    ) -> str:
        body = await arequest(
            self._path,
            self._params(**kwargs),
            api_key=self._key(),
            base_url=self.base_url,
            timeout=self.timeout,
        )
        return self._format(body)


# --------------------------------------------------------------------------- #
# Tools
# --------------------------------------------------------------------------- #


class ReplyNodesScrapeTool(_ReplyNodesTool):
    """Fetch one URL and return its main content as clean Markdown (GET /v1/webcontext/scrape)."""

    name: str = "replynodes_scrape"
    description: str = (
        "Fetch a web page and return its main content as clean Markdown, with the page title. "
        "Use it to read the content of a specific URL. Optional CSS selectors and max_chars "
        "narrow the output."
    )
    args_schema: type[BaseModel] = ScrapeInput
    _path = "/v1/webcontext/scrape"

    def _format(self, body: dict[str, Any]) -> str:
        data = body.get("data") or {}
        markdown = data.get("markdown") or ""
        title = data.get("title")
        out = f"# {title}\n\n{markdown}" if title else markdown
        if data.get("truncated"):
            out += f"\n\n[truncated: {data.get('markdown_chars')} characters in full page]"
        return out


class ReplyNodesSearchTool(_ReplyNodesTool):
    """Search the public web (GET /v1/web/search)."""

    name: str = "replynodes_web_search"
    description: str = (
        "Search the public web (English) and return results with title, snippet, URL and domain. "
        "Use it to find pages; follow up with replynodes_scrape to read one."
    )
    args_schema: type[BaseModel] = SearchInput
    _path = "/v1/web/search"

    def _params(self, **kwargs: Any) -> dict[str, Any]:
        query = kwargs.pop("query")
        return {"q": query, **kwargs}

    def _format(self, body: dict[str, Any]) -> str:
        # Documented shape: body.data = {data: [records], pagination, meta}
        payload = body.get("data")
        records = payload.get("data", []) if isinstance(payload, dict) else payload or []
        results = [
            {
                "rank": r.get("rank"),
                "title": r.get("title"),
                "url": r.get("url"),
                "domain": r.get("domain"),
                "snippet": r.get("snippet"),
            }
            for r in records
        ]
        out: dict[str, Any] = {"results": results}
        meta = payload.get("meta") if isinstance(payload, dict) else None
        if isinstance(meta, dict) and meta.get("availability") == "partial":
            out["availability"] = "partial"
            out["engines_failed"] = meta.get("engines_failed", [])
        return _dumps(out)


class ReplyNodesCrawlTool(_ReplyNodesTool):
    """Crawl same-origin links from a URL (GET /v1/webcontext/crawl)."""

    name: str = "replynodes_crawl"
    description: str = (
        "Crawl a site starting from a URL, following same-origin links, and return each page's "
        "URL, depth, title and Markdown. Keep max_pages small to limit output size."
    )
    args_schema: type[BaseModel] = CrawlInput
    timeout: float = 120.0
    _path = "/v1/webcontext/crawl"

    def _format(self, body: dict[str, Any]) -> str:
        data = body.get("data") or {}
        pages = [
            {k: p.get(k) for k in ("url", "depth", "title", "markdown", "error") if k in p}
            for p in data.get("pages", [])
        ]
        return _dumps(
            {
                "url": data.get("url"),
                "total": data.get("total"),
                "completed": data.get("completed"),
                "errors": data.get("errors"),
                "pages": pages,
            }
        )


class ReplyNodesBrandTool(_ReplyNodesTool):
    """Look up a company's brand profile (GET /v1/brand/retrieve)."""

    name: str = "replynodes_brand"
    description: str = (
        "Look up a company's brand profile by domain (or one page URL): name, description, "
        "logos, colors, fonts, social links, favicon and og_image."
    )
    args_schema: type[BaseModel] = BrandInput
    _path = "/v1/brand/retrieve"


class ReplyNodesLogoTool(_ReplyNodesTool):
    """Look up a company's logo kit (GET /v1/brand/logo)."""

    name: str = "replynodes_logo"
    description: str = (
        "Look up a company's logo by bare domain (e.g. stripe.com): primary logo URL, logo "
        "variants, favicon and og_image."
    )
    args_schema: type[BaseModel] = LogoInput
    _path = "/v1/brand/logo"


def get_replynodes_tools(
    api_key: str | None = None,
    *,
    base_url: str = DEFAULT_BASE_URL,
    timeout: float | None = None,
) -> list[BaseTool]:
    """Return all ReplyNodes tools, sharing one configuration.

    ``api_key`` falls back to the ``REPLYNODES_API_KEY`` environment variable at call time.
    """
    kwargs: dict[str, Any] = {
        "replynodes_api_key": SecretStr(api_key) if api_key else None,
        "base_url": base_url,
    }
    if timeout is not None:
        kwargs["timeout"] = timeout
    return [
        ReplyNodesScrapeTool(**kwargs),
        ReplyNodesSearchTool(**kwargs),
        ReplyNodesCrawlTool(**kwargs),
        ReplyNodesBrandTool(**kwargs),
        ReplyNodesLogoTool(**kwargs),
    ]


__all__ = [
    "ReplyNodesBrandTool",
    "ReplyNodesCrawlTool",
    "ReplyNodesError",
    "ReplyNodesLogoTool",
    "ReplyNodesScrapeTool",
    "ReplyNodesSearchTool",
    "get_replynodes_tools",
]
