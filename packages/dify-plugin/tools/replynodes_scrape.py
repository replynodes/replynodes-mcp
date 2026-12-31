from __future__ import annotations

from typing import Any

from dify_plugin import Tool

from tools.base import ReplyNodesToolMixin
from tools.client import clamp_int, request_json, validate_url


class ScrapeTool(ReplyNodesToolMixin, Tool):
    def run(self, api_key: str, params: dict[str, Any]) -> tuple[Any, str]:
        query = {
            "url": validate_url(params.get("url")),
            "include_selectors": (params.get("include_selectors") or "").strip() or None,
            "exclude_selectors": (params.get("exclude_selectors") or "").strip() or None,
            "max_chars": clamp_int(params.get("max_chars"), "max_chars", 1, 1048576),
        }
        body = request_json(api_key, "/v1/webcontext/scrape", query)
        data = body.get("data") or {}
        markdown = data.get("markdown") or "" if isinstance(data, dict) else ""
        title = data.get("title") if isinstance(data, dict) else None
        text = f"# {title}\n\n{markdown}" if title and markdown else markdown
        return body, text
