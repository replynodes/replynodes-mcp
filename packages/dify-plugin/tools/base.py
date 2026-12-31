from __future__ import annotations

from collections.abc import Generator
from typing import Any

from dify_plugin.entities.tool import ToolInvokeMessage

from tools.client import ReplyNodesError


class ReplyNodesToolMixin:
    """Mixin: reads the credential, runs `run`, emits JSON plus text.

    Deliberately not a Tool subclass: Dify's loader rejects tool modules that
    expose more than one Tool subclass, imported names included.
    """

    def _api_key(self) -> str:
        return str((self.runtime.credentials or {}).get("replynodes_api_key", "") or "")

    def run(self, api_key: str, params: dict[str, Any]) -> tuple[Any, str]:
        raise NotImplementedError

    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        try:
            data, text = self.run(self._api_key(), tool_parameters)
        except ReplyNodesError as exc:
            raise ValueError(str(exc)) from None
        yield self.create_json_message(data if isinstance(data, dict) else {"data": data})
        if text:
            yield self.create_text_message(text)
