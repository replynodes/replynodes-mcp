# feat(tools-registry): add replynodes

Target repo: vercel/ai. File: `content/tools-registry/registry.ts`. Prepared per `contributing/add-new-tool-to-registry.md`. Not opened; waiting on approval and on the npm publish.

## Description

Adds ReplyNodes to the tools registry. `@replynodes/ai-sdk` exposes AI SDK `tool()` definitions for ReplyNodes:

- `scrape`: URL to Markdown (`/v1/webcontext/scrape`)
- `search`: web search (`/v1/web/search`)
- `crawl`: same-origin crawl (`/v1/webcontext/crawl`)
- `brand`: brand profile lookup (`/v1/brand/retrieve`)
- `logo`: logo kit lookup (`/v1/brand/logo`)

Auth is an API key in `REPLYNODES_API_KEY`. Built for `ai` 7.x (`inputSchema`, `isStepCount`), ESM and CJS, typed, MIT.

## Entry

Insert in the `tools` array (for example after `firecrawl`):

```ts
{
  slug: 'replynodes',
  name: 'ReplyNodes',
  description:
    'ReplyNodes tools for the AI SDK. Convert any URL to clean Markdown, search the web, crawl same-origin pages, and look up company brand profiles and logos.',
  packageName: '@replynodes/ai-sdk',
  tags: ['scraping', 'search', 'crawling', 'web', 'brand'],
  apiKeyEnvName: 'REPLYNODES_API_KEY',
  installCommand: {
    pnpm: 'pnpm add @replynodes/ai-sdk',
    npm: 'npm install @replynodes/ai-sdk',
    yarn: 'yarn add @replynodes/ai-sdk',
    bun: 'bun add @replynodes/ai-sdk',
  },
  codeExample: `import { generateText, isStepCount } from 'ai';
import { replynodesTools } from '@replynodes/ai-sdk';

const { text } = await generateText({
  model: 'openai/gpt-5-mini',
  prompt: 'Scrape https://replynodes.com and summarize what it does',
  tools: replynodesTools(),
  stopWhen: isStepCount(5),
});

console.log(text);`,
  docsUrl: 'https://docs.replynodes.com/docs/integrations/vercel-ai-sdk',
  apiKeyUrl: 'https://platform.replynodes.com/api-keys',
  websiteUrl: 'https://replynodes.com',
  npmUrl: 'https://www.npmjs.com/package/@replynodes/ai-sdk',
},
```

## Checklist (from the contributing guide)

- [ ] Package published to npm (`@replynodes/ai-sdk`), pending approval
- [ ] Integration tested against the current AI SDK with a live key (unit tests with mocked HTTP pass; live check pending a key)
- [ ] Docs page published at https://docs.replynodes.com/docs/integrations/vercel-ai-sdk
- [ ] `codeExample` is complete and uses current patterns (`isStepCount`)

## Commands

```bash
git checkout -b feat/add-tool-replynodes
git add content/tools-registry/registry.ts
git commit -m "feat(tools-registry): add replynodes"
```
