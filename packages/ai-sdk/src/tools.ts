import { tool } from 'ai';
import { z } from 'zod';
import { createRequest, type ReplyNodesOptions, type ReplyNodesRequest } from './client';

export const scrapeInputSchema = z.object({
  url: z.string().url().describe('Absolute URL of the page to fetch, e.g. https://example.com/post'),
  includeSelectors: z
    .string()
    .optional()
    .describe('Comma-separated CSS selectors to keep, e.g. "article,.content"'),
  excludeSelectors: z
    .string()
    .optional()
    .describe('Comma-separated CSS selectors to drop, e.g. "nav,.sidebar,footer"'),
  maxChars: z
    .number()
    .int()
    .min(1)
    .max(1_048_576)
    .optional()
    .describe('Maximum characters of Markdown to return (1-1048576)'),
});

export const searchInputSchema = z.object({
  query: z.string().min(1).max(512).describe('Search query'),
  limit: z.number().int().min(1).max(50).optional().describe('Number of results (1-50)'),
  page: z.number().int().min(1).max(2).optional().describe('Result page (1 or 2)'),
  language: z.enum(['en-US', 'en-GB']).optional().describe('Result language'),
  timeRange: z.enum(['week']).optional().describe('Restrict results to the past week'),
});

export const crawlInputSchema = z.object({
  url: z.string().url().describe('Start URL. Only same-origin links are followed'),
  maxPages: z.number().int().min(1).max(50).optional().describe('Maximum pages to crawl (1-50)'),
  maxDepth: z.number().int().min(1).max(3).optional().describe('Maximum link depth (1-3)'),
});

export const brandInputSchema = z
  .object({
    domain: z.string().min(1).optional().describe('Company domain, e.g. stripe.com'),
    url: z.string().url().optional().describe('A specific page URL to extract brand details from'),
  })
  .refine((v) => Boolean(v.domain) !== Boolean(v.url), {
    message: 'Provide exactly one of "domain" or "url"',
  });

export const logoInputSchema = z.object({
  domain: z
    .string()
    .min(1)
    .regex(/^[^\s/:?#@]+$/, 'Use a bare domain such as stripe.com (no scheme, port, path, or spaces)')
    .describe('Bare company domain, e.g. stripe.com (no scheme, port, or path)'),
});

export type ScrapeInput = z.infer<typeof scrapeInputSchema>;
export type SearchInput = z.infer<typeof searchInputSchema>;
export type CrawlInput = z.infer<typeof crawlInputSchema>;
export type BrandInput = z.infer<typeof brandInputSchema>;
export type LogoInput = z.infer<typeof logoInputSchema>;

/** Any JSON object returned in the `data` field of a ReplyNodes response. */
export type ReplyNodesData = Record<string, unknown>;
export interface SearchResult {
  title?: string;
  snippet?: string;
  url?: string;
  domain?: string;
  [key: string]: unknown;
}
export interface SearchOutput {
  results: SearchResult[];
  pagination?: unknown;
}

export const scrapeDescription =
  'Fetch a web page and return its main content as clean Markdown, plus title, metadata, links and images.';
export const searchDescription =
  'Search the public web (English). Returns results with title, snippet, URL and domain.';
export const crawlDescription =
  'Crawl same-origin links starting from a URL and return each page as Markdown.';
export const brandDescription =
  'Look up a company brand profile by domain or page URL: name, description, logos, colors, fonts, social links, favicon and og_image.';
export const logoDescription =
  'Get the logo kit for a company domain: primary logo URL, logo variants, favicon and og_image.';

export function createScrapeTool(request: ReplyNodesRequest) {
  return tool({
    description: scrapeDescription,
    inputSchema: scrapeInputSchema,
    execute: async (input, { abortSignal }): Promise<ReplyNodesData> => {
      const res = await request<ReplyNodesData>(
        '/v1/webcontext/scrape',
        {
          url: input.url,
          include_selectors: input.includeSelectors,
          exclude_selectors: input.excludeSelectors,
          max_chars: input.maxChars,
        },
        abortSignal,
      );
      return res.data;
    },
  });
}

export function createSearchTool(request: ReplyNodesRequest) {
  return tool({
    description: searchDescription,
    inputSchema: searchInputSchema,
    execute: async (input, { abortSignal }): Promise<SearchOutput> => {
      const res = await request<SearchResult[] | { data?: SearchResult[]; pagination?: unknown }>(
        '/v1/web/search',
        {
          q: input.query,
          limit: input.limit,
          page: input.page,
          language: input.language,
          time_range: input.timeRange,
        },
        abortSignal,
      );
      // The API returns results as `data` (array). The OpenAPI spec also describes a nested
      // `{ data: { data, pagination } }` shape, so accept both.
      const nested = Array.isArray(res.data) ? undefined : res.data;
      const results = Array.isArray(res.data) ? res.data : (nested?.data ?? []);
      return {
        results: Array.isArray(results) ? results : [],
        pagination: (res as { pagination?: unknown }).pagination ?? nested?.pagination,
      };
    },
  });
}

export function createCrawlTool(request: ReplyNodesRequest) {
  return tool({
    description: crawlDescription,
    inputSchema: crawlInputSchema,
    execute: async (input, { abortSignal }): Promise<ReplyNodesData> => {
      const res = await request<ReplyNodesData>(
        '/v1/webcontext/crawl',
        { url: input.url, max_pages: input.maxPages, max_depth: input.maxDepth },
        abortSignal,
      );
      return res.data;
    },
  });
}

export function createBrandTool(request: ReplyNodesRequest) {
  return tool({
    description: brandDescription,
    inputSchema: brandInputSchema,
    execute: async (input, { abortSignal }): Promise<ReplyNodesData> => {
      const res = await request<ReplyNodesData>(
        '/v1/brand/retrieve',
        { domain: input.domain, url: input.url },
        abortSignal,
      );
      return res.data;
    },
  });
}

export function createLogoTool(request: ReplyNodesRequest) {
  return tool({
    description: logoDescription,
    inputSchema: logoInputSchema,
    execute: async (input, { abortSignal }): Promise<ReplyNodesData> => {
      const res = await request<ReplyNodesData>(
        '/v1/brand/logo',
        { domain: input.domain },
        abortSignal,
      );
      return res.data;
    },
  });
}

/** Individual tool factories. Each takes the same options as `replynodesTools`. */
export const scrapeTool = (options?: ReplyNodesOptions) => createScrapeTool(createRequest(options));
export const searchTool = (options?: ReplyNodesOptions) => createSearchTool(createRequest(options));
export const crawlTool = (options?: ReplyNodesOptions) => createCrawlTool(createRequest(options));
export const brandTool = (options?: ReplyNodesOptions) => createBrandTool(createRequest(options));
export const logoTool = (options?: ReplyNodesOptions) => createLogoTool(createRequest(options));

/**
 * All ReplyNodes tools, keyed by name, ready for `generateText({ tools })`.
 * The API key is read from `options.apiKey` or `REPLYNODES_API_KEY` when a tool executes.
 */
export function replynodesTools(options: ReplyNodesOptions = {}) {
  const request = createRequest(options);
  return {
    scrape: createScrapeTool(request),
    search: createSearchTool(request),
    crawl: createCrawlTool(request),
    brand: createBrandTool(request),
    logo: createLogoTool(request),
  };
}

export type ReplyNodesTools = ReturnType<typeof replynodesTools>;
