"""Request dependencies: session, principal, role guards.

Authorisation is expressed as a dependency rather than a check inside each
handler, so a route that forgets to authorise does not exist — it either
declares a guard or it is public, and the difference is visible in the
signature.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Annotated

import sqlalchemy as sa
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from lumasense_api.api.errors import ApiError
from lumasense_api.auth import AuthError, AuthProvider, JwtAuthProvider, Principal
from lumasense_api.db.models import User
from lumasense_api.db.session import session_scope
from lumasense_api.settings import Settings, get_settings
from lumasense_shared import Role

#: `auto_error=False` so a missing header reaches our own handler and produces
#: the same envelope as every other failure, rather than FastAPI's default body.
_bearer = HTTPBearer(auto_error=False)

#: Roles permitted to see clinical data at all (build spec 2.12).
CLINICAL_ROLES = frozenset({Role.SLP, Role.ADMIN, Role.RESEARCHER})

#: Roles permitted to see participant media. Researchers are excluded: they read
#: pseudonymised aggregate data, and video identifies a child however it is
#: stored. Enforced here so P5 cannot reintroduce the question.
MEDIA_ROLES = frozenset({Role.SLP, Role.ADMIN})


async def get_db() -> AsyncIterator[AsyncSession]:
    """Yield a session wrapping the request in one transaction.

    Yields:
        The session. Committed if the handler returns, rolled back if it raises.
    """
    async with session_scope() as session:
        yield session


def get_auth_provider(settings: Annotated[Settings, Depends(get_settings)]) -> AuthProvider:
    """Build the configured authentication provider.

    The one place that decides which mechanism is in use. Swapping JWT for
    Keycloak or institutional OIDC is a change here and nowhere else.

    Args:
        settings: resolved configuration.

    Returns:
        The provider.

    Raises:
        ApiError: if no signing secret is configured, which would otherwise mean
            issuing tokens anyone could forge.
    """
    secret = settings.jwt_secret
    if secret is None or not secret.get_secret_value().strip():
        raise ApiError(status_code=500, detail="auth_not_configured")
    return JwtAuthProvider(secret.get_secret_value())


@dataclass(frozen=True, slots=True)
class CurrentActor:
    """The authenticated caller and their database row."""

    principal: Principal
    user: User

    @property
    def role(self) -> Role:
        """The caller's role.

        Returns:
            The role from the database row, not the token — see
            :func:`get_current_actor`.
        """
        return self.user.role

    @property
    def id(self) -> uuid.UUID:
        """The caller's user id.

        Returns:
            The primary key.
        """
        return self.user.id


async def get_current_actor(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    provider: Annotated[AuthProvider, Depends(get_auth_provider)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> CurrentActor:
    """Resolve the bearer token to an active user.

    The user row is loaded on every request rather than trusted from the token.
    A token is valid for thirty minutes; a deactivated account must stop working
    immediately, and a role changed by an administrator must take effect at
    once. Both would otherwise lag by the token lifetime.

    Args:
        credentials: the Authorization header, if present.
        provider: the authentication provider.
        session: database session.

    Returns:
        The caller.

    Raises:
        ApiError: 401 if the token is missing, invalid, or names a user who no
            longer exists; 403 if the account is deactivated.
    """
    if credentials is None or not credentials.credentials:
        raise ApiError(status_code=401, detail="not_authenticated")

    try:
        principal = provider.verify_access(credentials.credentials)
    except AuthError as error:
        raise ApiError(status_code=401, detail="invalid_token") from error

    user = (
        await session.execute(sa.select(User).where(User.id == principal.user_id))
    ).scalar_one_or_none()

    if user is None:
        raise ApiError(status_code=401, detail="invalid_token")
    if not user.active:
        raise ApiError(status_code=403, detail="account_inactive")

    return CurrentActor(principal=principal, user=user)


CurrentActorDep = Annotated[CurrentActor, Depends(get_current_actor)]
SessionDep = Annotated[AsyncSession, Depends(get_db)]


def require_roles(*roles: Role) -> Callable[[CurrentActor], CurrentActor]:
    """Build a dependency admitting only the given roles.

    Args:
        *roles: the roles allowed through.

    Returns:
        A dependency that returns the caller or raises 403.
    """
    allowed = frozenset(roles)

    def guard(actor: CurrentActorDep) -> CurrentActor:
        """Admit the caller if their role is allowed.

        Args:
            actor: the authenticated caller.

        Returns:
            The same caller.

        Raises:
            ApiError: 403 if their role is not permitted.
        """
        if actor.role not in allowed:
            raise ApiError(status_code=403, detail="forbidden")
        return actor

    return guard


#: An administrator. Used for user management and the identity vault.
AdminDep = Annotated[CurrentActor, Depends(require_roles(Role.ADMIN))]

#: Anyone who may read clinical data.
ClinicalDep = Annotated[CurrentActor, Depends(require_roles(*CLINICAL_ROLES))]

#: An SLP or administrator. Anything that writes clinical records.
ClinicianDep = Annotated[CurrentActor, Depends(require_roles(Role.SLP, Role.ADMIN))]

#: Anyone permitted to see participant media. Researchers are absent by
#: design: they read pseudonymised aggregate data, and video identifies a
#: child however it is stored.
MediaDep = Annotated[CurrentActor, Depends(require_roles(*MEDIA_ROLES))]


def client_ip(request: Request) -> str | None:
    """Best-effort caller address for the audit log.

    Reads ``X-Forwarded-For`` because the service sits behind nginx (P12),
    where the socket address is the proxy's. Only the first hop is taken: the
    rest of the header is client-supplied and trivially forged.

    Args:
        request: the incoming request.

    Returns:
        The address, or ``None`` if there is none to report.
    """
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:45] or None
    return request.client.host if request.client else None
