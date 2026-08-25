"""Versioned route modules."""

from lumasense_api.api.routers import (
    auth,
    followups,
    health,
    identity,
    media,
    participants,
    ratings,
    results,
    users,
)

__all__ = [
    "auth",
    "followups",
    "health",
    "identity",
    "media",
    "participants",
    "ratings",
    "results",
    "users",
]
