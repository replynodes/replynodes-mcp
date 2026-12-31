"""LangChain standard unit tests for the tools."""

from __future__ import annotations

from langchain_tests.unit_tests import ToolsUnitTests

from langchain_replynodes import ReplyNodesScrapeTool, ReplyNodesSearchTool


class TestScrapeToolStandard(ToolsUnitTests):
    @property
    def tool_constructor(self):
        return ReplyNodesScrapeTool

    @property
    def tool_constructor_params(self) -> dict:
        return {"replynodes_api_key": "rn_test"}

    @property
    def tool_invoke_params_example(self) -> dict:
        return {"url": "https://example.com"}


class TestSearchToolStandard(ToolsUnitTests):
    @property
    def tool_constructor(self):
        return ReplyNodesSearchTool

    @property
    def tool_constructor_params(self) -> dict:
        return {"replynodes_api_key": "rn_test"}

    @property
    def tool_invoke_params_example(self) -> dict:
        return {"query": "langchain"}
