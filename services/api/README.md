# services/api — LumaSense AI backend API

**Phase:** P3 (core) → P4 (clinical) → P5 (media + jobs)

Python 3.12 · FastAPI · Pydantic v2 · SQLAlchemy 2 · Alembic · PostgreSQL 16 ·
Redis · MinIO · tus (tusd sidecar) · JWT behind an `AuthProvider` interface ·
WeasyPrint PDF reports.

Surface is versioned at `/api/v1` (Section 5). Every Section 2 enum and scale is
enforced in Pydantic: a domain rating outside 0–3, an overall level outside 1–5,
or an activity tag outside `a1`–`a5` must be **impossible** to persist.

Runs on the workspace PC only. Laptop-safe unit tests use SQLite in-memory.
