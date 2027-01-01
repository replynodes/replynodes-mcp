# llama-index-tools-replynodes

[LlamaIndex](https://www.llamaindex.ai) tool spec for the [ReplyNodes](https://replynodes.com) API: URL to Markdown, web search, site crawl, company search by keyword, and brand and logo lookup.

Docs: https://docs.replynodes.com

## Installation

```bash
pip install -U llama-index-tools-replynodes
```

From a clone of this repository:

```bash
pip install ./packages/llama-index-tools-replynodes
```

Requires Python 3.10+ and `llama-index-core>=0.12,<0.15`.

## Authentication

An API key is required. Create a free key (500 credits) at https://platform.replynodes.com/api-keys and set it in the environment:

```bash
export REPLYNODES_API_KEY="your-key"
```

The key is read when a tool runs. You can also pass it explicitly: `ReplyNodesToolSpec(api_key="...")`. It is sent only as an `Authorization: Bearer` header and does not appear in `repr()`, pickled state or error messages.

## Tools

`ReplyNodesToolSpec` exposes six functions, each with a sync and an async version:

| Function | Async | Endpoint | Returns |
| --- | --- | --- | --- |
| `scrape(url, max_chars=None)` | `ascrape` | `GET /v1/webcontext/scrape` | `list[Document]` (Markdown; metadata `url`, `title`) |
| `web_search(query, limit=None)` | `aweb_search` | `GET /v1/web/search` | `list[Document]` (snippet; metadata `title`, `url`, `domain`, `rank`) |
| `crawl(url, max_pages=None, max_depth=None)` | `acrawl` | `GET /v1/webcontext/crawl` | `list[Document]` (one per page; `max_pages` 1-50, `max_depth` 1-3) |
| `company_search(query, countries=None, employees_min=None, employees_max=None)` | `acompany_search` | `GET /v1/company/search` | `list[dict]` |
| `brand(domain=None, url=None)` | `abrand` | `GET /v1/brand/retrieve` | `dict` |
| `logo(domain)` | `alogo` | `GET /v1/brand/logo` | `dict` |

Company search finds companies by keyword, for example `"carbon accounting"`. Results include `name`, `domain`, `description`, `industries`, `headquarters`, `employees` and `funding`.

## Usage

```python
from llama_index.tools.replynodes import ReplyNodesToolSpec

spec = ReplyNodesToolSpec()

docs = spec.scrape("https://n8n.io")
print(docs[0].text)

companies = spec.company_search("carbon accounting", countries="US", employees_min=10)
print(companies[0]["name"])
```

With an agent:

```python
from llama_index.core.agent.workflow import FunctionAgent
from llama_index.llms.openai import OpenAI  # any LlamaIndex LLM
from llama_index.tools.replynodes import ReplyNodesToolSpec

agent = FunctionAgent(
    tools=ReplyNodesToolSpec().to_tool_list(),
    llm=OpenAI(model="gpt-4o-mini"),
    system_prompt="Use the ReplyNodes tools to read web pages and look up companies.",
)

print(await agent.run("Find companies for 'carbon accounting' and summarize the first two."))
```

## Errors

API and network errors raise `ReplyNodesError` with `status`, `code`, `request_id` and `message` attributes. A missing key raises `ReplyNodesError` naming `REPLYNODES_API_KEY`.

## Development

```bash
cd packages/llama-index-tools-replynodes
uv sync
uv run pytest
uv build
```

Tests mock all HTTP traffic and need no API key.

## License

MIT. Homepage: https://replynodes.com
