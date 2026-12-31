"""Check the tools work inside langchain.agents.create_agent (offline, fake model)."""

from __future__ import annotations

import respx
from langchain.agents import create_agent
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, ToolMessage

from langchain_replynodes import get_replynodes_tools

from .test_tools import BASE, SCRAPE, ok


class _ToolCallingFake(GenericFakeChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


@respx.mock
def test_agent_calls_tool():
    route = respx.get(f"{BASE}/v1/webcontext/scrape").mock(return_value=ok(SCRAPE))
    model = _ToolCallingFake(
        messages=iter(
            [
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "replynodes_scrape",
                            "args": {"url": "https://example.com"},
                            "id": "c1",
                        }
                    ],
                ),
                AIMessage(content="done"),
            ]
        )
    )
    agent = create_agent(model, get_replynodes_tools("rn_test"))
    result = agent.invoke({"messages": [("user", "read example.com")]})
    tool_msgs = [m for m in result["messages"] if isinstance(m, ToolMessage)]
    assert "Hello world" in tool_msgs[0].content
    assert route.calls.last.request.headers["authorization"] == "Bearer rn_test"
    assert result["messages"][-1].content == "done"
