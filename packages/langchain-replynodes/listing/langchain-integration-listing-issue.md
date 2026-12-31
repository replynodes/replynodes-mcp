# Draft: LangChain "Integration listing" issue (not filed)

Do not file until the package is published to PyPI, the docs page is live, and the maintainers have approved.

File with the form: https://github.com/langchain-ai/docs/issues/new?template=06-integration-submission.yml
Guide: https://docs.langchain.com/oss/python/contributing/publish-langchain

## Form fields

**Display or class name**
ReplyNodes

**Language**
Python

**Component type**
tools (also provides a `document_loaders` component: `ReplyNodesLoader`)

**PyPI package name**
langchain-replynodes

**npm package name**
(leave blank; no JS/TS package)

**Docs URL**
https://docs.replynodes.com/docs/integrations/langchain

**Source repository (owner/repo)**
replynodes/replynodes-mcp (package lives in `packages/langchain-replynodes`)

**Short provider description** (one factual sentence, max 160 characters)
Web data API for LangChain agents: URL to Markdown, web search, site crawl, and brand and logo lookup.

**Capability flags** (optional)
- Tools: `ReplyNodesScrapeTool`, `ReplyNodesSearchTool`, `ReplyNodesCrawlTool`, `ReplyNodesBrandTool`, `ReplyNodesLogoTool`; helper `get_replynodes_tools()`
- Document loader: `ReplyNodesLoader` (scrape and crawl modes)
- Sync and async supported
- Requires an API key (`REPLYNODES_API_KEY`)

**Confirmation that the package is already published**
Check only after `langchain-replynodes` is live on PyPI.

## Notes for maintainers

- LangChain prefers a standalone repository under the vendor org. This package currently sits in `replynodes/replynodes-mcp`; decide whether to move it to its own repo (for example `replynodes/langchain-replynodes`) before filing, and update the Source repository field and the `Repository` URL in `pyproject.toml`.
- Below 50k monthly downloads the listing is an external row linking to the Docs URL above.
- Publishing to PyPI and filing this issue both need approval.
