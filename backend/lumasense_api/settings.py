"""Configuration for the API service.

Every value arrives from the environment, prefixed ``LUMASENSE_``. Nothing is
hardcoded and no default points at a real host, so an unconfigured process fails
loudly rather than connecting somewhere unintended.

The database is hosted PostgreSQL (``docs/DATABASE_DECISION.md``), which needs
two connection strings rather than one: Alembic requires session-level state and
advisory locks that a transaction pooler does not preserve.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

#: Async driver this service speaks. A URL pasted from a hosting dashboard uses
#: the bare ``postgresql://`` scheme, so it is normalised rather than rejected.
ASYNC_DRIVER = "postgresql+asyncpg"

#: libpq connection parameters asyncpg does not accept in the URL. They are
#: lifted out and translated into connect args instead of being passed through,
#: where they would raise ``TypeError: connect() got an unexpected keyword``.
_LIBPQ_ONLY_PARAMS = frozenset({"sslmode", "target_session_attrs", "options"})


def _env_file() -> Path | None:
    """Which dotenv file to read, if any.

    ``backend/.env`` by default. ``LUMASENSE_ENV_FILE`` overrides it, and an
    empty value means read none at all.

    That override exists because the file is read for every variable the process
    environment does not set, so a developer's local configuration silently
    became part of any process that did not override each key individually. A
    workspace machine with ``LUMASENSE_QUEUE_MODE=inline`` in ``backend/.env``
    failed two tests that assert mock mode — and the same leak could as easily
    have pointed the laptop-safe suite at a real database, or made it reach for
    the GPU stack the suite exists to prove it never touches.

    Returns:
        The path to read, or ``None`` to read no dotenv file.
    """
    override = os.environ.get("LUMASENSE_ENV_FILE")
    if override is None:
        return Path(__file__).resolve().parents[1] / ".env"
    return Path(override) if override else None


#: Default TLS posture. The database is reached across the public internet; an
#: unencrypted connection is never acceptable, so this is the floor, not a hint.
DEFAULT_SSL_MODE = "require"


class ConfigError(RuntimeError):
    """The API configuration is invalid or incomplete."""


def normalise_database_url(url: str) -> tuple[str, str | None]:
    """Split a PostgreSQL URL into an asyncpg-safe URL and its TLS mode.

    Hosting dashboards hand out libpq-style URLs — ``postgresql://…?sslmode=require``.
    asyncpg accepts neither the bare scheme nor that query parameter, and the
    resulting failure is opaque, so both are handled here once.

    Args:
        url: connection URL as pasted from the hosting dashboard or ``.env``.

    Returns:
        A ``(url, sslmode)`` pair. ``sslmode`` is ``None`` when the URL named no
        TLS preference, leaving the caller to apply its own default.

    Raises:
        ConfigError: if the URL is not a PostgreSQL URL at all.
    """
    parts = urlsplit(url)
    # SQLite passes through untouched. It is what the 8 GB laptop runs unit
    # tests against; PostgreSQL is what everything else uses.
    if parts.scheme.startswith("sqlite"):
        return url, None
    if not parts.scheme.startswith("postgres"):
        message = f"expected a postgresql:// or sqlite:// URL, got scheme {parts.scheme!r}"
        raise ConfigError(message)

    query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)]
    ssl_mode = next((value for key, value in query if key == "sslmode"), None)
    kept = [(key, value) for key, value in query if key not in _LIBPQ_ONLY_PARAMS]

    return (
        urlunsplit((ASYNC_DRIVER, parts.netloc, parts.path, urlencode(kept), parts.fragment)),
        ssl_mode,
    )


class Settings(BaseSettings):
    """Runtime configuration, read once from the environment."""

    model_config = SettingsConfigDict(
        env_prefix="LUMASENSE_",
        env_file=_env_file(),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- mode --------------------------------------------------------------

    mode: str = Field(
        default="mock",
        pattern="^(mock|real)$",
        description=(
            "The global mock/real switch (build spec 1.4). Defaults to mock so "
            "an unconfigured process can never try to load GPU models."
        ),
    )

    storage_mode: str = Field(
        default="",
        pattern="^(mock|local|real)?$",
        description=(
            "Overrides LUMASENSE_MODE for object storage alone. `local` writes "
            "to a directory on this machine, which is what a single-machine "
            "deployment wants: video that really persists, without MinIO."
        ),
    )

    queue_mode: str = Field(
        default="",
        pattern="^(mock|inline|real)?$",
        description=(
            "Overrides LUMASENSE_MODE for the analysis queue alone. `inline` "
            "runs the chain in a background thread in this process - real "
            "analysis, no broker."
        ),
    )

    local_storage_dir: str = Field(
        default="var/media",
        description=(
            "Where `local` storage keeps participant video. Holds a child's "
            "recording unencrypted, so it belongs on NIEPMD hardware, outside "
            "the repository, and out of any backup that leaves the building."
        ),
    )

    # --- database ----------------------------------------------------------

    database_url: str = Field(
        default="",
        description="Runtime connection. Transaction pooler (port 6543) when hosted.",
    )
    database_migration_url: str = Field(
        default="",
        description="Alembic connection. Session pooler or direct (port 5432).",
    )
    db_schema: str | None = Field(
        default="lumasense",
        description=(
            "Schema the application owns. Deliberately not `public`, which some "
            "hosts expose through an automatic REST API. Empty disables schema "
            "qualification, which is what SQLite unit tests need."
        ),
    )
    db_echo: bool = Field(
        default=False,
        description="Log every statement. Never enable against real data.",
    )

    # --- identity vault ----------------------------------------------------

    identity_vault_key: SecretStr | None = Field(
        default=None,
        description=(
            "Fernet key encrypting direct identifiers before they reach the "
            "database. Held on NIEPMD hardware; never stored alongside a backup."
        ),
    )

    # --- authentication ----------------------------------------------------

    jwt_secret: SecretStr | None = Field(
        default=None,
        description=(
            "Signing key for access and refresh tokens. At least 32 characters. "
            "Rotating it invalidates every issued token, which is the intended "
            "way to force everyone to sign in again."
        ),
    )

    cors_origins: str = Field(
        default="",
        description=(
            "Comma-separated origins allowed to call the API from a browser. "
            "Empty means none, which is correct when nginx serves the web app "
            "from the same origin (P12)."
        ),
    )

    # --- object storage (real mode only) ------------------------------------

    minio_endpoint: str = Field(default="", description="host:port of the MinIO server")
    minio_access_key: SecretStr | None = Field(default=None)
    minio_secret_key: SecretStr | None = Field(default=None)
    minio_bucket: str = Field(default="lumasense-media")
    minio_secure: bool = Field(default=True, description="TLS to MinIO")

    #: Where the tusd sidecar accepts resumable uploads. The API never proxies
    #: video bytes; it hands the client this endpoint and records the result.
    tus_endpoint: str = Field(default="", description="public URL of the tusd sidecar")

    #: Shared secret tusd presents when calling the completion hook. The hook
    #: writes rows on behalf of an upload nobody is authenticated for, so it is
    #: the one place a static credential is the right answer.
    tus_hook_secret: SecretStr | None = Field(default=None)

    max_upload_bytes: int = Field(
        default=536_870_912,
        ge=1,
        description=(
            "Largest body the direct-upload route accepts, in bytes. 512 MiB. "
            "Read only where there is no tus sidecar; tusd enforces its own "
            "limit. A recording is around 90 MB, so this is generous rather "
            "than tight - it exists so one request cannot fill the disk, not "
            "to reject a long take."
        ),
    )

    # --- job queue (real mode only) -----------------------------------------

    celery_broker_url: str = Field(default="", description="Redis URL for Celery")
    celery_result_backend: str = Field(default="")

    # --- push notifications (real mode only) --------------------------------

    fcm_credentials_path: str = Field(
        default="",
        description="Service-account JSON for Firebase Cloud Messaging",
    )

    # --- retention ---------------------------------------------------------

    retention_days: int = Field(
        default=90,
        ge=1,
        description="Days after consent withdrawal before a purge job runs.",
    )

    @field_validator("db_schema", mode="after")
    @classmethod
    def _blank_schema_is_none(cls, value: str | None) -> str | None:
        """Treat an empty ``LUMASENSE_DB_SCHEMA`` as "no schema qualification"."""
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @property
    def effective_storage_mode(self) -> str:
        """Which storage implementation to build.

        A single global switch forced an all-or-nothing choice: real storage
        could not be had without also demanding a broker and a GPU. These
        default to the global mode, so nothing changes unless one is set.

        Returns:
            ``mock``, ``local`` or ``real``.
        """
        return self.storage_mode or self.mode

    @property
    def effective_queue_mode(self) -> str:
        """Which queue implementation to build.

        Returns:
            ``mock``, ``inline`` or ``real``.
        """
        return self.queue_mode or self.mode

    @property
    def local_storage_path(self) -> Path:
        """Where local storage writes, created if missing.

        Returns:
            The directory.
        """
        path = Path(self.local_storage_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def runtime_url(self) -> str:
        """The asyncpg URL the application connects with.

        Returns:
            A normalised ``postgresql+asyncpg://`` URL.

        Raises:
            ConfigError: if no database URL is configured.
        """
        if not self.database_url:
            message = (
                "LUMASENSE_DATABASE_URL is not set. Copy backend/.env.example "
                "to backend/.env and fill in the connection string."
            )
            raise ConfigError(message)
        return normalise_database_url(self.database_url)[0]

    @property
    def migration_url(self) -> str:
        """The asyncpg URL Alembic connects with.

        Falls back to the runtime URL so a self-hosted server — where one
        connection string is genuinely enough — needs no second variable.

        Returns:
            A normalised ``postgresql+asyncpg://`` URL.
        """
        if self.database_migration_url:
            return normalise_database_url(self.database_migration_url)[0]
        return self.runtime_url

    @property
    def ssl_mode(self) -> str:
        """TLS mode for outbound connections.

        Returns:
            The mode named in the URL, or ``require`` when it named none.
        """
        if not self.database_url:
            return DEFAULT_SSL_MODE
        return normalise_database_url(self.database_url)[1] or DEFAULT_SSL_MODE

    @property
    def is_sqlite(self) -> bool:
        """Whether the configured database is SQLite.

        Returns:
            True for a SQLite URL, which needs none of the pooling or TLS
            configuration a hosted PostgreSQL server does.
        """
        return self.database_url.startswith("sqlite")

    @property
    def is_local_database(self) -> bool:
        """Whether the database is on this machine.

        Returns:
            True for localhost, which is the one case where TLS is not required.
        """
        if self.is_sqlite:
            return True
        host = urlsplit(self.database_url).hostname or ""
        return host in {"localhost", "127.0.0.1", "::1"}

    @property
    def cors_origin_list(self) -> list[str]:
        """Allowed browser origins.

        Returns:
            The configured origins, or an empty list meaning same-origin only.
        """
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the process-wide settings, read from the environment once.

    Returns:
        The cached :class:`Settings` instance.
    """
    return Settings()
