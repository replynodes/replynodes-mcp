from __future__ import annotations

from typing import Any

from dify_plugin import Tool

from tools.base import ReplyNodesToolMixin
from tools.client import ReplyNodesError, clamp_int, request_json


def format_results(body: dict[str, Any]) -> str:
    """Render WebSearchResponse: data -> WebSearchData{data[], pagination, meta}."""
    inner = body.get("data")
    records = inner.get("data") if isinstance(inner, dict) else None
    if not isinstance(records, list) or not records:
        return "No results."
    lines = []
    for i, rec in enumerate(records, 1):
        if not isinstance(rec, dict):
            continue
        title = rec.get("title") or rec.get("url") or "(untitled)"
        lines.append(f"{i}. [{title}]({rec.get('url', '')})")
        if rec.get("snippet"):
            lines.append(f"   {rec['snippet']}")
    return "\n".join(lines)


class SearchTool(ReplyNodesToolMixin, Tool):
    def run(self, api_key: str, params: dict[str, Any]) -> tuple[Any, str]:
        q = (params.get("query") or "").strip()
        if not q:
            raise ReplyNodesError("query is required.")
        language = (params.get("language") or "").strip() or None
        if language not in (None, "en-US", "en-GB"):
            raise ReplyNodesError("language must be en-US or en-GB.")
        time_range = (params.get("time_range") or "").strip() or None
        if time_range not in (None, "any", "week"):
            raise ReplyNodesError("time_range must be 'any' or 'week'.")
        query = {
            "q": q,
            "limit": clamp_int(params.get("limit"), "limit", 1, 50),
            "page": clamp_int(params.get("page"), "page", 1, 2),
            "language": language,
            "time_range": None if time_range == "any" else time_range,
        }
        body = request_json(api_key, "/v1/web/search", query)
        return body, format_results(body)
