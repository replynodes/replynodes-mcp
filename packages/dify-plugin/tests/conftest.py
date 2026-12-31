import json
from unittest.mock import MagicMock

import pytest
from dify_plugin.core.runtime import Session
from dify_plugin.entities.tool import ToolRuntime

KEY = "rn_test_SECRET_KEY_123"


def make_tool(cls, key=KEY):
    runtime = ToolRuntime(credentials={"replynodes_api_key": key}, user_id="u", session_id=None)
    return cls(runtime=runtime, session=MagicMock(spec=Session))


def fake_response(status=200, body=None):
    resp = MagicMock()
    resp.status_code = status
    if body is None:
        resp.json.side_effect = ValueError("no json")
    else:
        resp.json.return_value = body
    return resp


def run_tool(tool, params):
    """Return (json_payload, text) from a tool invocation."""
    data, text = None, None
    for msg in tool.invoke(params):
        if msg.type.value == "json":
            data = msg.message.json_object
        elif msg.type.value == "text":
            text = msg.message.text
    return data, text


@pytest.fixture
def get(monkeypatch):
    mock = MagicMock()
    monkeypatch.setattr("tools.client.requests.get", mock)
    return mock
