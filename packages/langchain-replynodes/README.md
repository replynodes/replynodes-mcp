# langchain-replynodes

LangChain tools and a document loader for the [ReplyNodes](https://replynodes.com) API: URL to Markdown, web search, site crawl, and brand and logo lookup.

Docs: https://docs.replynodes.com/docs/integrations/langchain

> **Status:** `langchain-replynodes` 0.1.0 has not been published to PyPI yet. Until it is, install from source (see below).

## Installation

Once published:

```bash
pip install -U langchain-replynodes
```

From a clone of this repository:

```bash
pip install ./packages/langchain-replynodes
```

Requires Python 3.10+ and `langchain-core>=1,<2`. Agent examples below also need `langchain` (Python 3.11+) and a chat model package of your choice.

## Authentication

Every tool requires a ReplyNodes API key. Create one at https://platform.replynodes.com/api-keys (a free key includes 500 credits), then set it in the environment:

```bash
export REPLYNODES_API_KEY="your-key"
```

The key is read when a tool runs, so it can be set after the tool is created. You can also pass it explicitly (`api_key=` for `get_replynodes_tools` and the loader, `replynodes_api_key=` for a tool class). The key is held as a `SecretStr`, is sent only as an `Authorization: Bearer` header, and is not included in `repr()` output or error messages. If no key is found, the tool reports an error that names `REPLYNODES_API_KEY`.

## Tools

| Tool class | Tool name | Endpoint | Purpose |
| --- | --- | --- | --- |
| `ReplyNodesScrapeTool` | `replynodes_scrape` | `GET /v1/webcontext/scrape` | Fetch one URL as clean Markdown (optional `include_selectors`, `exclude_selectors`, `max_chars`) |
| `ReplyNodesSearchTool` | `replynodes_web_search` | `GET /v1/web/search` | Search the public web (English): title, snippet, URL, domain (optional `limit`, `page`, `language`, `time_range`) |
| `ReplyNodesCrawlTool` | `replynodes_crawl` | `GET /v1/webcontext/crawl` | Crawl same-origin links from a URL (optional `max_pages` 1-50, `max_depth` 1-3) |
| `ReplyNodesBrandTool` | `replynodes_brand` | `GET /v1/brand/retrieve` | Brand profile by `domain` or page `url`: name, description, logos, colors, fonts, social links |
| `ReplyNodesLogoTool` | `replynodes_logo` | `GET /v1/brand/logo` | Logo kit for a bare domain: primary logo, variants, favicon, og_image |

`get_replynodes_tools()` returns all five. Every tool supports sync (`invoke`) and async (`ainvoke`) calls. Requests have a timeout (60 s by default, 120 s for crawl); change it with `timeout=`.

### Use the tools directly

```python
from langchain_replynodes import ReplyNodesScrapeTool

scrape = ReplyNodesScrapeTool()
print(scrape.invoke({"url": "https://example.com"}))
```

### Use the tools in an agent

```python
from langchain.agents import create_agent
from langchain_replynodes import get_replynodes_tools

agent = create_agent(
    model="anthropic:claude-sonnet-5-5",  # any chat model supported by LangChain
    tools=get_replynodes_tools(),
    system_prompt="Use the ReplyNodes tools to look up web pages, search results and brand assets.",
)

result = agent.invoke(
    {
        "messages": [
            {
                "role": "user",
                "content": "Find the stripe.com logo and summarize https://stripe.com/about",
            }
        ]
    }
)
print(result["messages"][-1].content)
```

Install a model provider package (for example `langchain-anthropic`) and set its API key for the model you choose.

### Errors

API errors are raised as `ReplyNodesError` (a `langchain_core.tools.ToolException`) with `status`, `code`, `request_id` and `message` attributes. The tools set `handle_tool_error=True`, so inside an agent the error text is returned to the model instead of stopping the run. Set `handle_tool_error=False` on a tool to raise instead.

## Document loader

`ReplyNodesLoader` returns `langchain_core.documents.Document` objects with Markdown content.

```python
from langchain_replynodes import ReplyNodesLoader

# One document per URL
docs = ReplyNodesLoader(["https://example.com", "https://example.org"]).load()

# Crawl a site: one document per page
docs = ReplyNodesLoader("https://docs.example.com", mode="crawl", max_pages=10, max_depth=2).load()

print(docs[0].page_content[:200])
print(docs[0].metadata)  # source, title, description, site_name, request_id, ...
```

`lazy_load()` and `alazy_load()` are available for streaming. Pages that fail during a crawl are skipped.

## Development

```bash
cd packages/langchain-replynodes
uv sync
uv run pytest
uv build
```

Tests mock all HTTP traffic and need no API key.

## License

MIT
