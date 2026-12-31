// Prepared entry for vercel/ai: content/tools-registry/registry.ts
// Add this object to the `tools` array. Do not publish or open the PR until approved.

export const replynodesRegistryEntry = {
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
};
