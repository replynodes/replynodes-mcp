from __future__ import annotations

from typing import Any

from dify_plugin import Tool

from tools.base import ReplyNodesToolMixin
from tools.client import request_json, validate_domain


class LogoTool(ReplyNodesToolMixin, Tool):
    def run(self, api_key: str, params: dict[str, Any]) -> tuple[Any, str]:
        domain = validate_domain(params.get("domain"))
        body = request_json(api_key, "/v1/brand/logo", {"domain": domain})
        data = body.get("data") if isinstance(body.get("data"), dict) else {}
        brand = data.get("brand") if isinstance(data.get("brand"), dict) else {}
        primary = brand.get("logo_url")
        text = f"Logo for {domain}: {primary}" if isinstance(primary, str) and primary else ""
        return body, text
