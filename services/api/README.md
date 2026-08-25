# services/api — LumaSense AI backend API

**Phase:** P2 (database) ✅ · P3 (core) ✅ → P4 (clinical) → P5 (media + jobs)

Python 3.12 · FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL · Pydantic v2 ·
asyncpg · Argon2id · JWT behind an `AuthProvider` seam

Redis, MinIO, tus, Celery and WeasyPrint arrive with P4–P5. The manifest lists
only what the code actually imports, so it never overstates what is built.

## What P3 delivers

21 routes under `/api/v1`: authentication, user administration, participants,
consent, the identity vault, the audit log, and health.

|                       |                                                         |
| --------------------- | ------------------------------------------------------- |
| `auth/`               | The `AuthProvider` seam, JWT, Argon2id password hashing |
| `api/deps.py`         | Session, principal, and the role guards                 |
| `api/routers/`        | auth · users · participants · identity · health         |
| `services/audit.py`   | Audit entries, written in the caller's transaction      |
| `schemas/`            | Pydantic mirrors of the web app's TypeScript contract   |
| `tests/test_api_*.py` | 48 tests, over half of them negative                    |

### Authorisation is a dependency, never a check inside a handler

```python
async def read_identity(code: str, actor: AdminDep, ...)
```

A route either declares a guard or it is public, and the difference is visible
in the signature. A handler cannot forget to authorise, because forgetting means
not writing the parameter — which is conspicuous in review in a way a missing
`if` is not.

| Guard          | Admits                 | Used for                         |
| -------------- | ---------------------- | -------------------------------- |
| `ClinicalDep`  | SLP, admin, researcher | Reading clinical data            |
| `ClinicianDep` | SLP, admin             | Writing clinical records         |
| `AdminDep`     | admin                  | Users, audit log, identity vault |

### A failed sign-in reveals nothing

Same status, same body, and the **same work done**, whether the address is
unknown or the password is wrong. When no user matches, the password is still
verified against a dummy hash — otherwise the response time alone says which
staff accounts exist, and no amount of error-message discipline closes a timing
oracle.

Staff addresses at NIEPMD are guessable from a public directory, so this is a
real exposure rather than a theoretical one.

### Failed attempts are committed before the request fails

The request transaction rolls back when a handler raises. An audit entry written
just before a 401 would be discarded with it — leaving a brute-force attempt
with no trace at all. The failure paths commit the entry first, deliberately.

### Tokens are re-checked against the database on every request

A JWT is valid for thirty minutes. A deactivated account must stop working
_now_, and a role change must take effect _now_. So the user row is loaded per
request rather than trusted from the token — one extra query, in exchange for
revocation that is immediate instead of lagging by the token lifetime.

Access and refresh tokens carry a type claim. Without it a refresh token would
be accepted as a bearer token — it is, after all, a validly signed JWT from the
same issuer — handing a seven-day credential to something that should have had
thirty minutes.

## What P2 delivers

The persistence layer — 22 tables, the migration that creates them, and a
synthetic demo dataset.

|                                           |                                                 |
| ----------------------------------------- | ----------------------------------------------- |
| `lumasense_api/db/models/`                | 22 tables covering the whole Section 5 contract |
| `alembic/versions/0001_initial_schema.py` | The full schema, one revision                   |
| `scripts/seed_demo_data.py`               | 12 participants, every edge state               |
| `lumasense_api/db/crypto.py`              | Identity-vault encryption                       |
| `tests/`                                  | 62 tests, all laptop-safe                       |

## Setup

The database is hosted, so this runs from the dev laptop — it is a network
client, not a database server.

```bash
cp services/api/.env.example services/api/.env
```

Fill in three things:

1. **`LUMASENSE_DATABASE_URL`** — the transaction pooler, port `6543`
2. **`LUMASENSE_DATABASE_MIGRATION_URL`** — session pooler or direct, port `5432`
3. **`LUMASENSE_IDENTITY_VAULT_KEY`** — generate with:

```bash
make vault-key
```

Then:

```bash
make db-upgrade && make db-seed
```

That is P2 applied and 12 participants loaded.

## Why two connection strings

They are not interchangeable, and using the wrong one fails in a way that is
tedious to diagnose.

|           | Port   | Used by                          | Why                                                                               |
| --------- | ------ | -------------------------------- | --------------------------------------------------------------------------------- |
| Runtime   | `6543` | The API, Celery, the seed script | Many short-lived connections; the pooler is what makes that survivable            |
| Migration | `5432` | Alembic                          | DDL needs session state and advisory locks a transaction pooler does not preserve |

Because the runtime connection is transaction-pooled, **both** prepared-statement
caches are disabled — asyncpg's own and SQLAlchemy's. Server-side prepared
statements do not survive a pooler that hands the next statement to a different
backend, and the failure is intermittent and load-dependent. It is set once, in
`db/session.py`, rather than left for someone to rediscover.

## The identity vault is encrypted before it reaches the database

Direct identifiers — child name, guardian name and phone, exact date of birth,
address — are encrypted with Fernet in this process. The key never goes to the
database host.

A full compromise of the hosted database yields:

```
MUL-0007 · group G2 · requesting: 2 · rja: masked · overall: 3
```

Clinically meaningful. Personally anonymous. There is a test that reads the raw
column and asserts the name is not in it.

Two consequences, both deliberate:

- **Encrypted columns cannot be indexed or searched.** Fernet randomises the IV,
  so the same name encrypts differently every time. The vault is read by
  `participant_id`, which is how the API uses it.
- **Losing the key loses the identifiers.** The clinical data survives; the
  ability to say which child it belongs to does not. Back the key up separately
  from any database backup, or the two are lost together.

Key rotation is supported: `LUMASENSE_IDENTITY_VAULT_KEY` accepts several
comma-separated keys. The first encrypts, all of them decrypt.

## Tables are not in `public`

A hosted PostgreSQL provider may expose the `public` schema through an automatic
REST API. Clinical tables sitting there would be reachable over HTTP by
configuration rather than by mistake.

Everything is created in a **`lumasense`** schema instead, set by
`LUMASENSE_DB_SCHEMA`. Setting it empty disables qualification, which is what the
SQLite unit tests need.

## The schema enforces the clinical safeguards

The one mistake in this system that would produce clinically wrong output while
looking entirely normal is scoring a masked behaviour as zero. A zero means
"assessed as absent" and flows into the model as evidence of impairment. Masked
means "not assessable", which is a different fact.

So the database refuses it:

```sql
CONSTRAINT ck_domain_ratings_rated_xor_unrated
  CHECK ((rating IS NULL) <> (unrated_reason IS NULL))
```

Either a rating or a reason. Never both, never neither. The same constraint
guards `profile_domain_results`, along with one holding that a masked domain
carries no confidence value.

Also enforced: ratings within 0–3, overall levels within 1–5, probabilities
within 0–1, intervals ordered low-to-high, a withdrawal carrying a timestamp,
and every clinical enum checked against the shared spec's values.

## Testing

```bash
python -m pytest services/api/tests -q
```

110 tests, all against in-memory SQLite — no PostgreSQL, no Docker, no network,
**and no server**. The HTTP tests drive the application in process through an
ASGI transport, so the real routes, dependencies and database layer are
exercised without ever starting uvicorn or opening a port. That keeps them
inside the laptop rules while still testing the thing that deploys.

The migration is verified differently, because it targets PostgreSQL only:

```bash
make db-sql
```

Alembic's offline mode renders the DDL without connecting, so CI proves the
revision imports and emits valid PostgreSQL without needing a database.

What the tests hold:

- a rating and an unrated reason cannot coexist on one row
- a domain that is neither rated nor explained is rejected
- masked is distinguishable from thin evidence
- a masked profile domain carries no confidence
- enum columns store the spec's **value** (`requesting`, not `REQUESTING`)
- enum columns actually carry a CHECK — SQLAlchemy defaults this off
- no clinical table has a column that could hold a name
- the identity vault round-trips, and the stored form is ciphertext
- a wrong key raises rather than returning a plausible name
- the demo data contains a masked domain, a QC failure, an overdue follow-up,
  a participant with no recordings, and a withdrawal with a retention job
- an unknown address and a wrong password return identical responses
- a refresh token is refused as a bearer token, and the reverse
- a deactivated account's existing token stops working immediately
- a parent reaches no clinical data; a researcher cannot write any
- only an administrator reaches the vault, the user list or the audit log
- no listing response contains a child's name
- a validation error does not echo the name that was submitted
- the audit entry for a vault read records the reason, never the data

## Regenerating the migration

```bash
make db-revision m="add rating history"
```

Autogenerate needs a live database to compare against. The initial revision was
rendered offline from the metadata, because there was nothing to compare to.

## The demo data is synthetic

Twelve fictional children from a fixed seed, with no correspondence to any real
person. Codes and states mirror the MSW fixtures in `apps/web` one-for-one, so a
screen reviewed against mock data looks the same pointed at the real API.

Until NIEPMD's ethics committee rules on where real participant data may live,
synthetic is the only thing this database holds. See
[`docs/DATABASE_DECISION.md`](../../docs/DATABASE_DECISION.md).

## Coming in P3–P5

Surface is versioned at `/api/v1`. Every Section 2 enum and scale is enforced in
Pydantic as well as in the schema: a domain rating outside 0–3, an overall level
outside 1–5, or an activity tag outside `a1`–`a5` must be **impossible** to
persist, whichever layer is reached first.
