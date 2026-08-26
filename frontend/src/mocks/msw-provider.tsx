'use client';

/**
 * Starts the MSW worker before anything queries the API.
 *
 * Loaded through `next/dynamic` with `ssr: false`, and excluded from the server
 * bundle by a webpack alias in `next.config.mjs`: `msw/browser` declares
 * `"node": null` in its exports map, so webpack errors rather than tree-shaking
 * it if it is reachable from the server build at all.
 *
 * **Fails open.** MSW needs a Service Worker, and some browsers refuse to
 * register one — a sandboxed webview, a hardened profile, or a page served
 * somewhere the browser does not treat as a secure context. A developer tool
 * that cannot start must not blank the whole application: the app renders
 * anyway, with a banner saying what happened, so the shell, the layout and the
 * i18n are all still reviewable and the cause is on screen rather than in the
 * console.
 */
import { useEffect, useState } from 'react';

type Status = 'starting' | 'ready' | 'unavailable';

export default function MswProvider({
  children,
}: {
  children: React.ReactNode;
}): React.JSX.Element {
  const [status, setStatus] = useState<Status>('starting');
  const [reason, setReason] = useState<string>('');

  useEffect(() => {
    let cancelled = false;

    async function start(): Promise<void> {
      try {
        const { worker } = await import('./browser');
        await worker.start({
          // An unhandled request is a gap in the fixtures, not something to pass
          // silently to a backend that does not exist.
          onUnhandledRequest: 'warn',
          quiet: true,
        });
        if (!cancelled) setStatus('ready');
      } catch (error) {
        if (cancelled) return;
        setReason(error instanceof Error ? error.message : String(error));
        setStatus('unavailable');
      }
    }

    void start();
    return () => {
      cancelled = true;
    };
  }, []);

  if (status === 'starting') {
    return (
      <div
        className="flex min-h-screen items-center justify-center bg-background"
        role="status"
        aria-live="polite"
      >
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-muted border-t-primary" />
        <span className="sr-only">Loading</span>
      </div>
    );
  }

  return (
    <>
      {status === 'unavailable' && <MockUnavailableBanner reason={reason} />}
      {children}
    </>
  );
}

/**
 * Shown when the mock API could not start.
 *
 * Intentionally in English only and outside the message catalogue: this is a
 * developer-facing diagnostic that never reaches a clinician, and adding it to
 * the clinical catalogue would put a build message in front of the translators.
 */
function MockUnavailableBanner({ reason }: { reason: string }): React.JSX.Element {
  return (
    <div
      className="sticky top-0 z-50 border-b border-amber-300 bg-amber-50 px-4 py-2 text-sm text-amber-900"
      role="alert"
    >
      <p className="font-medium">
        Mock API unavailable — this browser refused to register a Service Worker.
      </p>
      <p className="text-xs">
        The interface still renders, but every request will fail. Open the app in a normal browser
        window at <code>http://localhost:3000</code>. ({reason})
      </p>
    </div>
  );
}
