from typing import Any

from dify_plugin import ToolProvider
from dify_plugin.errors.tool import ToolProviderCredentialValidationError

from tools.client import DEFAULT_TIMEOUT, ReplyNodesError, request_json


class ReplyNodesProvider(ToolProvider):
    def _validate_credentials(self, credentials: dict[str, Any]) -> None:
        api_key = str(credentials.get("replynodes_api_key") or "").strip()
        if not api_key:
            raise ToolProviderCredentialValidationError("ReplyNodes API key is required.")
        try:
            # Status check for the presented key; does not consume quota.
            request_json(api_key, "/v1/agent/status", timeout=DEFAULT_TIMEOUT)
        except ReplyNodesError as exc:
            raise ToolProviderCredentialValidationError(str(exc)) from None
