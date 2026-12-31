from __future__ import annotations

from typing import Any

from dify_plugin import Tool

from tools.base import ReplyNodesToolMixin
from tools.client import CRAWL_TIMEOUT, clamp_int, request_json, validate_url


class CrawlTool(ReplyNodesToolMixin, Tool):
    def run(self, api_key: str, params: dict[str, Any]) -> tuple[Any, str]:
        query = {
            "url": validate_url(params.get("url")),
            "max_pages": clamp_int(params.get("max_pages"), "max_pages", 1, 50),
            "max_depth": clamp_int(params.get("max_depth"), "max_depth", 1, 3),
        }
        body = request_json(api_key, "/v1/webcontext/crawl", query, timeout=CRAWL_TIMEOUT)
        data = body.get("data")
        pages = data.get("pages") if isinstance(data, dict) else None
        parts = []
        for page in pages or []:
            if not isinstance(page, dict):
                continue
            heading = page.get("title") or page.get("url") or "(untitled)"
            body_text = page.get("markdown") or ""
            if page.get("error"):
                body_text = f"(page error: {page['error']})\n\n{body_text}".rstrip()
            parts.append(f"## {heading}\n\n<{page.get('url', '')}>\n\n{body_text}")
        return body, "\n\n---\n\n".join(parts) if parts else "No pages returned."
