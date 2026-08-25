"""Worker configuration.

The worker reads the **same** environment as the API, prefixed ``LUMASENSE_``,
and loads the API's ``.env`` when it has none of its own. A worker with a
separate configuration drifts from the API it serves, and the drift is silent:
tasks write results into one database while a clinician reads another.

One value is converted rather than duplicated. The API speaks asyncpg; Celery
tasks are synchronous, and driving an event loop inside a prefork worker to
reuse the async engine adds a failure mode without buying anything. The same
``LUMASENSE_DATABASE_URL`` is therefore rewritten to the synchronous psycopg
driver here, so the two processes cannot be aimed at different databases by
accident.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from lumasense_api.settings import ASYNC_DRIVER, normalise_database_url

#: Synchronous driver the worker connects with. psycopg 3 rather than psycopg2:
#: psycopg2 is maintenance-only, and this is new code.
SYNC_DRIVER = "postgresql+psycopg"

#: The API's async SQLite driver, used by its tests. SQLite has no synchronous
#: equivalent to strip to — the scheme simply loses its driver suffix.
_ASYNC_SQLITE = "sqlite+aiosqlite"

#: Where the worker looks for configuration, lowest precedence first. The API's
#: file comes first so that a worker-specific file can override single values
#: (a different queue, say) without restating the database connection.
_ENV_FILES = (
    Path(__file__).resolve().parents[2] / "api" / ".env",
    Path(__file__).resolve().parents[1] / ".env",
)


class ConfigError(RuntimeError):
    """The worker configuration is invalid or incomplete."""


def to_sync_url(url: str) -> str:
    """Rewrite a configured database URL for the synchronous driver.

    Args:
        url: the URL as configured, in whatever form the dashboard produced.

    Returns:
        The same database, addressed with a synchronous driver.
    """
    if url.startswith("sqlite"):
        # Laptop tests only. `sqlite+aiosqlite://` becomes plain `sqlite://`;
        # anything already synchronous passes through untouched.
        return url.replace(_ASYNC_SQLITE, "sqlite", 1)
    normalised, _ = normalise_database_url(url)
    return normalised.replace(ASYNC_DRIVER, SYNC_DRIVER, 1)


class WorkerSettings(BaseSettings):
    """Runtime configuration, read once from the environment."""

    model_config = SettingsConfigDict(
        env_prefix="LUMASENSE_",
        env_file=_ENV_FILES,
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
            "an unconfigured worker can never try to load GPU models."
        ),
    )

    # --- database ----------------------------------------------------------

    database_url: str = Field(default="", description="Shared with the API.")
    db_schema: str | None = Field(default=None)
    db_echo: bool = Field(default=False)

    # --- broker ------------------------------------------------------------

    celery_broker_url: str = Field(default="", description="Redis URL for Celery.")
    celery_result_backend: str = Field(default="")

    # --- object storage ----------------------------------------------------

    minio_endpoint: str = Field(default="", description="host:port of the MinIO server")
    minio_access_key: SecretStr | None = Field(default=None)
    minio_secret_key: SecretStr | None = Field(default=None)
    minio_bucket: str = Field(default="lumasense-media")
    minio_secure: bool = Field(default=True, description="TLS to MinIO")

    # --- work area ---------------------------------------------------------

    work_dir: str = Field(
        default="/tmp/lumasense",  # noqa: S108 - container-local, and overridden in compose
        description=(
            "Scratch space for video pulled out of object storage. Emptied after "
            "every task: a decoded recording of a child must not outlive the "
            "analysis that needed it."
        ),
    )

    model_dir: str = Field(
        default="",
        description="Directory holding model bundles. Empty means use the shipped defaults.",
    )

    # --- task limits -------------------------------------------------------

    task_soft_time_limit_s: int = Field(
        default=1800,
        ge=60,
        description=(
            "When a task is asked to stop. Detection over a five-minute recording "
            "on one GPU is minutes, not seconds, so this is generous."
        ),
    )
    task_time_limit_s: int = Field(
        default=2100,
        ge=60,
        description="When a task is killed outright, after the soft limit was ignored.",
    )
    max_retries: int = Field(
        default=3,
        ge=0,
        description=(
            "Retries for infrastructure failures only. A quality-control failure "
            "is a clinical result, not an error, and is never retried."
        ),
    )

    @field_validator("db_schema", mode="after")
    @classmethod
    def _blank_schema_is_none(cls, value: str | None) -> str | None:
        """Treat an empty ``LUMASENSE_DB_SCHEMA`` as "no schema qualification"."""
        if value is None:
            return None
        return value.strip() or None

    @property
    def is_real(self) -> bool:
        """Whether this worker runs the real pipeline.

        Returns:
            True in real mode.
        """
        return self.mode == "real"

    @property
    def sync_url(self) -> str:
        """The URL the worker's synchronous engine connects with.

        Returns:
            A driver-qualified connection URL.

        Raises:
            ConfigError: if no database URL is configured.
        """
        if not self.database_url:
            message = (
                "LUMASENSE_DATABASE_URL is not set. The worker reads the API's "
                "services/api/.env; copy services/worker/.env.example if this "
                "worker needs its own."
            )
            raise ConfigError(message)
        return to_sync_url(self.database_url)

    @property
    def is_sqlite(self) -> bool:
        """Whether the configured database is SQLite.

        Returns:
            True for a SQLite URL, which needs none of the pooling or TLS
            configuration a hosted PostgreSQL server does.
        """
        return self.database_url.startswith("sqlite")

    @property
    def broker_url(self) -> str:
        """The broker the worker consumes from.

        Returns:
            The configured Redis URL.

        Raises:
            ConfigError: if no broker is configured. There is no sensible
                default: guessing localhost would let a misconfigured worker
                start, consume nothing, and look healthy.
        """
        if not self.celery_broker_url:
            message = "LUMASENSE_CELERY_BROKER_URL is required to start a worker"
            raise ConfigError(message)
        return self.celery_broker_url

    @property
    def result_backend(self) -> str:
        """Where task results are stored.

        Returns:
            The configured backend, defaulting to the broker.
        """
        return self.celery_result_backend or self.broker_url

    @property
    def work_path(self) -> Path:
        """The scratch directory, created if missing.

        Returns:
            The directory.
        """
        path = Path(self.work_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def model_path(self) -> Path | None:
        """Where to load model bundles from.

        Returns:
            The configured directory, or ``None`` to use the shipped bundles.
        """
        return Path(self.model_dir) if self.model_dir else None


@lru_cache(maxsize=1)
def get_settings() -> WorkerSettings:
    """Return the process-wide worker settings.

    Returns:
        The cached settings.
    """
    return WorkerSettings()
