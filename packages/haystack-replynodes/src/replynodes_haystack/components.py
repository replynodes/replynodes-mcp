"""Haystack 2.x components for the ReplyNodes API."""

from __future__ import annotations

import logging
from typing import Any

from haystack import Document, component, default_from_dict, default_to_dict
from haystack.utils import Secret, deserialize_secrets_inplace

from replynodes_haystack._client import (
    DEFAULT_BASE_URL,
    DEFAULT_TIMEOUT,
    ReplyNodesError,
    arequest,
    bare_domain,
    company_params,
    request,
    search_records,
)

logger = logging.getLogger(__name__)

API_KEY_ENV = "REPLYNODES_API_KEY"


def _default_secret() -> Secret:
    return Secret.from_env_var(API_KEY_ENV, strict=False)


class _Base:
    """Shared configuration, key handling and (de)serialization."""

    _path: str = ""
    _default_timeout: float = DEFAULT_TIMEOUT

    def __init__(
        self,
        api_key: Secret | None = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else _default_secret()
        self.base_url = base_url
        self.timeout = timeout if timeout is not None else self._default_timeout

    def __repr__(self) -> str:
        return f"{type(self).__name__}(base_url={self.base_url!r}, timeout={self.timeout!r})"

    def _key(self) -> str | None:
        return self.api_key.resolve_value()

    def _get(self, params: dict[str, Any], path: str | None = None) -> dict[str, Any]:
        return request(
            path or self._path,
            params,
            api_key=self._key(),
            base_url=self.base_url,
            timeout=self.timeout,
        )

    async def _aget(self, params: dict[str, Any], path: str | None = None) -> dict[str, Any]:
        return await arequest(
            path or self._path,
            params,
            api_key=self._key(),
            base_url=self.base_url,
            timeout=self.timeout,
        )

    def _init_params(self) -> dict[str, Any]:
        return {}

    def to_dict(self) -> dict[str, Any]:
        """Serialize the component. The API key is stored as a Secret (env var name), never raw."""
        return default_to_dict(
            self,
            api_key=self.api_key.to_dict(),
            base_url=self.base_url,
            timeout=self.timeout,
            **self._init_params(),
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Any:
        deserialize_secrets_inplace(data["init_parameters"], keys=["api_key"])
        return default_from_dict(cls, data)


def _page_document(page: dict[str, Any], fallback_url: str | None = None) -> Document:
    meta = {
        "url": page.get("url") or fallback_url,
        "title": page.get("title"),
    }
    extra = page.get("metadata")
    if isinstance(extra, dict):
        for k in ("description", "site_name", "language", "author", "published_date"):
            if extra.get(k):
                meta[k] = extra[k]
    if "depth" in page:
        meta["depth"] = page["depth"]
    if "truncated" in page:
        meta["truncated"] = page["truncated"]
    return Document(
        content=page.get("markdown") or "", meta={k: v for k, v in meta.items() if v is not None}
    )


@component
class ReplyNodesFetcher(_Base):
    """Fetch URLs and return their main content as Markdown Documents (GET /v1/webcontext/scrape).

    ### Usage
    ```python
    fetcher = ReplyNodesFetcher()  # reads REPLYNODES_API_KEY
    docs = fetcher.run(urls=["https://n8n.io"])["documents"]
    ```
    """

    _path = "/v1/webcontext/scrape"

    def __init__(
        self,
        api_key: Secret | None = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float | None = None,
        raise_on_failure: bool = True,
        include_selectors: str | None = None,
        exclude_selectors: str | None = None,
        max_chars: int | None = None,
    ) -> None:
        """
        :param api_key: ReplyNodes API key as a Secret. Defaults to env var REPLYNODES_API_KEY.
        :param raise_on_failure: If False, URLs that fail are logged and skipped.
        :param include_selectors: Comma-separated CSS selectors to keep.
        :param exclude_selectors: Comma-separated CSS selectors to drop.
        :param max_chars: Optional cap on Markdown length per page.
        """
        _Base.__init__(self, api_key, base_url, timeout)
        self.raise_on_failure = raise_on_failure
        self.include_selectors = include_selectors
        self.exclude_selectors = exclude_selectors
        self.max_chars = max_chars

    def _init_params(self) -> dict[str, Any]:
        return {
            "raise_on_failure": self.raise_on_failure,
            "include_selectors": self.include_selectors,
            "exclude_selectors": self.exclude_selectors,
            "max_chars": self.max_chars,
        }

    def _params(self, url: str) -> dict[str, Any]:
        return {
            "url": url,
            "include_selectors": self.include_selectors,
            "exclude_selectors": self.exclude_selectors,
            "max_chars": self.max_chars,
        }

    def _doc(self, url: str, body: dict[str, Any]) -> Document:
        return _page_document(body.get("data") or {}, fallback_url=url)

    @component.output_types(documents=list[Document])
    def run(self, urls: list[str]) -> dict[str, list[Document]]:
        """Fetch each URL. :param urls: Public http(s) URLs."""
        docs: list[Document] = []
        for url in urls:
            try:
                docs.append(self._doc(url, self._get(self._params(url))))
            except ReplyNodesError as exc:
                if self.raise_on_failure:
                    raise
                logger.warning("Skipping %s: %s", url, exc)
        return {"documents": docs}

    @component.output_types(documents=list[Document])
    async def run_async(self, urls: list[str]) -> dict[str, list[Document]]:
        """Async version of `run`."""
        docs: list[Document] = []
        for url in urls:
            try:
                docs.append(self._doc(url, await self._aget(self._params(url))))
            except ReplyNodesError as exc:
                if self.raise_on_failure:
                    raise
                logger.warning("Skipping %s: %s", url, exc)
        return {"documents": docs}


@component
class ReplyNodesWebSearch(_Base):
    """Search the public web (GET /v1/web/search). Content is the result snippet."""

    _path = "/v1/web/search"

    def __init__(
        self,
        api_key: Secret | None = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float | None = None,
        limit: int | None = None,
    ) -> None:
        """:param limit: Default maximum number of results (1-50)."""
        _Base.__init__(self, api_key, base_url, timeout)
        self.limit = limit

    def _init_params(self) -> dict[str, Any]:
        return {"limit": self.limit}

    @staticmethod
    def _convert(body: dict[str, Any]) -> dict[str, Any]:
        records, _ = search_records(body)
        docs = [
            Document(
                content=r.get("snippet") or "",
                meta={
                    k: r.get(k) for k in ("title", "url", "domain", "rank") if r.get(k) is not None
                },
            )
            for r in records
        ]
        return {"documents": docs, "links": [r["url"] for r in records if r.get("url")]}

    @component.output_types(documents=list[Document], links=list[str])
    def run(self, query: str, limit: int | None = None) -> dict[str, Any]:
        """:param query: Search text (max 512 bytes). :param limit: Override the default limit."""
        eff = limit if limit is not None else self.limit
        return self._convert(self._get({"q": query, "limit": eff}))

    @component.output_types(documents=list[Document], links=list[str])
    async def run_async(self, query: str, limit: int | None = None) -> dict[str, Any]:
        """Async version of `run`."""
        eff = limit if limit is not None else self.limit
        return self._convert(await self._aget({"q": query, "limit": eff}))


@component
class ReplyNodesCrawler(_Base):
    """Crawl same-origin links from a URL, one Document per page (GET /v1/webcontext/crawl)."""

    _path = "/v1/webcontext/crawl"
    _default_timeout = 120.0

    def __init__(
        self,
        api_key: Secret | None = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float | None = None,
        max_pages: int | None = None,
        max_depth: int | None = None,
    ) -> None:
        """:param max_pages: Default maximum pages (1-50). :param max_depth: Default depth (1-3)."""
        _Base.__init__(self, api_key, base_url, timeout)
        self.max_pages = max_pages
        self.max_depth = max_depth

    def _init_params(self) -> dict[str, Any]:
        return {"max_pages": self.max_pages, "max_depth": self.max_depth}

    def _params(self, url: str, max_pages: int | None, max_depth: int | None) -> dict[str, Any]:
        return {
            "url": url,
            "max_pages": max_pages if max_pages is not None else self.max_pages,
            "max_depth": max_depth if max_depth is not None else self.max_depth,
        }

    @staticmethod
    def _convert(body: dict[str, Any]) -> dict[str, list[Document]]:
        pages = (body.get("data") or {}).get("pages") or []
        return {
            "documents": [
                _page_document(p) for p in pages if isinstance(p, dict) and not p.get("error")
            ]
        }

    @component.output_types(documents=list[Document])
    def run(
        self, url: str, max_pages: int | None = None, max_depth: int | None = None
    ) -> dict[str, list[Document]]:
        """:param url: Start URL. :param max_pages: 1-50. :param max_depth: 1-3."""
        return self._convert(self._get(self._params(url, max_pages, max_depth)))

    @component.output_types(documents=list[Document])
    async def run_async(
        self, url: str, max_pages: int | None = None, max_depth: int | None = None
    ) -> dict[str, list[Document]]:
        """Async version of `run`."""
        return self._convert(await self._aget(self._params(url, max_pages, max_depth)))


@component
class ReplyNodesCompanySearch(_Base):
    """Search companies by keyword, e.g. "carbon accounting" (GET /v1/company/search)."""

    _path = "/v1/company/search"

    @component.output_types(companies=list[dict])
    def run(
        self,
        query: str,
        countries: list[str] | None = None,
        employees_min: int | None = None,
        employees_max: int | None = None,
    ) -> dict[str, list[dict[str, Any]]]:
        """
        :param query: Keyword to search for, e.g. "carbon accounting".
        :param countries: Optional country filter (sent comma-separated).
        :param employees_min: Optional minimum employee count.
        :param employees_max: Optional maximum employee count.
        """
        body = self._get(company_params(query, countries, employees_min, employees_max))
        return {"companies": (body.get("data") or {}).get("results") or []}

    @component.output_types(companies=list[dict])
    async def run_async(
        self,
        query: str,
        countries: list[str] | None = None,
        employees_min: int | None = None,
        employees_max: int | None = None,
    ) -> dict[str, list[dict[str, Any]]]:
        """Async version of `run`."""
        body = await self._aget(company_params(query, countries, employees_min, employees_max))
        return {"companies": (body.get("data") or {}).get("results") or []}


@component
class ReplyNodesBrandFetcher(_Base):
    """Look up a company's brand profile by domain or page URL (GET /v1/brand/retrieve)."""

    _path = "/v1/brand/retrieve"

    @staticmethod
    def _params(domain: str | None, url: str | None) -> dict[str, Any]:
        if not domain and not url:
            raise ValueError("Provide either domain or url.")
        return {"domain": bare_domain(domain) if domain else None, "url": None if domain else url}

    @component.output_types(brand=dict)
    def run(self, domain: str | None = None, url: str | None = None) -> dict[str, dict[str, Any]]:
        """:param domain: Company domain, e.g. "apple.com". :param url: One page URL instead."""
        body = self._get(self._params(domain, url))
        return {"brand": body.get("data") or {}}

    @component.output_types(brand=dict)
    async def run_async(
        self, domain: str | None = None, url: str | None = None
    ) -> dict[str, dict[str, Any]]:
        """Async version of `run`."""
        body = await self._aget(self._params(domain, url))
        return {"brand": body.get("data") or {}}


@component
class ReplyNodesLogoFetcher(_Base):
    """Look up a company's logo kit by bare domain (GET /v1/brand/logo)."""

    _path = "/v1/brand/logo"

    @component.output_types(logo=dict)
    def run(self, domain: str) -> dict[str, dict[str, Any]]:
        """:param domain: Bare company domain, e.g. "stripe.com"."""
        body = self._get({"domain": bare_domain(domain)})
        return {"logo": body.get("data") or {}}

    @component.output_types(logo=dict)
    async def run_async(self, domain: str) -> dict[str, dict[str, Any]]:
        """Async version of `run`."""
        body = await self._aget({"domain": bare_domain(domain)})
        return {"logo": body.get("data") or {}}
