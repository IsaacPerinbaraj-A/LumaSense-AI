/**
 * Tests for the recording upload transport.
 *
 * `apiUpload` is the one call in the app that does not go through `fetch`, and
 * the reason it exists — upload progress — is invisible to every other test. The
 * cases here are the ones a parent would feel: a request that forgot its token,
 * a progress bar that never moves, a file the server refused, and a cancel that
 * hangs instead of rejecting.
 *
 * The suite runs in Node, so there is no real `XMLHttpRequest`. The stub below is
 * deliberately dumb: it records what was asked of it and fires the handlers on
 * command, so a test drives the response rather than a server doing it.
 */
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { ApiError, apiUpload, setAccessToken, type UploadProgress } from './client';

/** A stand-in for `XMLHttpRequest` that a test can drive by hand. */
class StubXhr {
  /** The instance the code under test just created. */
  static last: StubXhr | null = null;

  readonly headers = new Map<string, string>();
  readonly upload: { onprogress: ((event: ProgressEvent) => void) | null } = { onprogress: null };

  method = '';
  url = '';
  responseType = '';
  responseText = '';
  status = 0;
  withCredentials = true;
  body: unknown = null;
  aborted = false;

  onload: (() => void) | null = null;
  onerror: (() => void) | null = null;
  ontimeout: (() => void) | null = null;
  onabort: (() => void) | null = null;

  constructor() {
    StubXhr.last = this;
  }

  open(method: string, url: string): void {
    this.method = method;
    this.url = url;
  }

  setRequestHeader(name: string, value: string): void {
    this.headers.set(name, value);
  }

  send(body: unknown): void {
    this.body = body;
  }

  abort(): void {
    this.aborted = true;
    this.onabort?.();
  }

  // --- test drivers ---

  /** Fire an upload progress event. */
  emitProgress(loaded: number, total: number, lengthComputable = true): void {
    this.upload.onprogress?.({ loaded, total, lengthComputable } as ProgressEvent);
  }

  /** Complete the request with a status and a raw body. */
  respond(status: number, body: string): void {
    this.status = status;
    this.responseText = body;
    this.onload?.();
  }
}

/** The instance created by the call under test, or a failure if there is none. */
function currentXhr(): StubXhr {
  const xhr = StubXhr.last;
  if (xhr === null) throw new Error('apiUpload did not create an XMLHttpRequest');
  return xhr;
}

const RECORDING = new Blob([new Uint8Array(2048)], { type: 'video/webm' });
const PATH = '/uploads/6f1c/content?duration_s=12.5&width=1920&height=1080&fps=30';

beforeEach(() => {
  StubXhr.last = null;
  // `getAccessToken` short-circuits when there is no `window`, so the token
  // would never be read and the header test would pass for the wrong reason.
  const store = new Map<string, string>();
  vi.stubGlobal('window', {
    sessionStorage: {
      getItem: (key: string) => store.get(key) ?? null,
      setItem: (key: string, value: string) => void store.set(key, value),
      removeItem: (key: string) => void store.delete(key),
    },
  });
  vi.stubGlobal('XMLHttpRequest', StubXhr);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('apiUpload request shaping', () => {
  it('sends the bearer token, the content type and the API-based URL', async () => {
    setAccessToken('token-abc');

    const promise = apiUpload<{ id: string }>(PATH, RECORDING, { contentType: 'video/webm' });
    const xhr = currentXhr();
    xhr.respond(200, JSON.stringify({ id: 'video-1' }));

    await expect(promise).resolves.toEqual({ id: 'video-1' });
    expect(xhr.headers.get('Authorization')).toBe('Bearer token-abc');
    expect(xhr.headers.get('Content-Type')).toBe('video/webm');
    expect(xhr.method).toBe('PUT');
    expect(xhr.url).toBe(`/api/v1${PATH}`);
    // The bytes go out as the blob itself; reading a 90 MB recording into a
    // string first is the failure mode this transport exists to avoid.
    expect(xhr.body).toBe(RECORDING);
    expect(xhr.withCredentials).toBe(false);
  });

  it('omits the Authorization header when there is no token', async () => {
    setAccessToken(null);

    const promise = apiUpload(PATH, RECORDING, { contentType: 'video/mp4' });
    const xhr = currentXhr();
    xhr.respond(204, '');

    await expect(promise).resolves.toBeUndefined();
    expect(xhr.headers.has('Authorization')).toBe(false);
  });
});

describe('apiUpload progress', () => {
  it('reports bytes sent as the upload advances', async () => {
    const seen: UploadProgress[] = [];
    const promise = apiUpload(PATH, RECORDING, {
      contentType: 'video/webm',
      onProgress: (progress) => seen.push(progress),
    });

    const xhr = currentXhr();
    xhr.emitProgress(512, 2048);
    xhr.emitProgress(2048, 2048);
    xhr.respond(200, '{}');
    await promise;

    expect(seen).toEqual([
      { loaded: 512, total: 2048 },
      { loaded: 2048, total: 2048 },
    ]);
  });

  it('falls back to the blob size when the browser cannot size the body', async () => {
    const seen: UploadProgress[] = [];
    const promise = apiUpload(PATH, RECORDING, {
      contentType: 'video/webm',
      onProgress: (progress) => seen.push(progress),
    });

    const xhr = currentXhr();
    // `total` is 0 on a non-computable event. Reporting it verbatim would peg
    // the bar at zero for the whole upload, which reads as a hung app.
    xhr.emitProgress(1024, 0, false);
    xhr.respond(200, '{}');
    await promise;

    expect(seen).toEqual([{ loaded: 1024, total: RECORDING.size }]);
  });
});

describe('apiUpload failures', () => {
  it('turns a 413 into an ApiError carrying the status and code', async () => {
    const promise = apiUpload(PATH, RECORDING, { contentType: 'video/webm' });
    currentXhr().respond(
      413,
      JSON.stringify({ detail: 'upload_too_large', code: 'upload_too_large' }),
    );

    const error = await promise.catch((reason: unknown) => reason);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(413);
    expect((error as ApiError).code).toBe('upload_too_large');
  });

  it('keeps the status when the failure body is not JSON', async () => {
    // nginx answers its own 413 with an HTML page, before the request ever
    // reaches FastAPI. The status is the only trustworthy part of that response.
    const promise = apiUpload(PATH, RECORDING, { contentType: 'video/webm' });
    currentXhr().respond(413, '<html><body>413 Request Entity Too Large</body></html>');

    const error = await promise.catch((reason: unknown) => reason);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(413);
    expect((error as ApiError).code).toBeUndefined();
  });
});

describe('apiUpload cancellation', () => {
  it('rejects when the signal aborts, and drops its listener', async () => {
    const controller = new AbortController();
    const removeListener = vi.spyOn(controller.signal, 'removeEventListener');

    const promise = apiUpload(PATH, RECORDING, {
      contentType: 'video/webm',
      signal: controller.signal,
    });
    controller.abort();

    const error = await promise.catch((reason: unknown) => reason);
    expect(currentXhr().aborted).toBe(true);
    expect(error).toBeInstanceOf(DOMException);
    expect((error as DOMException).name).toBe('AbortError');
    // A recording screen that starts several uploads against one signal would
    // otherwise accumulate a handler per attempt.
    expect(removeListener).toHaveBeenCalledWith('abort', expect.any(Function));
  });

  it('rejects immediately when the signal is already aborted', async () => {
    const controller = new AbortController();
    controller.abort();

    const promise = apiUpload(PATH, RECORDING, {
      contentType: 'video/webm',
      signal: controller.signal,
    });

    await expect(promise).rejects.toThrow();
    // No request was opened, so no bytes left the device.
    expect(StubXhr.last).toBeNull();
  });

  it('drops the abort listener once a successful upload settles', async () => {
    const controller = new AbortController();
    const removeListener = vi.spyOn(controller.signal, 'removeEventListener');

    const promise = apiUpload(PATH, RECORDING, {
      contentType: 'video/webm',
      signal: controller.signal,
    });
    currentXhr().respond(200, '{}');
    await promise;

    expect(removeListener).toHaveBeenCalledWith('abort', expect.any(Function));
  });
});
