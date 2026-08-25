# Database decision

**Status:** adopted for development · production placement awaiting NIEPMD sign-off
**Date:** 2026-08-25
**Decided by:** Isaac Perinbaraj A (project) — pending review by NIEPMD

---

## Decision

**PostgreSQL, hosted on Supabase, in the Mumbai (`ap-south-1`) region.**

The build specification pins `PostgreSQL 16 · SQLAlchemy 2 · Alembic`. That is
exactly what is used. Supabase is a managed PostgreSQL host, not a different
database — the stack is unchanged, only the machine running the server moves.

Nothing but the connection string differs between this and a self-hosted server
at NIEPMD. Migrating is one command:

```bash
pg_dump "$SUPABASE_URL" | psql "$NIEPMD_URL"
```

---

## Why

The development laptop is 8 GB with no Docker, so PostgreSQL cannot run locally.
That blocked P2 through P5 — the entire API layer. A hosted database removes the
constraint without weakening anything: the laptop runs a network client, which
the environment constraints permit, rather than a database server, which they do
not.

Alternatives considered:

| Option                                     | Why not                                                                                                                                                                               |
| ------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| SQLite locally                             | The schema uses `JSONB`, array columns, partial indexes and `ON CONFLICT`. Migrations would pass locally and fail on the real server — the worst place to find out.                   |
| Neon                                       | Technically the stronger developer experience (branch-per-migration, wakes automatically). Rejected only because Supabase offers a **Mumbai** region and Neon's nearest is Singapore. |
| Postgres on the workspace PC over a tunnel | Requires the workspace PC to be running and reachable for any laptop-side work.                                                                                                       |
| Self-hosted only                           | Does not unblock the laptop, which was the problem to solve.                                                                                                                          |

---

## What is used, and what is deliberately not

Supabase bundles several products on top of PostgreSQL. **Only the database is
used.**

| Supabase feature      | Used? | Why                                                                                                                                                           |
| --------------------- | ----- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| PostgreSQL            | ✅    | This is the whole reason                                                                                                                                      |
| Auth                  | ❌    | The specification requires JWT behind an `AuthProvider` seam so Keycloak/OIDC can replace it. Supabase Auth would defeat that and complicate the audit trail. |
| Storage               | ❌    | Participant video goes to MinIO under NIEPMD control (P5)                                                                                                     |
| Realtime              | ❌    | Not required; polling covers job status                                                                                                                       |
| Edge Functions        | ❌    | Business logic belongs in FastAPI                                                                                                                             |
| Auto REST (PostgREST) | ❌    | **Actively locked out** — see hardening below                                                                                                                 |

This keeps the host substitutable. Nothing in the codebase imports a Supabase
SDK; the only Supabase-specific artefacts are two connection strings and the
hardening below, all of which are inert against any other PostgreSQL server.

---

## Hardening applied because the database is cloud-hosted

### 1. Tables live in a dedicated schema, not `public`

Supabase automatically exposes the `public` schema through PostgREST as a REST
API. Clinical tables sitting there would be reachable over HTTP by design.

All application tables are therefore created in a **`lumasense` schema**, which
PostgREST does not expose unless explicitly configured to. `LUMASENSE_DB_SCHEMA`
controls it; setting it empty (for SQLite unit tests) puts the tables in the
default schema instead.

### 2. The identity vault is encrypted at the application layer

Direct identifiers — child name, guardian name, guardian phone, exact date of
birth, address — are encrypted with Fernet (AES-128-CBC + HMAC-SHA256) **before
they reach the database**. The key lives in `LUMASENSE_IDENTITY_VAULT_KEY`, on
NIEPMD hardware, and is never stored in the database, never committed, and never
sent to Supabase.

A full compromise of the hosted database therefore yields:

```
MUL-0007 · group G2 · requesting: 2 · rja: masked · overall: 3
```

Clinically meaningful. Personally anonymous.

Consequences accepted deliberately:

- Encrypted columns **cannot be indexed or searched**. The vault is read by
  `participant_id` only, which is how the API uses it (admin-only, audited).
- **Losing the key loses the identifiers.** The key must be backed up
  independently of the database, or re-identification becomes impossible.

### 3. Everything else

- TLS is required on every connection (`sslmode=require`).
- The application connects as a least-privilege role, not the project owner.
- Audit logging (P3) records every vault read.

---

## Connection strings — two, not one

Supabase offers a direct/session connection and a transaction-mode pooler. They
are not interchangeable:

| Variable                           | Port   | Used by                      | Why                                                                                |
| ---------------------------------- | ------ | ---------------------------- | ---------------------------------------------------------------------------------- |
| `LUMASENSE_DATABASE_MIGRATION_URL` | `5432` | Alembic                      | DDL needs session-level state and advisory locks, which transaction pooling breaks |
| `LUMASENSE_DATABASE_URL`           | `6543` | FastAPI, Celery, seed script | Many short-lived connections; the pooler is what makes that survivable             |

Because the runtime URL is transaction-pooled, asyncpg is configured with
`statement_cache_size=0`. Server-side prepared statements do not survive a
transaction pooler, and the failure mode is an intermittent
`InvalidSQLStatementNameError` under load rather than an immediate error — so it
is set once, centrally, in `db/session.py`.

---

## Version note

The specification names **PostgreSQL 16**. Supabase currently provisions **17**
for new projects. Nothing in this schema depends on a version-specific feature —
`JSONB`, generated UUIDs, partial indexes and `ON CONFLICT` are all long
established — so 17 is compatible. Recorded here rather than papered over.

---

## Open — NIEPMD decisions

These are **not** technical questions and are not the project's to answer.

| Question                                                                                     | Owner                  | Blocks                                                              |
| -------------------------------------------------------------------------------------------- | ---------------------- | ------------------------------------------------------------------- |
| May real participant data live on Supabase, or must production run on NIEPMD infrastructure? | IEC + NIEPMD IT        | First real enrolment                                                |
| Does the IEC-approved protocol already state where data is stored?                           | Principal investigator | Above — check this first; it may settle the question                |
| Is NIC / MeghRaj available to NIEPMD as a government cloud?                                  | NIEPMD IT              | Would remove the empanelment and residency questions entirely       |
| Where may participant **video** be stored?                                                   | IEC + DPDP officer     | P5 deployment — tracked in [`SECURITY_NOTES.md`](SECURITY_NOTES.md) |

### The rule the build follows until those are answered

> **Supabase holds synthetic data only.** Real participant data enters the system
> only once its placement is approved in writing.

The seeded demo dataset is entirely synthetic: twelve fictional participants,
generated from a fixed seed, with no correspondence to any real child.

### Why deferring costs nothing

Nothing in the codebase is Supabase-specific. If NIEPMD requires on-premises
hosting, the change is:

1. Stand up PostgreSQL 16 via the existing `docker-compose.yml`
2. Point the two environment variables at it
3. `alembic upgrade head`

Same models, same migrations, same tests. The decision can be made after the
system is built, which is the point.

---

## Related

- [`SECURITY_NOTES.md`](SECURITY_NOTES.md) — dependency security, video storage
- [`CLINICAL_DECISIONS.md`](CLINICAL_DECISIONS.md) — open clinical value sets
- [`services/api/README.md`](../services/api/README.md) — running migrations
