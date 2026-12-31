# ReplyNodes for Dify

A Dify tool plugin for the [ReplyNodes](https://replynodes.com) API. It adds five tools to Dify workflows, chatflows and agents:

| Tool | What it does | API endpoint |
| --- | --- | --- |
| **URL to Markdown** | Fetches a web page and returns clean Markdown, with title, metadata, links and images. | `GET /v1/webcontext/scrape` |
| **Web Search** | Searches the web and returns titles, snippets, URLs and domains. | `GET /v1/web/search` |
| **Crawl Site** | Crawls pages from a starting URL and returns each page as Markdown. | `GET /v1/webcontext/crawl` |
| **Brand Lookup** | Returns a brand's name, description, logos, colors, fonts, social links, favicon and og image, for a domain or URL. | `GET /v1/brand/retrieve` |
| **Logo Lookup** | Returns the primary logo URL, logo variants, favicon and og image for a bare domain. | `GET /v1/brand/logo` |

Each tool returns a JSON message with the full API response, plus a text message (Markdown or a short summary) that is convenient to feed into an LLM node.

## Setup

1. Create an API key at <https://platform.replynodes.com/api-keys>. A free key includes 500 credits.
2. In Dify, install the plugin (Marketplace, or **Plugins > Install from local package** with the `.difypkg` file).
3. Open the **ReplyNodes** tool provider, choose **Authorize**, and paste the key into **ReplyNodes API key**. Dify stores it as an encrypted credential and checks it with `GET /v1/agent/status` when you save.
4. Add any ReplyNodes tool to a workflow or agent.

## Credentials

| Credential | Type | Required |
| --- | --- | --- |
| `replynodes_api_key` | secret input | yes |

The key is sent to the API as `Authorization: Bearer <key>`. The plugin never writes the key to logs and removes it from any error text.

## Tools and parameters

**URL to Markdown**: `url` (required, http or https); optional `include_selectors`, `exclude_selectors` (CSS selectors) and `max_chars` (1 to 1048576).

**Web Search**: `query` (required); optional `limit` (1 to 50), `page` (1 or 2), `language` (`en-US` or `en-GB`) and `time_range` (`week`).

**Crawl Site**: `url` (required, http or https); optional `max_pages` (1 to 50) and `max_depth` (1 to 3).

**Brand Lookup**: exactly one of `domain` (bare domain such as `example.com`) or `url` (http or https).

**Logo Lookup**: `domain` (required, bare domain such as `example.com`; no scheme, path or port).

Inputs are validated before any request is sent. Every request has a timeout (30 seconds, 100 seconds for crawls). API errors are reported with the status code, the API error code and the `request_id`.

## Connection requirements

- Dify must be able to make outbound HTTPS requests to `api.replynodes.com`.
- A ReplyNodes API key with available credits. Requests over the rate limit or credit quota return HTTP 429.
- The plugin runs on the Python 3.12 plugin runtime and depends only on `dify_plugin` and `requests`.

## Security notes

URL to Markdown and Crawl Site ask the ReplyNodes service to fetch URLs that you or your workflow supply. The fetching happens on the ReplyNodes side, not inside your Dify deployment. Only `http` and `https` URLs are accepted by the plugin. See [PRIVACY.md](PRIVACY.md) for exactly what is sent.

## Development

```bash
cd packages/dify-plugin
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements-dev.txt
.venv/bin/python -m pytest
dify plugin package .   # needs the Dify plugin CLI
```

Tests mock all HTTP; no API key is needed.

## Contact and source

- Support: support@replynodes.com
- Source repository: <https://github.com/replynodes/replynodes-mcp/tree/master/packages/dify-plugin>
- Privacy: [PRIVACY.md](PRIVACY.md)
- License: MIT
