"""Authentication request and response shapes."""

from __future__ import annotations

from pydantic import EmailStr, Field

from lumasense_api.schemas.common import ApiModel
from lumasense_shared import Role


class LoginRequest(ApiModel):
    """Credentials offered at sign-in."""

    email: EmailStr
    #: Not length-validated on the way in. A minimum here would tell an
    #: attacker their guess was too short to be anyone's password, and the
    #: stored hash does not care either way. Length rules belong on the
    #: password-setting path, not the checking one.
    password: str


class RefreshRequest(ApiModel):
    """A refresh token being exchanged for a new pair."""

    refresh_token: str


class TokenPairResponse(ApiModel):
    """An issued token pair."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"  # noqa: S105  a type name, not a credential
    expires_in: int = Field(ge=1)


class CurrentUser(ApiModel):
    """The signed-in user, as the web app's session provider expects."""

    id: str
    email: str
    name: str
    role: Role
    active: bool
