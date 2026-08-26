"""User administration shapes."""

from __future__ import annotations

from datetime import datetime

from pydantic import EmailStr, Field, field_validator

from lumasense_api.schemas.common import ApiModel
from lumasense_shared import Role

#: Long enough to matter, short enough that a password manager's default still
#: fits. No composition rules: NIST dropped them because they push people
#: toward predictable substitutions, and a length floor does more.
MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 256


class UserSummary(ApiModel):
    """A staff or guardian account."""

    id: str
    email: str
    name: str
    role: Role
    active: bool
    last_login_at: datetime | None
    created_at: datetime


class UserCreate(ApiModel):
    """A new account, provisioned by an administrator.

    There is no self-signup. Every account in this system belongs to a named
    person at NIEPMD or a consenting guardian, and both are established offline.
    """

    email: EmailStr
    name: str = Field(min_length=1, max_length=200)
    role: Role
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)

    @field_validator("email")
    @classmethod
    def _lower(cls, value: str) -> str:
        """Store addresses lower-cased so uniqueness is case-insensitive.

        Args:
            value: the submitted address.

        Returns:
            The normalised address.
        """
        return value.lower()


class UserUpdate(ApiModel):
    """Changes to an existing account.

    Deactivation rather than deletion: the audit log references the user row
    and must stay readable after someone leaves the study team.
    """

    name: str | None = Field(default=None, min_length=1, max_length=200)
    role: Role | None = None
    active: bool | None = None


class PasswordChange(ApiModel):
    """A user changing their own password.

    The current password is required even though the caller is already
    authenticated: it stops an unattended session from being turned into
    permanent access.
    """

    current_password: str
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=MAX_PASSWORD_LENGTH)


class AuditLogEntry(ApiModel):
    """One recorded action."""

    id: str
    user_email: str
    action: str
    entity_type: str
    entity_id: str | None
    ip: str | None
    at: datetime
