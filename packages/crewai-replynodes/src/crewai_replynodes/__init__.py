"""CrewAI tools for the ReplyNodes API."""

from importlib import metadata

from crewai_replynodes._client import ReplyNodesError
from crewai_replynodes.tools import (
    ReplyNodesBrandTool,
    ReplyNodesCompanySearchTool,
    ReplyNodesCrawlTool,
    ReplyNodesLogoTool,
    ReplyNodesScrapeTool,
    ReplyNodesSearchTool,
    get_replynodes_tools,
)

try:
    __version__ = metadata.version("crewai-replynodes")
except metadata.PackageNotFoundError:  # pragma: no cover
    __version__ = ""

__all__ = [
    "ReplyNodesBrandTool",
    "ReplyNodesCompanySearchTool",
    "ReplyNodesCrawlTool",
    "ReplyNodesError",
    "ReplyNodesLogoTool",
    "ReplyNodesScrapeTool",
    "ReplyNodesSearchTool",
    "__version__",
    "get_replynodes_tools",
]
