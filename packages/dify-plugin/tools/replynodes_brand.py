from __future__ import annotations

from typing import Any

from dify_plugin import Tool

from tools.base import ReplyNodesToolMixin
from tools.client import ReplyNodesError, request_json, validate_domain, validate_url


class BrandTool(ReplyNodesToolMixin, Tool):
    def run(self, api_key: str, params: dict[str, Any]) -> tuple[Any, str]:
        domain = (params.get("domain") or "").strip()
        url = (params.get("url") or "").strip()
        if bool(domain) == bool(url):
            raise ReplyNodesError("Provide exactly one of domain or url.")
        query = {"domain": validate_domain(domain)} if domain else {"url": validate_url(url)}
        body = request_json(api_key, "/v1/brand/retrieve", query)
        data = body.get("data") if isinstance(body.get("data"), dict) else {}
        lines = []
        if data.get("name"):
            lines.append(f"**{data['name']}**")
        if data.get("description"):
            lines.append(str(data["description"]))
        return body, "\n\n".join(lines)
