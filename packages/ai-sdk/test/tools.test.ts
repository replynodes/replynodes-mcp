import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
  replynodesTools,
  scrapeTool,
  searchTool,
  crawlTool,
  brandTool,
  logoTool,
  ReplyNodesError,
} from '../src/index';

const KEY = 'rn_test_secret_key_123';
const ctx = { toolCallId: 't1', messages: [] } as never;

function mockFetch(body: unknown, init: { status?: number; headers?: Record<string, string> } = {}) {
  return vi.fn(async (_url: URL | string, _init?: RequestInit) =>
    new Response(JSON.stringify(body), {
      status: init.status ?? 200,
      headers: { 'content-type': 'application/json', ...init.headers },
    }),
  );
}

function called(fn: ReturnType<typeof mockFetch>) {
  const [url, init] = fn.mock.calls[0]!;
  const u = new URL(String(url));
  return { u, init: init!, headers: init!.headers as Record<string, string> };
}

const run = (t: { execute?: (...a: never[]) => unknown }, input: unknown) =>
  (t.execute as (i: unknown, c: unknown) => Promise<unknown>)(input, ctx);

describe('replynodesTools', () => {
  const saved = process.env.REPLYNODES_API_KEY;
  beforeEach(() => {
    delete process.env.REPLYNODES_API_KEY;
  });
  afterEach(() => {
    if (saved === undefined) delete process.env.REPLYNODES_API_KEY;
    else process.env.REPLYNODES_API_KEY = saved;
  });

  it('exposes the five tools with descriptions and schemas', () => {
    const tools = replynodesTools({ apiKey: KEY });
    expect(Object.keys(tools)).toEqual(['scrape', 'search', 'crawl', 'brand', 'logo']);
    for (const t of Object.values(tools)) {
      expect(t.description).toBeTruthy();
      expect(t.inputSchema).toBeDefined();
    }
  });

  it('scrape: URL, params, auth header, success mapping', async () => {
    const data = { url: 'https://example.com', title: 'Ex', markdown: '# Hi', links: [], images: [] };
    const f = mockFetch({ data, meta: { request_id: 'r1' } });
    const t = replynodesTools({ apiKey: KEY, fetch: f as never }).scrape;
    const out = await run(t, {
      url: 'https://example.com',
      includeSelectors: 'article',
      excludeSelectors: 'nav',
      maxChars: 500,
    });
    const { u, headers, init } = called(f);
    expect(u.origin + u.pathname).toBe('https://api.replynodes.com/v1/webcontext/scrape');
    expect(Object.fromEntries(u.searchParams)).toEqual({
      url: 'https://example.com',
      include_selectors: 'article',
      exclude_selectors: 'nav',
      max_chars: '500',
    });
    expect(headers.Authorization).toBe(`Bearer ${KEY}`);
    expect(init.method).toBe('GET');
    expect(out).toEqual(data);
  });

  it('search: maps query/limit/page/language/time_range and results', async () => {
    const results = [{ title: 'A', url: 'https://a.com', snippet: 's', domain: 'a.com' }];
    const f = mockFetch({ data: results, pagination: { page: 1 }, meta: {} });
    const t = replynodesTools({ apiKey: KEY, fetch: f as never }).search;
    const out = await run(t, { query: 'ai sdk', limit: 5, page: 2, language: 'en-GB', timeRange: 'week' });
    const { u, headers } = called(f);
    expect(u.pathname).toBe('/v1/web/search');
    expect(Object.fromEntries(u.searchParams)).toEqual({
      q: 'ai sdk',
      limit: '5',
      page: '2',
      language: 'en-GB',
      time_range: 'week',
    });
    expect(headers.Authorization).toBe(`Bearer ${KEY}`);
    expect(out).toEqual({ results, pagination: { page: 1 } });
  });

  it('search: accepts the nested data.data shape from the OpenAPI spec', async () => {
    const results = [{ title: 'A', url: 'https://a.com' }];
    const f = mockFetch({ data: { data: results, pagination: { page: 1 } }, meta: {} });
    const out = await run(replynodesTools({ apiKey: KEY, fetch: f as never }).search, { query: 'x' });
    expect(out).toEqual({ results, pagination: { page: 1 } });
  });

  it('search: encodes special characters in the query', async () => {
    const f = mockFetch({ data: [], meta: {} });
    await run(replynodesTools({ apiKey: KEY, fetch: f as never }).search, { query: 'a&b=c d+é#x' });
    expect(called(f).u.searchParams.get('q')).toBe('a&b=c d+é#x');
    expect(String(f.mock.calls[0]![0])).not.toContain('a&b=c');
  });

  it('crawl: maps max_pages/max_depth', async () => {
    const data = { pages: [{ url: 'https://e.com', depth: 0, title: 'E', markdown: 'x' }] };
    const f = mockFetch({ data, meta: {} });
    const t = replynodesTools({ apiKey: KEY, fetch: f as never }).crawl;
    const out = await run(t, { url: 'https://e.com', maxPages: 3, maxDepth: 2 });
    const { u, headers } = called(f);
    expect(u.pathname).toBe('/v1/webcontext/crawl');
    expect(Object.fromEntries(u.searchParams)).toEqual({ url: 'https://e.com', max_pages: '3', max_depth: '2' });
    expect(headers.Authorization).toBe(`Bearer ${KEY}`);
    expect(out).toEqual(data);
  });

  it('brand: by domain and by url', async () => {
    const data = { name: 'Stripe', logos: [] };
    const f = mockFetch({ data, meta: {} });
    const t = replynodesTools({ apiKey: KEY, fetch: f as never }).brand;
    expect(await run(t, { domain: 'stripe.com' })).toEqual(data);
    const c = called(f);
    expect(c.u.pathname).toBe('/v1/brand/retrieve');
    expect(Object.fromEntries(c.u.searchParams)).toEqual({ domain: 'stripe.com' });
    expect(c.headers.Authorization).toBe(`Bearer ${KEY}`);

    const f2 = mockFetch({ data, meta: {} });
    await run(replynodesTools({ apiKey: KEY, fetch: f2 as never }).brand, { url: 'https://stripe.com/about' });
    expect(Object.fromEntries(called(f2).u.searchParams)).toEqual({ url: 'https://stripe.com/about' });
  });

  it('brand: schema requires exactly one of domain or url', () => {
    const schema = (replynodesTools({ apiKey: KEY }).brand.inputSchema as any);
    const parse = (v: unknown) => schema.safeParse(v).success;
    expect(parse({})).toBe(false);
    expect(parse({ domain: 'a.com', url: 'https://a.com' })).toBe(false);
    expect(parse({ domain: 'a.com' })).toBe(true);
  });

  it('logo: calls /v1/brand/logo with domain', async () => {
    const data = { primary: 'https://cdn/logo.png', variants: [] };
    const f = mockFetch({ data, meta: {} });
    const t = replynodesTools({ apiKey: KEY, fetch: f as never }).logo;
    const out = await run(t, { domain: 'stripe.com' });
    const { u, headers } = called(f);
    expect(u.pathname).toBe('/v1/brand/logo');
    expect(Object.fromEntries(u.searchParams)).toEqual({ domain: 'stripe.com' });
    expect(headers.Authorization).toBe(`Bearer ${KEY}`);
    expect(out).toEqual(data);
  });

  it('validates inputs with zod', () => {
    const tools = replynodesTools({ apiKey: KEY });
    const ok = (t: { inputSchema: unknown }, v: unknown) => (t.inputSchema as any).safeParse(v).success;
    expect(ok(tools.scrape, { url: 'not a url' })).toBe(false);
    expect(ok(tools.search, { query: 'x', limit: 99 })).toBe(false);
    expect(ok(tools.search, { query: 'x', language: 'fr-FR' })).toBe(false);
    expect(ok(tools.crawl, { url: 'https://a.com', maxDepth: 9 })).toBe(false);
    expect(ok(tools.logo, {})).toBe(false);
    expect(ok(tools.logo, { domain: 'https://stripe.com/x' })).toBe(false);
    expect(ok(tools.logo, { domain: 'stripe.com' })).toBe(true);
  });

  it('reads the key from REPLYNODES_API_KEY at execution time', async () => {
    const f = mockFetch({ data: {}, meta: {} });
    const t = replynodesTools({ fetch: f as never }).logo; // constructing without a key must not throw
    process.env.REPLYNODES_API_KEY = 'rn_env_key';
    await run(t, { domain: 'a.com' });
    expect(called(f).headers.Authorization).toBe('Bearer rn_env_key');
  });

  it('supports a custom baseUrl', async () => {
    const f = mockFetch({ data: {}, meta: {} });
    await run(replynodesTools({ apiKey: KEY, baseUrl: 'https://staging.example.com/', fetch: f as never }).logo, {
      domain: 'a.com',
    });
    expect(called(f).u.origin).toBe('https://staging.example.com');
  });

  it('throws a clear error when the key is missing, without calling fetch', async () => {
    const f = mockFetch({ data: {} });
    const tools = replynodesTools({ fetch: f as never });
    for (const [name, input] of [
      ['scrape', { url: 'https://a.com' }],
      ['search', { query: 'x' }],
      ['crawl', { url: 'https://a.com' }],
      ['brand', { domain: 'a.com' }],
      ['logo', { domain: 'a.com' }],
    ] as const) {
      await expect(run((tools as any)[name], input)).rejects.toThrow(/REPLYNODES_API_KEY/);
    }
    expect(f).not.toHaveBeenCalled();
  });

  it('maps API errors with status, code, request id and never leaks the key', async () => {
    const f = mockFetch(
      { error: { code: 'rate_limited', message: `Too many requests for ${KEY}`, request_id: 'req_9' } },
      { status: 429 },
    );
    const t = replynodesTools({ apiKey: KEY, fetch: f as never }).search;
    const err = (await run(t, { query: 'x' }).catch((e: unknown) => e)) as ReplyNodesError;
    expect(err).toBeInstanceOf(ReplyNodesError);
    expect(err.status).toBe(429);
    expect(err.code).toBe('rate_limited');
    expect(err.requestId).toBe('req_9');
    expect(err.message).toContain('429');
    expect(err.message).toContain('rate_limited');
    expect(err.message).not.toContain(KEY);
  });

  it('handles non-JSON error bodies', async () => {
    const f = vi.fn(async () => new Response('<html>bad gateway</html>', { status: 502, statusText: 'Bad Gateway' }));
    const err = (await run(replynodesTools({ apiKey: KEY, fetch: f as never }).crawl, {
      url: 'https://a.com',
    }).catch((e: unknown) => e)) as ReplyNodesError;
    expect(err.status).toBe(502);
    expect(err.message).toContain('502');
  });

  it('times out and does not leak the key', async () => {
    const f = vi.fn(
      (_u: unknown, init?: RequestInit) =>
        new Promise<Response>((_res, rej) => {
          init!.signal!.addEventListener('abort', () => rej(new DOMException('aborted', 'AbortError')));
        }),
    );
    const t = replynodesTools({ apiKey: KEY, fetch: f as never, timeoutMs: 20 }).scrape;
    const err = (await run(t, { url: 'https://a.com' }).catch((e: unknown) => e)) as ReplyNodesError;
    expect(err).toBeInstanceOf(ReplyNodesError);
    expect(err.message).toMatch(/timed out after 20ms/);
    expect(err.message).not.toContain(KEY);
  });

  it('individual factories work standalone', async () => {
    const f = mockFetch({ data: [], meta: {} });
    const opts = { apiKey: KEY, fetch: f as never };
    expect(scrapeTool(opts).description).toBeTruthy();
    expect(crawlTool(opts).description).toBeTruthy();
    expect(brandTool(opts).description).toBeTruthy();
    expect(logoTool(opts).description).toBeTruthy();
    expect(await run(searchTool(opts), { query: 'x' })).toEqual({ results: [], pagination: undefined });
  });
});
