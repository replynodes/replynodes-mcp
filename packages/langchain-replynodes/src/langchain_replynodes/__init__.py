"""LangChain integration for the ReplyNodes API."""

from importlib import metadata

from langchain_replynodes._client import ReplyNodesError
from langchain_replynodes.document_loaders import ReplyNodesLoader
from langchain_replynodes.tools import (
    ReplyNodesBrandTool,
    ReplyNodesCrawlTool,
    ReplyNodesLogoTool,
    ReplyNodesScrapeTool,
    ReplyNodesSearchTool,
    get_replynodes_tools,
)

try:
    __version__ = metadata.version(__package__ or "langchain-replynodes")
except metadata.PackageNotFoundError:  # pragma: no cover
    __version__ = ""

__all__ = [
    "ReplyNodesBrandTool",
    "ReplyNodesCrawlTool",
    "ReplyNodesError",
    "ReplyNodesLoader",
    "ReplyNodesLogoTool",
    "ReplyNodesScrapeTool",
    "ReplyNodesSearchTool",
    "__version__",
    "get_replynodes_tools",
]
