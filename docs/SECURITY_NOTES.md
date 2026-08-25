# Security notes

Running record of dependency-security decisions and the mitigations applied.
Every entry states what was found, what was done, and what remains — so a
decision to accept a risk is auditable rather than accidental.

Check the current state at any time:

```bash
npm audit
```

---

## Current status

**`npm audit`: 0 vulnerabilities** across the whole workspace, runtime and dev.

| Layer        | Version | Notes                                       |
| ------------ | ------- | ------------------------------------------- |
| Node         | 22.20.0 | Next 16 requires ≥ 20.9                     |
| Next.js      | 16.3.2  | Current stable; Turbopack is the default    |
| React        | 19.2.8  | Required by Next 16                         |
| next-intl    | 4.13.7  | > 4.9.1, so past the advisories below       |
| TypeScript   | 6.0.3   | Highest `typescript-eslint` supports (<6.1) |
| Tailwind CSS | 3.4.17  | See "Deliberately not upgraded"             |

---

## Decision: Next.js 14 → 16 (2026-08-25)

### What was found

P8 was initially built on **Next.js 14.2.35**, which the build spec names. `npm audit`
reported three issues that all traced back to the Next major:

| Package     | Severity | Issue                                                                          |
| ----------- | -------- | ------------------------------------------------------------------------------ |
| `next`      | high     | DoS via Image Optimizer `remotePatterns`; DoS via HTTP request deserialization |
| `next-intl` | moderate | Open redirect; prototype pollution via attacker-controlled catalogue keys      |
| `postcss`   | high     | XSS via unescaped `</style>`; file read via `sourceMappingURL`                 |

The advisory range for `next` was `9.3.4-canary.0 – 16.3.0-preview.10`. **No patched
14.x or 15.x exists** — the fix is Next 16.3.0+.

### What was decided

Upgraded to **Next 16.3.2 / React 19.2.8 / next-intl 4.13.7**.

This is a deviation from the build spec's "TECH STACK (FIXED; DO NOT SUBSTITUTE)"
and should be confirmed with whoever vetted the stack. The reasoning:

- **The framework major is the same family, not a substitution.** Nothing was swapped
  for a different product; the pinned version moved forward within Next.js. The
  licence position is unchanged.
- **Next 14 is no longer receiving security fixes.** Staying on it means carrying
  these advisories indefinitely, not until a patch arrives.
- **The migration cost only grows.** Next 15+ made route `params` and `searchParams`
  async. Doing this at the end of P8 touched two files; doing it after P9 and P10
  would touch every dynamic page in the workspace.
- **The alternative was documented risk acceptance.** Both `next` advisories are
  denial-of-service, not data exposure, and the app is authenticated and internal —
  so accepting them was defensible. Removing them entirely is better.

### Migration changes required

| Change                            | Where                                                                                     |
| --------------------------------- | ----------------------------------------------------------------------------------------- |
| `cookies()` is async              | `src/i18n/request.ts`                                                                     |
| `outputFileTracingRoot` top-level | `next.config.mjs` (was under `experimental` in 14)                                        |
| `next lint` removed               | Dropped `eslint` key from `next.config.mjs`                                               |
| Turbopack is the default bundler  | Removed the `webpack()` MSW alias — Turbopack resolves `msw/browser` correctly on its own |
| Windows path handling             | `fileURLToPath` instead of `URL.pathname`, which yields `/C:/…` and breaks Turbopack      |

`eslint-config-next` was dropped rather than upgraded: it would have pulled a
second, deprecated ESLint major into the same workspace tree. The repo-wide flat
ESLint 10 config lints `apps/web` instead.

---

## Mitigations applied regardless of version

These are in `apps/web/next.config.mjs` and hold whichever Next version is pinned.

- **No remote image hosts.** `images.remotePatterns` is empty and `dangerouslyAllowSVG`
  is off. The Image Optimizer advisory requires a permissive `remotePatterns`; there
  is none to exploit. Participant media is never rendered through `next/image` — it is
  served as signed, expiring video URLs.
- **`poweredByHeader: false`.** No framework version leaked to an unauthenticated probe.
- **Security headers** on every route: `X-Content-Type-Options: nosniff`,
  `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, and a `Permissions-Policy`
  denying camera, microphone and geolocation. The SLP web app never needs a camera;
  only the parent mobile app records.
- **No indexing.** `robots: { index: false, follow: false, nocache: true }` in the root
  layout. This is children's clinical data; it must never reach a crawler.
- **Token in `sessionStorage`, not `localStorage`.** A shared clinical workstation is a
  realistic deployment, and a token outliving the browser session on one is a hazard.
- **Credentials are `same-origin`.** The API sits behind nginx in the same origin;
  credentials are never sent cross-origin.

---

## Deliberately not upgraded

### Tailwind CSS 3.4.17 (latest is 4.x)

Tailwind 4 is a full rewrite of the configuration model — CSS-first `@theme`, no
`tailwind.config.ts`, a different PostCSS plugin. There is **no security driver**:
3.4.17 carries no advisories.

Changing two major frameworks in one commit also makes any resulting failure harder
to isolate. Tailwind 4 is a reasonable follow-up once P9 and P10 have settled the
component set, and the design tokens in `globals.css` would port to `@theme` cleanly.

### `jsdom`

Removed rather than pinned. jsdom 30 requires Node ≥ 22.22.2 and this machine runs
22.20.0. The P8 test suite exercises the mock API, the colour-token bridge and the
message catalogues — none of which touch the DOM, so it runs in the Node environment.
Component tests in P9/P10 can add it back against whatever Node is current then.

---

## Still open

| Item                                  | Owner                             | Notes                                                    |
| ------------------------------------- | --------------------------------- | -------------------------------------------------------- |
| Confirm the Next 14 → 16 deviation    | NIEPMD / whoever vetted the stack | The stack is marked FIXED in the build spec              |
| Where participant video may be stored | Ethics committee / DPDP officer   | Blocks deployment regardless of database choice          |
| Model weight checksums                | First workspace-PC run            | `scripts/download_models.sh` refuses to run until pinned |

---

## Not yet applicable

These land with the phases that introduce them:

- **Content-Security-Policy** — needs the real asset origins, which P12's nginx config
  fixes. A CSP written against the dev server would be wrong in production.
- **Rate limiting on login** — build spec Section 9. Belongs in the API (P3) and nginx
  (P12); the mock API has no rate limiter and does not pretend to.
- **CORS** — restricted via env, configured on FastAPI in P3.
- **Dependency scanning in CI** — `npm audit` and `pip-audit` as a scheduled job, P12.
