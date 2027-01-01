"""Haystack integration for the ReplyNodes API."""

from importlib import metadata

from replynodes_haystack._client import ReplyNodesError
from replynodes_haystack.components import (
    ReplyNodesBrandFetcher,
    ReplyNodesCompanySearch,
    ReplyNodesCrawler,
    ReplyNodesFetcher,
    ReplyNodesLogoFetcher,
    ReplyNodesWebSearch,
)
from replynodes_haystack.tools import ReplyNodesToolset, get_replynodes_tools

try:
    __version__ = metadata.version("replynodes-haystack")
except metadata.PackageNotFoundError:  # pragma: no cover
    __version__ = ""

__all__ = [
    "ReplyNodesBrandFetcher",
    "ReplyNodesCompanySearch",
    "ReplyNodesCrawler",
    "ReplyNodesError",
    "ReplyNodesFetcher",
    "ReplyNodesLogoFetcher",
    "ReplyNodesToolset",
    "ReplyNodesWebSearch",
    "__version__",
    "get_replynodes_tools",
]
