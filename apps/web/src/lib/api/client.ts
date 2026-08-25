/**
 * The typed HTTP client.
 *
 * One place that knows how to talk to `/api/v1`, so MSW has a single seam to
 * intercept and the real backend a single contract to satisfy. Nothing else in
 * the app calls `fetch`.
 *
 * In mock mode the requests are identical — MSW intercepts them at the network
 * layer rather than the app stubbing them out. That matters: the code path
 * exercised on this laptop is the same one that will run against FastAPI, so a
 * bug in request shaping shows up now rather than in P8→P3 integration.
 */
import type { ApiErrorBody } from './types';

/** Base URL for the API. Empty in mock mode, where MSW serves relative paths. */
export const API_BASE_URL =
  process.env['NEXT_PUBLIC_API_MODE'] === 'real'
    ? (process.env['NEXT_PUBLIC_API_BASE_URL'] ?? 'http://localhost:8000/api/v1')
    : '/api/v1';

/** Whether the app is running against MSW fixtures rather than a real backend. */
export const IS_MOCK_MODE = process.env['NEXT_PUBLIC_API_MODE'] !== 'real';

/** Where the access token is held in the browser for the session. */
const ACCESS_TOKEN_KEY = 'lumasense.access_token';

/** An API call that did not return 2xx. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string | undefined;

  constructor(status: number, detail: string, code?: string) {
    super(detail);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }

  /** Whether the caller should be sent back to the login page. */
  get isUnauthenticated(): boolean {
    return this.status === 401;
  }

  /** Whether the account is authenticated but not permitted (build spec 2.12). */
  get isForbidden(): boolean {
    return this.status === 403;
  }
}

/** Read the stored access token, if any. */
export function getAccessToken(): string | null {
  if (typeof window === 'undefined') return null;
  return window.sessionStorage.getItem(ACCESS_TOKEN_KEY);
}

/**
 * Store the access token.
 *
 * `sessionStorage`, not `localStorage`: the token dies with the tab. A shared
 * clinical workstation is a realistic deployment, and a token that outlives the
 * browser session on one is a hazard.
 */
export function setAccessToken(token: string | null): void {
  if (typeof window === 'undefined') return;
  if (token === null) {
    window.sessionStorage.removeItem(ACCESS_TOKEN_KEY);
  } else {
    window.sessionStorage.setItem(ACCESS_TOKEN_KEY, token);
  }
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  body?: unknown;
  signal?: AbortSignal;
  /** Skip the Authorization header. Only the login endpoint sets this. */
  anonymous?: boolean;
}

/**
 * Perform one API request.
 *
 * @throws {ApiError} when the response is not 2xx.
 */
export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, signal, anonymous = false } = options;

  const headers: Record<string, string> = { Accept: 'application/json' };
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
  }
  if (!anonymous) {
    const token = getAccessToken();
    if (token !== null) {
      headers['Authorization'] = `Bearer ${token}`;
    }
  }

  // Built conditionally rather than with `undefined` values: `exactOptionalPropertyTypes`
  // distinguishes "absent" from "present and undefined", and `fetch` means the former.
  const init: RequestInit = {
    method,
    headers,
    signal: signal ?? null,
    // The API is same-origin behind nginx in deployment; never send credentials
    // cross-origin, where they would be exposed to a third party.
    credentials: 'same-origin',
  };
  if (body !== undefined) {
    init.body = JSON.stringify(body);
  }

  const response = await fetch(`${API_BASE_URL}${path}`, init);

  if (response.status === 204) {
    return undefined as T;
  }

  const text = await response.text();
  const payload: unknown = text.length > 0 ? JSON.parse(text) : null;

  if (!response.ok) {
    // The body of a failed response is not guaranteed to match the envelope.
    const error = (payload ?? {}) as Partial<ApiErrorBody>;
    throw new ApiError(
      response.status,
      error.detail ?? `Request failed with status ${String(response.status)}`,
      // The API sends null rather than omitting the field; ApiError takes an
      // optional, so collapse the two absences into one.
      error.code ?? undefined,
    );
  }

  return payload as T;
}

/** Build a query string from defined values only. */
export function queryString(params: Record<string, string | number | boolean | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') {
      search.set(key, String(value));
    }
  }
  const rendered = search.toString();
  return rendered.length > 0 ? `?${rendered}` : '';
}
