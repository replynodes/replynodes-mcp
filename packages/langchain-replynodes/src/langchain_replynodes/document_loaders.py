"""Document loader backed by the ReplyNodes scrape and crawl endpoints."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from typing import Any, Literal

from langchain_core.document_loaders import BaseLoader
from langchain_core.documents import Document
from pydantic import SecretStr

from langchain_replynodes._client import (
    DEFAULT_BASE_URL,
    DEFAULT_TIMEOUT,
    arequest,
    request,
)


def _page_metadata(url: str, title: Any, meta: Any, request_id: Any) -> dict[str, Any]:
    out: dict[str, Any] = {"source": url}
    if title:
        out["title"] = title
    if isinstance(meta, dict):
        for k in ("description", "author", "language", "published_date", "site_name", "word_count"):
            if meta.get(k) is not None:
                out[k] = meta[k]
    if request_id:
        out["request_id"] = request_id
    return out


class ReplyNodesLoader(BaseLoader):
    """Load web pages as Markdown documents.

    ``mode="scrape"`` loads each URL in ``urls``. ``mode="crawl"`` crawls each URL
    (same-origin links) and yields one document per page.
    """

    def __init__(
        self,
        urls: str | list[str],
        *,
        mode: Literal["scrape", "crawl"] = "scrape",
        api_key: str | None = None,
        max_pages: int | None = None,
        max_depth: int | None = None,
        include_selectors: str | None = None,
        exclude_selectors: str | None = None,
        max_chars: int | None = None,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float | None = None,
    ) -> None:
        if mode not in ("scrape", "crawl"):
            raise ValueError("mode must be 'scrape' or 'crawl'")
        self.urls = [urls] if isinstance(urls, str) else list(urls)
        self.mode = mode
        self._api_key = SecretStr(api_key) if api_key else None
        self.max_pages = max_pages
        self.max_depth = max_depth
        self.include_selectors = include_selectors
        self.exclude_selectors = exclude_selectors
        self.max_chars = max_chars
        self.base_url = base_url
        self.timeout = (
            timeout if timeout is not None else (120.0 if mode == "crawl" else DEFAULT_TIMEOUT)
        )

    def __repr__(self) -> str:
        return f"ReplyNodesLoader(urls={self.urls!r}, mode={self.mode!r})"

    def _call_args(self, url: str) -> tuple[str, dict[str, Any]]:
        if self.mode == "crawl":
            return "/v1/webcontext/crawl", {
                "url": url,
                "max_pages": self.max_pages,
                "max_depth": self.max_depth,
            }
        return "/v1/webcontext/scrape", {
            "url": url,
            "include_selectors": self.include_selectors,
            "exclude_selectors": self.exclude_selectors,
            "max_chars": self.max_chars,
        }

    def _documents(self, body: dict[str, Any], url: str) -> list[Document]:
        data = body.get("data") or {}
        request_id = (body.get("meta") or {}).get("request_id")
        if self.mode == "crawl":
            docs = []
            for page in data.get("pages", []):
                if page.get("error") or page.get("markdown") is None:
                    continue
                meta = _page_metadata(
                    page["url"], page.get("title"), page.get("metadata"), request_id
                )
                meta["depth"] = page.get("depth")
                docs.append(Document(page_content=page["markdown"], metadata=meta))
            return docs
        meta = _page_metadata(
            data.get("url") or url, data.get("title"), data.get("metadata"), request_id
        )
        meta["truncated"] = bool(data.get("truncated"))
        return [Document(page_content=data.get("markdown") or "", metadata=meta)]

    def _key(self) -> str | None:
        return self._api_key.get_secret_value() if self._api_key else None

    def lazy_load(self) -> Iterator[Document]:
        for url in self.urls:
            path, params = self._call_args(url)
            body = request(
                path, params, api_key=self._key(), base_url=self.base_url, timeout=self.timeout
            )
            yield from self._documents(body, url)

    async def alazy_load(self) -> AsyncIterator[Document]:
        for url in self.urls:
            path, params = self._call_args(url)
            body = await arequest(
                path, params, api_key=self._key(), base_url=self.base_url, timeout=self.timeout
            )
            for doc in self._documents(body, url):
                yield doc
