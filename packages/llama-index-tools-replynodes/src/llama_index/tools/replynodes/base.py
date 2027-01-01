"""ReplyNodes tool spec for LlamaIndex agents."""

from __future__ import annotations

import copy
from typing import Any, ClassVar

from llama_index.core.schema import Document
from llama_index.core.tools.tool_spec.base import BaseToolSpec

from llama_index.tools.replynodes._client import (
    DEFAULT_BASE_URL,
    DEFAULT_TIMEOUT,
    arequest,
    bare_domain,
    company_params,
    request,
    search_records,
)


def _page_document(page: dict[str, Any], fallback_url: str | None = None) -> Document:
    meta: dict[str, Any] = {"url": page.get("url") or fallback_url, "title": page.get("title")}
    extra = page.get("metadata")
    if isinstance(extra, dict):
        for k in ("description", "site_name", "language", "author", "published_date"):
            if extra.get(k):
                meta[k] = extra[k]
    if "depth" in page:
        meta["depth"] = page["depth"]
    return Document(
        text=page.get("markdown") or "",
        metadata={k: v for k, v in meta.items() if v is not None},
    )


def _search_documents(body: dict[str, Any]) -> list[Document]:
    records, _ = search_records(body)
    return [
        Document(
            text=r.get("snippet") or "",
            metadata={
                k: r.get(k) for k in ("title", "url", "domain", "rank") if r.get(k) is not None
            },
        )
        for r in records
    ]


def _crawl_documents(body: dict[str, Any]) -> list[Document]:
    pages = (body.get("data") or {}).get("pages") or []
    return [_page_document(p) for p in pages if isinstance(p, dict) and not p.get("error")]


def _companies(body: dict[str, Any]) -> list[dict[str, Any]]:
    return (body.get("data") or {}).get("results") or []


class ReplyNodesToolSpec(BaseToolSpec):
    """Tools for the ReplyNodes API: page to Markdown, web search, crawl, company search by
    keyword, brand and logo lookup.

    An API key is required (free key with 500 credits:
    https://platform.replynodes.com/api-keys). Pass ``api_key`` or set the
    ``REPLYNODES_API_KEY`` environment variable (read when a tool runs).

    Example:
        >>> spec = ReplyNodesToolSpec()
        >>> tools = spec.to_tool_list()
    """

    spec_functions: ClassVar[list[str | tuple[str, str]]] = [
        ("scrape", "ascrape"),
        ("web_search", "aweb_search"),
        ("crawl", "acrawl"),
        ("company_search", "acompany_search"),
        ("brand", "abrand"),
        ("logo", "alogo"),
    ]

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self._api_key = api_key
        self.base_url = base_url
        self.timeout = timeout

    def __repr__(self) -> str:
        return f"{type(self).__name__}(base_url={self.base_url!r}, timeout={self.timeout!r})"

    def __getstate__(self) -> dict[str, Any]:
        state = dict(self.__dict__)
        state["_api_key"] = None  # never serialize the key; it is re-read from the environment
        return state

    def __deepcopy__(self, memo: dict[int, Any]) -> ReplyNodesToolSpec:
        # Unlike pickling, an in-process copy keeps an explicitly passed key.
        clone = type(self).__new__(type(self))
        memo[id(self)] = clone
        for k, v in self.__dict__.items():
            setattr(clone, k, copy.deepcopy(v, memo))
        return clone

    def _get(self, path: str, params: dict[str, Any], timeout: float | None = None) -> Any:
        return request(
            path,
            params,
            api_key=self._api_key,
            base_url=self.base_url,
            timeout=timeout or self.timeout,
        )

    async def _aget(self, path: str, params: dict[str, Any], timeout: float | None = None) -> Any:
        return await arequest(
            path,
            params,
            api_key=self._api_key,
            base_url=self.base_url,
            timeout=timeout or self.timeout,
        )

    # -- scrape ------------------------------------------------------------- #

    @staticmethod
    def _scrape_params(url: str, max_chars: int | None) -> dict[str, Any]:
        return {"url": url, "max_chars": max_chars}

    def scrape(self, url: str, max_chars: int | None = None) -> list[Document]:
        """Fetch a web page and return its main content as clean Markdown, with title and URL.

        Args:
            url: Public http(s) URL of the page to fetch.
            max_chars: Optional cap on Markdown length.
        """
        body = self._get("/v1/webcontext/scrape", self._scrape_params(url, max_chars))
        return [_page_document(body.get("data") or {}, fallback_url=url)]

    async def ascrape(self, url: str, max_chars: int | None = None) -> list[Document]:
        """Fetch a web page and return its main content as clean Markdown, with title and URL.

        Args:
            url: Public http(s) URL of the page to fetch.
            max_chars: Optional cap on Markdown length.
        """
        body = await self._aget("/v1/webcontext/scrape", self._scrape_params(url, max_chars))
        return [_page_document(body.get("data") or {}, fallback_url=url)]

    # -- web search --------------------------------------------------------- #

    def web_search(self, query: str, limit: int | None = None) -> list[Document]:
        """Search the public web and return results (snippet as text; title, url, domain, rank
        as metadata). Use scrape to read a result page.

        Args:
            query: Search text (max 512 bytes).
            limit: Maximum number of results (1-50, default 10).
        """
        body = self._get("/v1/web/search", {"q": query, "limit": limit})
        return _search_documents(body)

    async def aweb_search(self, query: str, limit: int | None = None) -> list[Document]:
        """Search the public web and return results (snippet as text; title, url, domain, rank
        as metadata). Use scrape to read a result page.

        Args:
            query: Search text (max 512 bytes).
            limit: Maximum number of results (1-50, default 10).
        """
        body = await self._aget("/v1/web/search", {"q": query, "limit": limit})
        return _search_documents(body)

    # -- crawl -------------------------------------------------------------- #

    def crawl(
        self, url: str, max_pages: int | None = None, max_depth: int | None = None
    ) -> list[Document]:
        """Crawl a site from a start URL, following same-origin links, and return one Markdown
        document per page. Keep max_pages small to limit output size.

        Args:
            url: Start URL.
            max_pages: Maximum pages (1-50).
            max_depth: Maximum link depth (1-3).
        """
        body = self._get(
            "/v1/webcontext/crawl",
            {"url": url, "max_pages": max_pages, "max_depth": max_depth},
            timeout=max(self.timeout, 120.0),
        )
        return _crawl_documents(body)

    async def acrawl(
        self, url: str, max_pages: int | None = None, max_depth: int | None = None
    ) -> list[Document]:
        """Crawl a site from a start URL, following same-origin links, and return one Markdown
        document per page. Keep max_pages small to limit output size.

        Args:
            url: Start URL.
            max_pages: Maximum pages (1-50).
            max_depth: Maximum link depth (1-3).
        """
        body = await self._aget(
            "/v1/webcontext/crawl",
            {"url": url, "max_pages": max_pages, "max_depth": max_depth},
            timeout=max(self.timeout, 120.0),
        )
        return _crawl_documents(body)

    # -- company search ----------------------------------------------------- #

    def company_search(
        self,
        query: str,
        countries: str | None = None,
        employees_min: int | None = None,
        employees_max: int | None = None,
    ) -> list[dict[str, Any]]:
        """Search companies by keyword, for example "carbon accounting". Returns name, domain,
        description, industries, headquarters, employees and funding.

        Args:
            query: Keyword to search for.
            countries: Optional comma-separated country filter.
            employees_min: Optional minimum employee count.
            employees_max: Optional maximum employee count.
        """
        body = self._get(
            "/v1/company/search", company_params(query, countries, employees_min, employees_max)
        )
        return _companies(body)

    async def acompany_search(
        self,
        query: str,
        countries: str | None = None,
        employees_min: int | None = None,
        employees_max: int | None = None,
    ) -> list[dict[str, Any]]:
        """Search companies by keyword, for example "carbon accounting". Returns name, domain,
        description, industries, headquarters, employees and funding.

        Args:
            query: Keyword to search for.
            countries: Optional comma-separated country filter.
            employees_min: Optional minimum employee count.
            employees_max: Optional maximum employee count.
        """
        body = await self._aget(
            "/v1/company/search", company_params(query, countries, employees_min, employees_max)
        )
        return _companies(body)

    # -- brand / logo ------------------------------------------------------- #

    @staticmethod
    def _brand_params(domain: str | None, url: str | None) -> dict[str, Any]:
        if not domain and not url:
            raise ValueError("Provide either domain or url.")
        return {"domain": bare_domain(domain)} if domain else {"url": url}

    def brand(self, domain: str | None = None, url: str | None = None) -> dict[str, Any]:
        """Look up a company's brand profile by domain (or one page URL): name, description,
        logos, colors, fonts and og_image.

        Args:
            domain: Company domain, e.g. "apple.com".
            url: One specific page URL to extract brand details from (instead of domain).
        """
        body = self._get("/v1/brand/retrieve", self._brand_params(domain, url))
        return body.get("data") or {}

    async def abrand(self, domain: str | None = None, url: str | None = None) -> dict[str, Any]:
        """Look up a company's brand profile by domain (or one page URL): name, description,
        logos, colors, fonts and og_image.

        Args:
            domain: Company domain, e.g. "apple.com".
            url: One specific page URL to extract brand details from (instead of domain).
        """
        body = await self._aget("/v1/brand/retrieve", self._brand_params(domain, url))
        return body.get("data") or {}

    def logo(self, domain: str) -> dict[str, Any]:
        """Look up a company's logo by bare domain (e.g. stripe.com): the logo URL, logo
        variants, favicon URL and og_image (nested under ``brand`` in the result).

        Args:
            domain: Bare company domain.
        """
        body = self._get("/v1/brand/logo", {"domain": bare_domain(domain)})
        return body.get("data") or {}

    async def alogo(self, domain: str) -> dict[str, Any]:
        """Look up a company's logo by bare domain (e.g. stripe.com): the logo URL, logo
        variants, favicon URL and og_image (nested under ``brand`` in the result).

        Args:
            domain: Bare company domain.
        """
        body = await self._aget("/v1/brand/logo", {"domain": bare_domain(domain)})
        return body.get("data") or {}
