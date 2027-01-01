# replynodes-haystack

[Haystack](https://haystack.deepset.ai) 2.x components for the [ReplyNodes](https://replynodes.com) API: URL to Markdown, web search, site crawl, company search by keyword, and brand and logo lookup.

Docs: https://docs.replynodes.com

## Installation

```bash
pip install -U replynodes-haystack
```

From a clone of this repository:

```bash
pip install ./packages/haystack-replynodes
```

Requires Python 3.10+ and `haystack-ai>=2.14,<4` (tested on 2.14, 2.15, 2.24 and 3.6). `docstring-parser` is declared as a dependency because `haystack-ai` only pulls it in from 2.15, and tool creation (`ComponentTool`) needs it.

## Authentication

An API key is required. Create a free key (500 credits) at https://platform.replynodes.com/api-keys and set it in the environment:

```bash
export REPLYNODES_API_KEY="your-key"
```

Every component takes `api_key: Secret`, which defaults to `Secret.from_env_var("REPLYNODES_API_KEY", strict=False)`. Because `strict=False`, constructing a component without the variable set does not raise; the key is resolved when the component runs, and a missing key raises a `ReplyNodesError` naming `REPLYNODES_API_KEY`. Pass `Secret.from_env_var("NAME")` or `Secret.from_token(...)` to override. It is sent only as an `Authorization: Bearer` header. `to_dict()` stores the `Secret` (the environment variable name), never the key itself, and the key does not appear in `repr()` or error messages. Secrets created with `Secret.from_token(...)` cannot be serialized, which is standard Haystack behavior.

## Components

| Component | Inputs | Outputs | Endpoint |
| --- | --- | --- | --- |
| `ReplyNodesFetcher` | `urls: list[str]` | `documents` (Markdown; meta `url`, `title`, ...) | `GET /v1/webcontext/scrape` |
| `ReplyNodesWebSearch` | `query`, optional `limit` | `documents` (content = snippet; meta `title`, `url`, `domain`, `rank`), `links` | `GET /v1/web/search` |
| `ReplyNodesCrawler` | `url`, optional `max_pages` (1-50), `max_depth` (1-3) | `documents` (one per page) | `GET /v1/webcontext/crawl` |
| `ReplyNodesCompanySearch` | `query`, optional `countries`, `employees_min`, `employees_max` | `companies: list[dict]` | `GET /v1/company/search` |
| `ReplyNodesBrandFetcher` | `domain` or `url` | `brand: dict` | `GET /v1/brand/retrieve` |
| `ReplyNodesLogoFetcher` | `domain` | `logo: dict` | `GET /v1/brand/logo` |

Company search finds companies by keyword, for example `"carbon accounting"`. Each result has fields such as `name`, `domain`, `description`, `industries`, `headquarters`, `employees` and `funding`.

All components implement `run()` and `run_async()`.

## Pipeline example

```python
from haystack import Pipeline
from replynodes_haystack import ReplyNodesCompanySearch, ReplyNodesFetcher

pipe = Pipeline()
pipe.add_component("fetcher", ReplyNodesFetcher())
pipe.add_component("companies", ReplyNodesCompanySearch())

result = pipe.run(
    {
        "fetcher": {"urls": ["https://n8n.io"]},
        "companies": {"query": "carbon accounting"},
    }
)
print(result["fetcher"]["documents"][0].content)
print(result["companies"]["companies"][0])
```

A runnable version is in [`examples/pipeline_example.py`](examples/pipeline_example.py).

`ReplyNodesFetcher(raise_on_failure=False)` logs and skips URLs that fail instead of raising. It also accepts `include_selectors`, `exclude_selectors` and `max_chars`.

## Agents

`ReplyNodesToolset` wraps the components as tools (`replynodes_scrape`, `replynodes_web_search`, `replynodes_crawl`, `replynodes_company_search`, `replynodes_brand`, `replynodes_logo`) for Haystack's `Agent` or `ToolInvoker`. `get_replynodes_tools()` returns the same tools as a plain list.

```python
from haystack.components.agents import Agent
from haystack.components.generators.chat import OpenAIChatGenerator  # any chat generator
from haystack.dataclasses import ChatMessage
from replynodes_haystack import ReplyNodesToolset

agent = Agent(chat_generator=OpenAIChatGenerator(), tools=ReplyNodesToolset())
reply = agent.run(messages=[ChatMessage.from_user("Summarize https://n8n.io")])
print(reply["last_message"].text)
```

## Serialization

Components and toolsets round-trip through `to_dict()` / `from_dict()`, and pipelines containing them round-trip through `Pipeline.dumps()` / `Pipeline.loads()`. Haystack 3.x only loads classes from allow-listed modules, so on 3.x pass this package to `allowed_modules`. Haystack 2.x has no such parameter (`loads` raises `TypeError` if you pass it) and needs nothing extra.

```python
# Haystack 3.x
Pipeline.loads(yaml_text, allowed_modules=["replynodes_haystack"])

# Haystack 2.x
Pipeline.loads(yaml_text)
```

## Errors

API and network errors raise `ReplyNodesError` with `status`, `code`, `request_id` and `message` attributes. A missing key raises `ReplyNodesError` naming `REPLYNODES_API_KEY`.

## Development

```bash
cd packages/haystack-replynodes
uv sync
uv run pytest
uv build
```

Tests mock all HTTP traffic and need no API key.

## License

MIT. Homepage: https://replynodes.com
