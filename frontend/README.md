# apps/web — the SLP web application

**Phase:** P8 (foundation) · Next.js 16 · React 19 · TypeScript strict

The one part of the system that runs on the dev laptop.

```bash
make web-dev
```

Then open <http://localhost:3000>. No backend, no database, no Docker — MSW
intercepts every request and serves deterministic fixtures.

Sign in with any of these and the password `demo`:

| Account                     | Role          | What you see                       |
| --------------------------- | ------------- | ---------------------------------- |
| `slp1@niepmd.example`       | SLP           | The clinical workspace             |
| `admin@niepmd.example`      | Administrator | Everything, plus the admin section |
| `researcher@niepmd.example` | Researcher    | Clinical data, but no media        |
| `parent1@example.com`       | Parent        | Nothing — the 403 path             |

## What P8 delivers

The **foundation**, not the screens. P9 and P10 fill in the workspace.

- App shell: role-aware sidebar, EN/TA switcher, notification bell with unread
  count, user menu, responsive to tablet
- Login — the only public route
- Session handling behind an `AuthProvider`-shaped seam
- The typed API client, and MSW fixtures for **every** endpoint in Section 5
- Design tokens driven by the clinical spec
- Clinical components: status chips, rating chips, confidence bars, and the
  masked notice
- 35 tests

## The fixtures cover every edge state

Build spec 1.4 asks for happy paths **and** edge states. Twelve demo participants,
each putting a different state on screen:

| Participant          | State                                                       |
| -------------------- | ----------------------------------------------------------- |
| MUL-0001, 0004, 0008 | Complete — profile, prognosis, report                       |
| MUL-0002             | Cannot point or reach — masked domains                      |
| MUL-0003             | QC failure, re-record requested, a domain short of evidence |
| MUL-0005             | Session still processing                                    |
| MUL-0006             | Follow-up due                                               |
| MUL-0007             | Low-confidence prognosis                                    |
| MUL-0009             | Visual impairment — gaze domains masked                     |
| MUL-0010             | Follow-up **overdue**                                       |
| MUL-0011             | Baseline only, no recordings — the empty state              |
| MUL-0012             | Withdrawn, retention job scheduled                          |

Everything derives from a fixed seed: reviewing a screenshot is only useful if the
screen looks the same tomorrow.

## Nothing restates a clinical string

Every domain name, rating label, status and the disclaimer comes from the
catalogues generated out of `packages/shared/spec`. The web app has its own
`ui.*` namespace for chrome — navigation labels, buttons, empty states — and
nothing else.

That split is enforced by tests: both locales must carry identical key sets, no
message may be blank, the four verbatim clinical strings must match exactly, and
the catalogue must nest without a key collision.

Colours work the same way. Every `color_token` in the spec resolves to exactly one
CSS variable, and a test fails if the spec declares a token the stylesheet has no
colour for — **or** if the stylesheet defines one nothing asks for.

## Testing

```bash
npm run test --workspace @lumasense/web
```

The mock API is tested through `msw/node`, over real HTTP, so the handlers are
verified without needing a browser Service Worker. That matters twice: CI has no
browser, and it decouples the fixtures from whether a given browser will register
a worker.

What the tests hold:

- an unknown email and a wrong password return **identical** responses, so staff
  accounts cannot be enumerated
- only an administrator reads the identity vault
- a researcher never receives a media playback URL
- QC returns every declared dimension, so none reads as "not checked"
- a masked domain carries no rating and no confidence, and names its flags
- thin evidence is distinguishable from masking
- every AI payload carries the verbatim disclaimer

## If the app shows a "Mock API unavailable" banner

MSW needs a Service Worker, and some browsers refuse to register one — a sandboxed
webview, a hardened profile, or a context the browser does not treat as secure.
The app **fails open**: the interface still renders so the shell, layout and i18n
stay reviewable, with the cause on screen rather than in the console.

Open <http://localhost:3000> in a normal browser window and it will work.

## Structure

```
src/
  app/                 App Router: layout, login, dashboard, error boundaries
  components/
    ui/                shadcn-style primitives
    layout/            shell, sidebar, locale switcher, notification bell
    clinical/          chips, confidence bar, masked notice, disclaimer
  i18n/                next-intl config; ui.ts holds chrome strings only
  lib/
    api/               the typed client and the Section 5 contract
    auth/              session state and the auth boundary
    tokens.ts          spec colour tokens → CSS variables
  mocks/               MSW handlers and the demo dataset
```

## The API client is generated, and kept honest

`lib/api/schema.d.ts` is generated by `openapi-typescript` from
`packages/shared/openapi/lumasense-api.json`, which the API exports:

```bash
make api-schema
```

`lib/api/types.ts` remains hand-written — it was written in P8, before FastAPI
existed — and the call sites still import from it. Rather than churn every one,
`lib/api/parity.ts` asserts at **type-check time** that the two agree. A field
the server renames or nullifies becomes a build error rather than a blank screen
in a clinic.

It earned that immediately. Wiring it found two real defects: the API never
declared its error envelope in the schema at all, and it returns `code: null`
where the client declared `code?: string`.

CI re-exports the schema and fails if the committed copy is stale, so a route
cannot change without the contract changing with it. Endpoints P5 has not built
yet (videos, results, reports, retention) stay hand-written until they exist.

## Version notes

Next 16 rather than the 14 the build spec names — Next 14 has unpatched
denial-of-service advisories and no patched 14.x or 15.x exists. The reasoning,
the migration, and the mitigations are in
[`docs/SECURITY_NOTES.md`](../../docs/SECURITY_NOTES.md). `npm audit` reports zero
vulnerabilities.

`AGENTS.md` in this directory is generated by `next dev` and tracked so the working
tree stays clean. The `CLAUDE.md` it writes alongside is a pointer at that same
file and is gitignored.
