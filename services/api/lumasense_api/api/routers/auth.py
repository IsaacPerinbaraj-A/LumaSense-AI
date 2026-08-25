"""Sign in, refresh, sign out, and who-am-I.

The rule running through this file: **a failed sign-in reveals nothing about
which accounts exist.** Same status, same body, same work done, whether the
email is unknown or the password is wrong. Staff addresses at NIEPMD are
guessable from a public directory, so an enumeration oracle here is a real
exposure, not a theoretical one.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Request, status

from lumasense_api.api.deps import (
    CurrentActorDep,
    SessionDep,
    client_ip,
    get_auth_provider,
)
from lumasense_api.api.errors import ApiError
from lumasense_api.auth import AuthError, AuthProvider, Principal, hash_password
from lumasense_api.auth.passwords import needs_rehash, verify_password
from lumasense_api.db.models import User
from lumasense_api.schemas.auth import (
    CurrentUser,
    LoginRequest,
    RefreshRequest,
    TokenPairResponse,
)
from lumasense_api.services import audit
from lumasense_shared.generated.constants import AuditAction

router = APIRouter(prefix="/auth", tags=["auth"])

AuthProviderDep = Annotated[AuthProvider, Depends(get_auth_provider)]


@router.post("/login", response_model=TokenPairResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    session: SessionDep,
    provider: AuthProviderDep,
) -> TokenPairResponse:
    """Exchange credentials for a token pair.

    Args:
        payload: the offered credentials.
        request: the incoming request, for the audit entry.
        session: database session.
        provider: the authentication provider.

    Returns:
        The issued tokens.

    Raises:
        ApiError: 401 for bad credentials, 403 for a deactivated account.
    """
    email = payload.email.lower()
    user = (
        await session.execute(sa.select(User).where(sa.func.lower(User.email) == email))
    ).scalar_one_or_none()

    # Always verify, even with no user: `verify_password` hashes against a dummy
    # so the response time does not reveal whether the address exists.
    matched = verify_password(payload.password, user.password_hash if user else None)

    if user is None or not matched:
        await audit.record(
            session,
            action=AuditAction.LOGIN_FAILED,
            user_id=user.id if user else None,
            user_email=email,
            entity_type="session",
            ip=client_ip(request),
            user_agent=request.headers.get("user-agent"),
            detail={"reason": "invalid_credentials"},
        )
        # Commit before raising. The request transaction rolls back on an
        # exception, which would discard the very entry that records the
        # failure — leaving a brute-force attempt with no trace at all.
        await session.commit()
        # Identical for an unknown address and a wrong password.
        raise ApiError(status_code=401, detail="invalid_credentials")

    if not user.active:
        # A distinct code, deliberately. This one is only reachable *after* the
        # password matched, so it tells a legitimate user why they are stuck
        # without telling a guesser anything they did not already prove.
        await audit.record(
            session,
            action=AuditAction.LOGIN_FAILED,
            user_id=user.id,
            user_email=user.email,
            entity_type="session",
            ip=client_ip(request),
            user_agent=request.headers.get("user-agent"),
            detail={"reason": "account_inactive"},
        )
        await session.commit()
        raise ApiError(status_code=403, detail="account_inactive")

    # Transparently upgrade a hash made with older parameters.
    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)

    user.last_login_at = datetime.now(UTC)

    await audit.record(
        session,
        action=AuditAction.LOGIN,
        user_id=user.id,
        user_email=user.email,
        entity_type="session",
        ip=client_ip(request),
        user_agent=request.headers.get("user-agent"),
        detail={"result": "success"},
    )

    tokens = provider.issue(Principal(user_id=user.id, email=user.email, role=user.role))
    return TokenPairResponse(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        token_type=tokens.token_type,
        expires_in=tokens.expires_in,
    )


@router.post("/refresh", response_model=TokenPairResponse)
async def refresh(
    payload: RefreshRequest,
    session: SessionDep,
    provider: AuthProviderDep,
) -> TokenPairResponse:
    """Exchange a refresh token for a new pair.

    The user row is re-read rather than trusted from the token, so a
    deactivation or a role change takes effect at the next refresh instead of
    lasting until the refresh token expires a week later.

    Args:
        payload: the refresh token.
        session: database session.
        provider: the authentication provider.

    Returns:
        A new token pair.

    Raises:
        ApiError: 401 if the token is invalid, 403 if the account is now
            deactivated.
    """
    try:
        principal = provider.verify_refresh(payload.refresh_token)
    except AuthError as error:
        raise ApiError(status_code=401, detail="invalid_token") from error

    user = (
        await session.execute(sa.select(User).where(User.id == principal.user_id))
    ).scalar_one_or_none()
    if user is None:
        raise ApiError(status_code=401, detail="invalid_token")
    if not user.active:
        raise ApiError(status_code=403, detail="account_inactive")

    tokens = provider.issue(Principal(user_id=user.id, email=user.email, role=user.role))
    return TokenPairResponse(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        token_type=tokens.token_type,
        expires_in=tokens.expires_in,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(actor: CurrentActorDep, request: Request, session: SessionDep) -> None:
    """Sign out.

    JWTs are stateless, so this cannot invalidate the token — the client
    discards it. The endpoint exists so the event reaches the audit log, which
    is what an investigator actually needs. A denylist would make revocation
    real and is noted for P12 if the threat model calls for it.

    Args:
        actor: the authenticated caller.
        request: the incoming request.
        session: database session.
    """
    await audit.record(
        session,
        action=AuditAction.LOGIN,
        user_id=actor.id,
        user_email=actor.user.email,
        entity_type="session",
        ip=client_ip(request),
        detail={"event": "logout"},
    )


@router.get("/me", response_model=CurrentUser)
async def me(actor: CurrentActorDep) -> CurrentUser:
    """Return the signed-in user.

    Args:
        actor: the authenticated caller.

    Returns:
        Their account.
    """
    return CurrentUser(
        id=str(actor.user.id),
        email=actor.user.email,
        name=actor.user.name,
        role=actor.user.role,
        active=actor.user.active,
    )
