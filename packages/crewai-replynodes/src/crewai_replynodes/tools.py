"""CrewAI tools for the ReplyNodes API."""

from __future__ import annotations

import json
from typing import Any, Literal

from crewai.tools import BaseTool, EnvVar
from pydantic import BaseModel, Field, SecretStr, field_validator, model_validator

from crewai_replynodes._client import (
    API_KEY_ENV,
    DEFAULT_BASE_URL,
    DEFAULT_TIMEOUT,
    ReplyNodesError,
    bare_domain,
    company_params,
    request,
    search_records,
)

# --------------------------------------------------------------------------- #
# Argument schemas
# --------------------------------------------------------------------------- #


class ScrapeInput(BaseModel):
    url: str = Field(description="Public http(s) URL of the page to fetch.")
    include_selectors: str | None = Field(
        default=None, description="Optional comma-separated CSS selectors to keep."
    )
    exclude_selectors: str | None = Field(
        default=None, description="Optional comma-separated CSS selectors to drop."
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


class CompanySearchInput(BaseModel):
    query: str = Field(
        min_length=1, description="Keyword to search companies by, e.g. 'carbon accounting'."
    )
    countries: str | None = Field(
        default=None, description="Optional comma-separated country filter."
    )
    employees_min: int | None = Field(default=None, ge=0, description="Minimum employee count.")
    employees_max: int | None = Field(default=None, ge=0, description="Maximum employee count.")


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


class LogoInput(BaseModel):
    domain: str = Field(description="Bare company domain, e.g. 'stripe.com'.")

    @model_validator(mode="after")
    def _normalize(self) -> LogoInput:
        self.domain = bare_domain(self.domain)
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
    env_vars: list[EnvVar] = [  # noqa: RUF012 - pydantic field default, not shared class state
        EnvVar(
            name=API_KEY_ENV,
            description="ReplyNodes API key (free key with 500 credits: "
            "https://platform.replynodes.com/api-keys)",
            required=True,
        )
    ]

    _path: str = ""

    def _key(self) -> str | None:
        return self.replynodes_api_key.get_secret_value() if self.replynodes_api_key else None

    def _params(self, **kwargs: Any) -> dict[str, Any]:
        return kwargs

    def _format(self, body: dict[str, Any]) -> str:
        return _dumps(body.get("data"))

    def _run(self, **kwargs: Any) -> str:
        body = request(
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
    """Fetch one URL and return its main content as Markdown (GET /v1/webcontext/scrape)."""

    name: str = "ReplyNodes page to Markdown"
    description: str = (
        "Fetch a web page and return its main content as clean Markdown, with the page title. "
        "Use it to read the content of a specific URL."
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

    name: str = "ReplyNodes web search"
    description: str = (
        "Search the public web (English) and return results with title, snippet, URL and "
        "domain. Use it to find pages; follow up with the page tool to read one."
    )
    args_schema: type[BaseModel] = SearchInput
    _path = "/v1/web/search"

    def _params(self, **kwargs: Any) -> dict[str, Any]:
        query = kwargs.pop("query")
        return {"q": query, **kwargs}

    def _format(self, body: dict[str, Any]) -> str:
        records, meta = search_records(body)
        out: dict[str, Any] = {
            "results": [
                {k: r.get(k) for k in ("rank", "title", "url", "domain", "snippet")}
                for r in records
            ]
        }
        if meta.get("availability") == "partial":
            out["availability"] = "partial"
            out["engines_failed"] = meta.get("engines_failed", [])
        return _dumps(out)


class ReplyNodesCrawlTool(_ReplyNodesTool):
    """Crawl same-origin links from a URL (GET /v1/webcontext/crawl)."""

    name: str = "ReplyNodes site crawl"
    description: str = (
        "Crawl a site starting from a URL, following same-origin links, and return each "
        "page's URL, depth, title and Markdown. Keep max_pages small to limit output size."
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


class ReplyNodesCompanySearchTool(_ReplyNodesTool):
    """Search companies by keyword (GET /v1/company/search)."""

    name: str = "ReplyNodes company search"
    description: str = (
        "Search companies by keyword (for example 'carbon accounting'). Returns name, domain, "
        "description, industries, headquarters, employees and funding. Optional filters: "
        "countries, employees_min, employees_max."
    )
    args_schema: type[BaseModel] = CompanySearchInput
    _path = "/v1/company/search"

    def _params(self, **kwargs: Any) -> dict[str, Any]:
        return company_params(
            kwargs["query"],
            kwargs.get("countries"),
            kwargs.get("employees_min"),
            kwargs.get("employees_max"),
        )

    def _format(self, body: dict[str, Any]) -> str:
        return _dumps((body.get("data") or {}).get("results") or [])


class ReplyNodesBrandTool(_ReplyNodesTool):
    """Look up a company's brand profile (GET /v1/brand/retrieve)."""

    name: str = "ReplyNodes brand lookup"
    description: str = (
        "Look up a company's brand profile by domain (or one page URL): name, description, "
        "logos, colors, fonts and og_image."
    )
    args_schema: type[BaseModel] = BrandInput
    _path = "/v1/brand/retrieve"

    def _params(self, **kwargs: Any) -> dict[str, Any]:
        domain, url = kwargs.get("domain"), kwargs.get("url")
        if domain:
            return {"domain": bare_domain(domain)}
        return {"url": url}


class ReplyNodesLogoTool(_ReplyNodesTool):
    """Look up a company's logo kit (GET /v1/brand/logo)."""

    name: str = "ReplyNodes logo lookup"
    description: str = (
        "Look up a company's logo by bare domain (e.g. stripe.com): the logo URL, logo "
        "variants, favicon URL and og_image (nested under 'brand' in the result)."
    )
    args_schema: type[BaseModel] = LogoInput
    _path = "/v1/brand/logo"

    def _params(self, **kwargs: Any) -> dict[str, Any]:
        return {"domain": bare_domain(kwargs["domain"])}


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
        ReplyNodesCompanySearchTool(**kwargs),
        ReplyNodesBrandTool(**kwargs),
        ReplyNodesLogoTool(**kwargs),
    ]


__all__ = [
    "ReplyNodesBrandTool",
    "ReplyNodesCompanySearchTool",
    "ReplyNodesCrawlTool",
    "ReplyNodesError",
    "ReplyNodesLogoTool",
    "ReplyNodesScrapeTool",
    "ReplyNodesSearchTool",
    "get_replynodes_tools",
]
