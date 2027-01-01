# crewai-replynodes

[CrewAI](https://crewai.com) tools for the [ReplyNodes](https://replynodes.com) API: URL to Markdown, web search, site crawl, company search by keyword, and brand and logo lookup.

Docs: https://docs.replynodes.com

## Installation

```bash
pip install -U crewai-replynodes
```

From a clone of this repository:

```bash
pip install ./packages/crewai-replynodes
```

Requires Python 3.10+ and `crewai>=1.6,<2`.

## Authentication

An API key is required. Create a free key (500 credits) at https://platform.replynodes.com/api-keys and set it in the environment:

```bash
export REPLYNODES_API_KEY="your-key"
```

The key is read when a tool runs, so it can be set after the tool is created. You can also pass it explicitly (`api_key=` for `get_replynodes_tools`, `replynodes_api_key=` for a tool class). It is held as a `SecretStr`, is sent only as an `Authorization: Bearer` header, and does not appear in `repr()`, `model_dump()` or error messages. Each tool lists `REPLYNODES_API_KEY` in `env_vars`.

## Tools

| Tool class | Tool name | Endpoint | Purpose |
| --- | --- | --- | --- |
| `ReplyNodesScrapeTool` | ReplyNodes page to Markdown | `GET /v1/webcontext/scrape` | Fetch one URL as Markdown (optional `include_selectors`, `exclude_selectors`, `max_chars`) |
| `ReplyNodesSearchTool` | ReplyNodes web search | `GET /v1/web/search` | Search the public web: title, snippet, URL, domain (optional `limit`, `page`, `language`, `time_range`) |
| `ReplyNodesCrawlTool` | ReplyNodes site crawl | `GET /v1/webcontext/crawl` | Crawl same-origin links from a URL (`max_pages` 1-50, `max_depth` 1-3) |
| `ReplyNodesCompanySearchTool` | ReplyNodes company search | `GET /v1/company/search` | Search companies by keyword, e.g. "carbon accounting" (optional `countries`, `employees_min`, `employees_max`) |
| `ReplyNodesBrandTool` | ReplyNodes brand lookup | `GET /v1/brand/retrieve` | Brand profile by `domain` or page `url` |
| `ReplyNodesLogoTool` | ReplyNodes logo lookup | `GET /v1/brand/logo` | Logo kit for a bare domain |

`get_replynodes_tools()` returns all six. Requests time out after 60 s (120 s for crawl); change it with `timeout=`.

## Usage

```python
from crewai import Agent, Crew, Task
from crewai_replynodes import get_replynodes_tools

researcher = Agent(
    role="Market researcher",
    goal="Find companies and read their sites",
    backstory="You research companies using web data.",
    tools=get_replynodes_tools(),
)

task = Task(
    description="Search companies by keyword 'carbon accounting' and summarize the first three.",
    expected_output="A short list with one line per company.",
    agent=researcher,
)

print(Crew(agents=[researcher], tasks=[task]).kickoff())
```

Use a single tool directly:

```python
from crewai_replynodes import ReplyNodesScrapeTool

print(ReplyNodesScrapeTool().run(url="https://n8n.io"))
```

## Errors

API and network errors raise `ReplyNodesError` with `status`, `code`, `request_id` and `message` attributes. A missing key raises `ReplyNodesError` naming `REPLYNODES_API_KEY`. CrewAI reports tool exceptions back to the agent.

## Development

```bash
cd packages/crewai-replynodes
uv sync
uv run pytest
uv build
```

Tests mock all HTTP traffic and need no API key.

## License

MIT. Homepage: https://replynodes.com
