export const DEFAULT_BASE_URL = 'https://api.replynodes.com';
export const DEFAULT_TIMEOUT_MS = 60_000;

export interface ReplyNodesOptions {
  /** API key. Defaults to `process.env.REPLYNODES_API_KEY`. */
  apiKey?: string;
  /** API base URL. Defaults to `https://api.replynodes.com`. */
  baseUrl?: string;
  /** Custom fetch implementation (useful for tests or proxies). Defaults to global `fetch`. */
  fetch?: typeof fetch;
  /** Per-request timeout in milliseconds. Defaults to 60000. */
  timeoutMs?: number;
}

/** Error thrown for failed ReplyNodes API calls. Never contains the API key. */
export class ReplyNodesError extends Error {
  readonly status: number | undefined;
  readonly code: string | undefined;
  readonly requestId: string | undefined;

  constructor(
    message: string,
    details: { status?: number; code?: string; requestId?: string } = {},
  ) {
    super(message);
    this.name = 'ReplyNodesError';
    this.status = details.status;
    this.code = details.code;
    this.requestId = details.requestId;
  }
}

export type QueryParams = Record<string, string | number | boolean | undefined>;

export interface ReplyNodesResponse<T = unknown> {
  data: T;
  meta?: Record<string, unknown>;
}

export type ReplyNodesRequest = <T = unknown>(
  path: string,
  params: QueryParams,
  signal?: AbortSignal,
) => Promise<ReplyNodesResponse<T>>;

function redact(text: string, key: string): string {
  return key ? text.split(key).join('[redacted]') : text;
}

/** Creates a small GET client. The API key is resolved lazily, when a request is made. */
export function createRequest(options: ReplyNodesOptions = {}): ReplyNodesRequest {
  const baseUrl = (options.baseUrl ?? DEFAULT_BASE_URL).replace(/\/+$/, '');
  const timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;

  return async <T>(path: string, params: QueryParams, signal?: AbortSignal) => {
    const apiKey = options.apiKey ?? process.env.REPLYNODES_API_KEY;
    if (!apiKey) {
      throw new ReplyNodesError(
        'ReplyNodes API key is missing. Set the REPLYNODES_API_KEY environment variable or pass `apiKey` to replynodesTools(). Create a key at https://platform.replynodes.com/api-keys',
      );
    }

    const url = new URL(baseUrl + path);
    for (const [name, value] of Object.entries(params)) {
      if (value !== undefined) url.searchParams.set(name, String(value));
    }

    const timeoutSignal = AbortSignal.timeout(timeoutMs);
    const combined = signal ? AbortSignal.any([signal, timeoutSignal]) : timeoutSignal;
    const doFetch = options.fetch ?? globalThis.fetch;

    let response: Response;
    try {
      response = await doFetch(url, {
        method: 'GET',
        headers: {
          Authorization: `Bearer ${apiKey}`,
          Accept: 'application/json',
          'User-Agent': '@replynodes/ai-sdk',
        },
        signal: combined,
      });
    } catch (err) {
      if (timeoutSignal.aborted) {
        throw new ReplyNodesError(`ReplyNodes request to ${path} timed out after ${timeoutMs}ms`);
      }
      if (signal?.aborted) throw err;
      const reason = err instanceof Error ? err.message : String(err);
      throw new ReplyNodesError(`ReplyNodes request to ${path} failed: ${redact(reason, apiKey)}`);
    }

    let text: string;
    try {
      text = await response.text();
    } catch (err) {
      if (timeoutSignal.aborted) {
        throw new ReplyNodesError(`ReplyNodes request to ${path} timed out after ${timeoutMs}ms`);
      }
      if (signal?.aborted) throw err;
      const reason = err instanceof Error ? err.message : String(err);
      throw new ReplyNodesError(`ReplyNodes request to ${path} failed: ${redact(reason, apiKey)}`);
    }
    let body: unknown;
    try {
      body = text ? JSON.parse(text) : undefined;
    } catch {
      body = undefined;
    }

    if (!response.ok) {
      const err = (body as { error?: { code?: string; message?: string; request_id?: string } } | undefined)
        ?.error;
      const code = err?.code;
      const requestId = err?.request_id ?? response.headers.get('x-request-id') ?? undefined;
      const message = redact(err?.message ?? response.statusText ?? 'Request failed', apiKey);
      throw new ReplyNodesError(
        `ReplyNodes API error ${response.status}${code ? ` (${code})` : ''} on ${path}: ${message}${
          requestId ? ` [request_id: ${requestId}]` : ''
        }`,
        { status: response.status, code, requestId },
      );
    }

    if (!body || typeof body !== 'object' || !('data' in body)) {
      throw new ReplyNodesError(`ReplyNodes returned an unexpected response from ${path}`, {
        status: response.status,
      });
    }
    return body as ReplyNodesResponse<T>;
  };
}
