"""Versioned route modules."""

from lumasense_api.api.routers import (
    auth,
    followups,
    health,
    identity,
    participants,
    ratings,
    users,
)

__all__ = [
    "auth",
    "followups",
    "health",
    "identity",
    "participants",
    "ratings",
    "users",
]
