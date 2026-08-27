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

/** How far an upload has got, in bytes. */
export interface UploadProgress {
  loaded: number;
  total: number;
}

interface UploadOptions {
  /** `PUT` for the direct upload route; `POST` is here for a future endpoint. */
  method?: 'POST' | 'PUT' | undefined;
  /** The recording's container type. The API rejects anything else with 415. */
  contentType: string;
  onProgress?: ((progress: UploadProgress) => void) | undefined;
  signal?: AbortSignal | undefined;
}

/**
 * The rejection value `fetch` would produce for this abort.
 *
 * `fetch` rejects with the signal's own reason, so mirroring it keeps `apiUpload`
 * indistinguishable from `apiRequest` to a caller inspecting the error.
 */
function abortRejection(signal: AbortSignal | undefined): Error {
  const reason: unknown = signal?.reason;
  if (reason instanceof Error) return reason;
  // A signal aborted with no reason, or with a value that is not an Error.
  // `fetch` still rejects with an AbortError-shaped exception, and a caller
  // that has to handle two shapes will handle one of them wrongly.
  return new DOMException('The upload was aborted.', 'AbortError');
}

/**
 * Upload a recording's bytes, reporting progress as they go.
 *
 * `XMLHttpRequest` rather than `fetch`, for one reason: `fetch` has no upload
 * progress event. A parent on a clinic's mobile connection sending 90 MB with no
 * visible progress will conclude the app has hung, cancel, and record the
 * activity again — so the transport has to be the one that can report.
 *
 * Everything else is deliberately identical to {@link apiRequest}: the same
 * base URL, the same bearer token, the same {@link ApiError} on a non-2xx, and
 * `undefined` for a 204. A caller must not be able to tell which of the two it
 * used.
 *
 * @param path Path below {@link API_BASE_URL}, query string included.
 * @param blob The recording. Sent as-is; it is never read into a string.
 * @param options Content type, progress callback and abort signal.
 * @throws {ApiError} when the response is not 2xx.
 */
export function apiUpload<T>(path: string, blob: Blob, options: UploadOptions): Promise<T> {
  const { method = 'PUT', contentType, onProgress, signal } = options;

  return new Promise<T>((resolve, reject) => {
    if (signal?.aborted === true) {
      reject(abortRejection(signal));
      return;
    }

    const xhr = new XMLHttpRequest();

    const onSignalAbort = (): void => {
      xhr.abort();
    };

    // Without this the listener outlives the upload, and a long-lived recording
    // screen that starts and finishes several uploads accumulates one handler
    // per attempt on a signal it never drops.
    const releaseSignal = (): void => {
      signal?.removeEventListener('abort', onSignalAbort);
    };

    xhr.open(method, `${API_BASE_URL}${path}`, true);
    xhr.responseType = 'text';
    xhr.setRequestHeader('Accept', 'application/json');
    xhr.setRequestHeader('Content-Type', contentType);
    const token = getAccessToken();
    if (token !== null) {
      xhr.setRequestHeader('Authorization', `Bearer ${token}`);
    }
    // Left at its default `false`, which is XHR's equivalent of `fetch`'s
    // `credentials: 'same-origin'`: cookies never travel cross-origin.
    xhr.withCredentials = false;

    if (onProgress !== undefined) {
      xhr.upload.onprogress = (event: ProgressEvent): void => {
        // `lengthComputable` is false when the browser cannot size the request
        // body. The blob's own size is the honest total in that case; without it
        // the bar would sit at zero for the whole upload.
        onProgress({
          loaded: event.loaded,
          total: event.lengthComputable ? event.total : blob.size,
        });
      };
    }

    xhr.onload = (): void => {
      releaseSignal();

      const text = xhr.responseText;
      let payload: unknown = null;
      let malformed = false;
      if (text.length > 0) {
        try {
          payload = JSON.parse(text);
        } catch {
          // A throw inside an XHR event handler escapes the promise rather than
          // rejecting it, so a body that is not JSON has to be turned into a
          // rejection by hand. nginx's own 413 page is exactly this case, which
          // is why the status is read before the body is trusted.
          malformed = true;
        }
      }

      if (xhr.status < 200 || xhr.status >= 300) {
        const error = (payload ?? {}) as Partial<ApiErrorBody>;
        reject(
          new ApiError(
            xhr.status,
            error.detail ?? `Request failed with status ${String(xhr.status)}`,
            error.code ?? undefined,
          ),
        );
        return;
      }

      if (xhr.status === 204) {
        resolve(undefined as T);
        return;
      }
      if (malformed) {
        reject(new ApiError(xhr.status, `Malformed response body from ${path}`));
        return;
      }
      resolve(payload as T);
    };

    xhr.onerror = (): void => {
      releaseSignal();
      // Status 0: the request never produced a response, so there is no HTTP
      // status to report and no envelope to read a code out of.
      reject(new ApiError(0, `Upload to ${path} failed before a response arrived.`));
    };

    xhr.ontimeout = (): void => {
      releaseSignal();
      reject(new ApiError(0, `Upload to ${path} timed out.`));
    };

    xhr.onabort = (): void => {
      releaseSignal();
      reject(abortRejection(signal));
    };

    signal?.addEventListener('abort', onSignalAbort);
    xhr.send(blob);
  });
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
