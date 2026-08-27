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
from lumasense_api.db.models import ParticipantGuardian, User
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

#: Roles permitted to record and upload. A parent belongs here and nowhere else
#: in this file: recording their own child is the entire purpose of the mobile
#: app, and until this existed the app could record five activities and had
#: nowhere to send them.
#:
#: A parent is deliberately absent from CLINICAL_ROLES and from ClinicianDep.
#: They may add footage of their own child; they may not read a rating, reach
#: another family's data, or schedule a session — a session carries a timepoint,
#: which is a study-protocol fact rather than a household one.
RECORDING_ROLES = frozenset({Role.SLP, Role.ADMIN, Role.PARENT})

#: Roles permitted to see that recordings exist and what state they are in.
#:
#: The union of the clinical roles and a guardian, and it has to be spelled out
#: rather than reused: a researcher needs this metadata and must never reach
#: media, while a guardian needs it for the opposite reason - the app cannot
#: show a family what to record next without it. Narrowing this to the
#: recording roles alone silently revoked researcher access once already.
SESSION_VIEW_ROLES = CLINICAL_ROLES | {Role.PARENT}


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


#: Anyone who may add footage: staff, or the child's own guardian.
RecordingDep = Annotated[CurrentActor, Depends(require_roles(*RECORDING_ROLES))]

#: A guardian, and nobody else. Staff reach participants through
#: ``/participants``; this guard is for the routes where "my children" has to
#: mean one household's children. Admitting staff here would leave that phrase
#: ambiguous — an administrator is a guardian of nobody, and a route that
#: answered them with an empty list would read as a bug rather than as a
#: question they should not be asking.
ParentDep = Annotated[CurrentActor, Depends(require_roles(Role.PARENT))]

#: Anyone who may see that recordings exist. Guardians are scoped to their own
#: child by :func:`assert_may_reach_participant`; the role guard alone is not
#: enough, because every parent holds the same role.
SessionViewDep = Annotated[CurrentActor, Depends(require_roles(*SESSION_VIEW_ROLES))]


async def assert_may_reach_participant(
    session: AsyncSession,
    actor: CurrentActor,
    participant_id: uuid.UUID,
) -> None:
    """Stop a parent reaching a child who is not theirs.

    Role guards answer "may this kind of user do this at all". They cannot
    answer "may *this* user do it to *this* child", and for a parent that is the
    question that matters: every parent has the same role, and without this
    check one family's account reaches every family's recordings.

    Staff are unscoped by design — an SLP's caseload is a clinical matter
    managed at NIEPMD, not something this system partitions.

    Args:
        session: database session.
        actor: the authenticated caller.
        participant_id: the child being reached.

    Raises:
        ApiError: 404 if a parent is not this child's guardian. Deliberately
            404 rather than 403: a 403 would confirm the participant exists,
            which is itself a disclosure to someone with no right to know.
    """
    if actor.role is not Role.PARENT:
        return

    linked = (
        await session.execute(
            sa.select(sa.func.count())
            .select_from(ParticipantGuardian)
            .where(
                ParticipantGuardian.user_id == actor.id,
                ParticipantGuardian.participant_id == participant_id,
            )
        )
    ).scalar_one()

    if not linked:
        raise ApiError(status_code=404, detail="participant_not_found")


async def guarded_participant_ids(
    session: AsyncSession,
    actor: CurrentActor,
) -> tuple[uuid.UUID, ...] | None:
    """Which participants this caller may list.

    Args:
        session: database session.
        actor: the authenticated caller.

    Returns:
        The ids a parent is guardian of, or ``None`` for staff, meaning
        unrestricted. ``None`` rather than "all ids" so a caller with no
        restriction never pays for the query.
    """
    if actor.role is not Role.PARENT:
        return None

    rows = (
        await session.execute(
            sa.select(ParticipantGuardian.participant_id).where(
                ParticipantGuardian.user_id == actor.id
            )
        )
    ).scalars()
    return tuple(rows)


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
