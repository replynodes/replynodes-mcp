"""Haystack Tool / Toolset wrappers so agents can call the ReplyNodes components."""

from __future__ import annotations

import json
from typing import Any

from haystack.tools import ComponentTool, Toolset
from haystack.utils import Secret

from replynodes_haystack._client import DEFAULT_BASE_URL
from replynodes_haystack.components import (
    ReplyNodesBrandFetcher,
    ReplyNodesCompanySearch,
    ReplyNodesCrawler,
    ReplyNodesFetcher,
    ReplyNodesLogoFetcher,
    ReplyNodesWebSearch,
)


def documents_to_string(documents: list[Any]) -> str:
    """Render Documents as text for an LLM (module-level so tools stay serializable)."""
    parts = []
    for d in documents:
        head = " | ".join(str(d.meta[k]) for k in ("title", "url") if d.meta.get(k))
        parts.append(f"{head}\n{d.content}" if head else d.content)
    return "\n\n---\n\n".join(parts)


def json_to_string(value: Any) -> str:
    """Render dict / list results as JSON text."""
    return json.dumps(value, ensure_ascii=False, indent=2, default=str)


def _tools(api_key: Secret | None, base_url: str) -> list[ComponentTool]:
    kw: dict[str, Any] = {"api_key": api_key, "base_url": base_url}
    docs = {"documents": {"source": "documents", "handler": documents_to_string}}
    return [
        ComponentTool(
            component=ReplyNodesFetcher(**kw),
            name="replynodes_scrape",
            description="Fetch web pages by URL and return their main content as Markdown.",
            outputs_to_string=docs["documents"],
        ),
        ComponentTool(
            component=ReplyNodesWebSearch(**kw),
            name="replynodes_web_search",
            description="Search the public web and return results with title, URL and snippet.",
            outputs_to_string=docs["documents"],
        ),
        ComponentTool(
            component=ReplyNodesCrawler(**kw),
            name="replynodes_crawl",
            description=(
                "Crawl a site from a start URL (same-origin links) and return each page as "
                "Markdown. Keep max_pages small."
            ),
            outputs_to_string=docs["documents"],
        ),
        ComponentTool(
            component=ReplyNodesCompanySearch(**kw),
            name="replynodes_company_search",
            description=(
                "Search companies by keyword (for example 'carbon accounting'), optionally "
                "filtered by countries and employee count."
            ),
            outputs_to_string={"source": "companies", "handler": json_to_string},
        ),
        ComponentTool(
            component=ReplyNodesBrandFetcher(**kw),
            name="replynodes_brand",
            description="Look up a company's brand profile by domain or page URL.",
            outputs_to_string={"source": "brand", "handler": json_to_string},
        ),
        ComponentTool(
            component=ReplyNodesLogoFetcher(**kw),
            name="replynodes_logo",
            description="Look up a company's logo kit by bare domain, e.g. stripe.com.",
            outputs_to_string={"source": "logo", "handler": json_to_string},
        ),
    ]


class ReplyNodesToolset(Toolset):
    """A Toolset with the ReplyNodes tools, for use with Haystack agents.

    The API key is a Secret (default: env var REPLYNODES_API_KEY) and is serialized by
    reference, never as the raw value.
    """

    def __init__(self, api_key: Secret | None = None, base_url: str = DEFAULT_BASE_URL) -> None:
        self.api_key = api_key
        self.base_url = base_url
        super().__init__(tools=_tools(api_key, base_url))

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": f"{type(self).__module__}.{type(self).__name__}",
            "data": {
                "api_key": self.api_key.to_dict() if self.api_key else None,
                "base_url": self.base_url,
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ReplyNodesToolset:
        from haystack.utils import deserialize_secrets_inplace

        inner = dict(data.get("data", {}))
        if inner.get("api_key"):
            deserialize_secrets_inplace(inner, keys=["api_key"])
        return cls(api_key=inner.get("api_key"), base_url=inner.get("base_url", DEFAULT_BASE_URL))


def get_replynodes_tools(
    api_key: Secret | None = None, base_url: str = DEFAULT_BASE_URL
) -> list[ComponentTool]:
    """Return the ReplyNodes tools as a plain list of Tool objects."""
    return _tools(api_key, base_url)
