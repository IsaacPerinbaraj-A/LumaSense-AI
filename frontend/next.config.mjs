import { fileURLToPath } from 'node:url';

import createNextIntlPlugin from 'next-intl/plugin';

/**
 * LumaSense AI - Next.js configuration.
 *
 * Security posture is deliberate, not default. See docs/SECURITY_NOTES.md.
 */

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,

  // Trace the minimal server into .next/standalone so the container copies a
  // runtime rather than a node_modules tree. Without this the web image carries
  // the whole dependency graph, including everything only the build needed.
  output: 'standalone',

  // Fail the build on a type error rather than shipping one. Linting is run
  // separately by the repo-wide flat ESLint config; `next lint` was removed in
  // Next 16 and configuring it here is no longer supported.
  typescript: { ignoreBuildErrors: false },

  // The repository root, so Next traces files from shared/ correctly.
  // Top-level since Next 15. `fileURLToPath` rather than `URL.pathname`: on
  // Windows the latter yields "/C:/..." which Turbopack cannot canonicalize.
  outputFileTracingRoot: fileURLToPath(new URL('../', import.meta.url)),

  images: {
    // No remote image hosts at all. Participant media is never rendered through
    // next/image - it is served as signed, expiring video URLs.
    remotePatterns: [],
    dangerouslyAllowSVG: false,
  },

  // Never leak the framework version to an unauthenticated probe.
  poweredByHeader: false,

  async headers() {
    return [
      {
        source: '/:path*',
        headers: [
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'X-Frame-Options', value: 'DENY' },
          { key: 'Referrer-Policy', value: 'no-referrer' },
          { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=()' },
        ],
      },
      {
        // The recorder, and only the recorder. `camera=()` is an EMPTY
        // allowlist — it denies the page's own origin, so `getUserMedia`
        // rejects before a permission prompt is ever shown. These headers were
        // written when the web app was staff-only and had no reason to touch a
        // camera; the parent recorder arrived later and nothing revisited them,
        // so the feature could not work in any browser.
        //
        // Granted per-path rather than by relaxing the rule above: no other
        // page in this application has any business opening a camera, and a
        // recording of a child is the most sensitive thing the system handles.
        source: '/record/:path*',
        headers: [
          { key: 'Permissions-Policy', value: 'camera=(self), microphone=(self), geolocation=()' },
        ],
      },
    ];
  },
};

// next-intl resolves messages on the server from the generated catalogues.
const withNextIntl = createNextIntlPlugin('./src/i18n/request.ts');

export default withNextIntl(nextConfig);
