"""Business logic shared by the route modules."""

from datetime import UTC, datetime

from lumasense_api.services import audit, followups, masking


def as_utc(value: datetime) -> datetime:
    """Return a timezone-aware version of a stored timestamp.

    PostgreSQL returns aware datetimes; SQLite, which the laptop-safe tests run
    against, returns naive ones. Comparing the two raises, so values are
    normalised where they leave the database rather than at each comparison.

    Args:
        value: a timestamp from a row.

    Returns:
        The same instant, in UTC. A naive value is assumed to be UTC, which is
        what every column in this schema stores.
    """
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


__all__ = ["as_utc", "audit", "followups", "masking"]
