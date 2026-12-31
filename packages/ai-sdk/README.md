# @replynodes/ai-sdk

[ReplyNodes](https://replynodes.com) tools for the [Vercel AI SDK](https://ai-sdk.dev). Give a model the ability to turn URLs into Markdown, search the web, crawl a site, and look up a company's brand and logo.

Docs: https://docs.replynodes.com/docs/integrations/vercel-ai-sdk

## Install

```bash
npm install @replynodes/ai-sdk ai zod
```

Requires Node.js 22 or newer, `ai` 7.x, and `zod` `^3.25.76 || ^4.1.8`.

## Authentication

Create an API key at https://platform.replynodes.com/api-keys (a free key includes 500 credits) and set it as an environment variable:

```bash
export REPLYNODES_API_KEY=rn_...
```

You can also pass the key explicitly with `replynodesTools({ apiKey })`. The key is resolved when a tool runs; if it is missing, the tool throws an error that says how to set it. The key is never included in error messages.

## Usage

```ts
import { generateText, isStepCount } from 'ai';
import { replynodesTools } from '@replynodes/ai-sdk';

const { text } = await generateText({
  model: 'openai/gpt-5-mini',
  prompt: 'Read https://example.com and summarize what it says.',
  tools: replynodesTools(),
  stopWhen: isStepCount(5),
});

console.log(text);
```

Pick only the tools you need:

```ts
import { generateText, isStepCount } from 'ai';
import { scrapeTool, searchTool } from '@replynodes/ai-sdk';

const result = await generateText({
  model: 'openai/gpt-5-mini',
  prompt: 'Find recent news about the AI SDK and summarize the top result.',
  tools: { search: searchTool(), scrape: scrapeTool() },
  stopWhen: isStepCount(5),
});
```

## Tools

| Tool key | Factory | Endpoint | What it does |
| --- | --- | --- | --- |
| `scrape` | `scrapeTool()` | `GET /v1/webcontext/scrape` | URL to Markdown, with title, metadata, links and images. Options: `includeSelectors`, `excludeSelectors`, `maxChars`. |
| `search` | `searchTool()` | `GET /v1/web/search` | Web search. Options: `limit` (1-50), `page` (1-2), `language` (`en-US`, `en-GB`), `timeRange` (`week`). |
| `crawl` | `crawlTool()` | `GET /v1/webcontext/crawl` | Crawl same-origin links from a URL. Options: `maxPages` (1-50), `maxDepth` (1-3). |
| `brand` | `brandTool()` | `GET /v1/brand/retrieve` | Brand profile by `domain` or page `url`: name, description, logos, colors, fonts, social links. |
| `logo` | `logoTool()` | `GET /v1/brand/logo` | Logo kit for a `domain`: primary logo, variants, favicon, og_image. |

Every request is sent to `https://api.replynodes.com` with `Authorization: Bearer <REPLYNODES_API_KEY>`.

## Options

`replynodesTools(options)` and each individual factory accept:

| Option | Default | Description |
| --- | --- | --- |
| `apiKey` | `process.env.REPLYNODES_API_KEY` | ReplyNodes API key. |
| `baseUrl` | `https://api.replynodes.com` | API base URL. |
| `fetch` | global `fetch` | Custom fetch implementation. |
| `timeoutMs` | `60000` | Per-request timeout. |

## Errors

Failed API calls throw `ReplyNodesError` with `status`, `code` and `requestId`, for example `ReplyNodes API error 429 (rate_limited) on /v1/web/search: ... [request_id: ...]`.

## Types

The package ships TypeScript types: `ReplyNodesOptions`, `ReplyNodesTools`, `ReplyNodesError`, the input schemas (`scrapeInputSchema`, ...) and their inferred types (`ScrapeInput`, ...). It publishes both ESM and CommonJS builds.

## Development

```bash
npm install
npm run typecheck
npm test
npm run build
```

## License

MIT
