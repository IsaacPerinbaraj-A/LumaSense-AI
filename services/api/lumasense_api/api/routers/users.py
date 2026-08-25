"""User administration and the audit log.

Accounts are provisioned by an administrator; there is no self-signup. Every
account belongs to a named person at NIEPMD or to a consenting guardian, and
both relationships are established offline before anyone types an address here.
"""

from __future__ import annotations

from typing import Annotated

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.exc import IntegrityError

from lumasense_api.api.deps import AdminDep, CurrentActorDep, SessionDep, client_ip
from lumasense_api.api.errors import ApiError
from lumasense_api.auth import hash_password, verify_password
from lumasense_api.db.models import AuditLogEntry as AuditLogRow
from lumasense_api.db.models import User
from lumasense_api.schemas.common import PageParams, Paginated
from lumasense_api.schemas.users import (
    AuditLogEntry,
    PasswordChange,
    UserCreate,
    UserSummary,
    UserUpdate,
)
from lumasense_api.services import audit
from lumasense_shared import Role
from lumasense_shared.generated.constants import AuditAction

router = APIRouter(tags=["admin"])


def _summary(user: User) -> UserSummary:
    """Build the response view of a user.

    Args:
        user: the database row.

    Returns:
        The summary. Never includes the password hash.
    """
    return UserSummary(
        id=str(user.id),
        email=user.email,
        name=user.name,
        role=user.role,
        active=user.active,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
    )


@router.get("/admin/users", response_model=Paginated[UserSummary])
async def list_users(
    actor: AdminDep,
    session: SessionDep,
    page: Annotated[PageParams, Depends()],
    role: Role | None = None,
    active: bool | None = None,
) -> Paginated[UserSummary]:
    """List accounts.

    Args:
        actor: the authenticated administrator.
        session: database session.
        page: pagination parameters.
        role: restrict to one role.
        active: restrict to active or deactivated accounts.

    Returns:
        One page of accounts.
    """
    del actor
    query = sa.select(User)
    if role is not None:
        query = query.where(User.role == role)
    if active is not None:
        query = query.where(User.active.is_(active))

    total = (
        await session.execute(sa.select(sa.func.count()).select_from(query.subquery()))
    ).scalar_one()
    rows = (
        (
            await session.execute(
                query.order_by(User.email).offset(page.offset).limit(page.page_size)
            )
        )
        .scalars()
        .all()
    )
    return Paginated[UserSummary](
        items=[_summary(row) for row in rows],
        total=int(total),
        page=page.page,
        page_size=page.page_size,
    )


@router.post("/admin/users", response_model=UserSummary, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: UserCreate,
    actor: AdminDep,
    request: Request,
    session: SessionDep,
) -> UserSummary:
    """Provision an account.

    Args:
        payload: the new account.
        actor: the authenticated administrator.
        request: the incoming request.
        session: database session.

    Returns:
        The created account.

    Raises:
        ApiError: 409 if the address is already registered.
    """
    user = User(
        email=payload.email,
        name=payload.name,
        role=payload.role,
        password_hash=hash_password(payload.password),
        active=True,
    )
    session.add(user)

    await audit.record(
        session,
        action=AuditAction.USER_CREATE,
        user_id=actor.id,
        user_email=actor.user.email,
        entity_type="user",
        entity_id=payload.email,
        ip=client_ip(request),
        detail={"role": payload.role.value},
    )

    try:
        await session.flush()
    except IntegrityError as error:
        raise ApiError(status_code=409, detail="email_taken") from error

    return _summary(user)


@router.patch("/admin/users/{user_id}", response_model=UserSummary)
async def update_user(
    user_id: str,
    payload: UserUpdate,
    actor: AdminDep,
    request: Request,
    session: SessionDep,
) -> UserSummary:
    """Change an account's name, role, or active state.

    Args:
        user_id: the account's id.
        payload: the changes.
        actor: the authenticated administrator.
        request: the incoming request.
        session: database session.

    Returns:
        The updated account.

    Raises:
        ApiError: 404 if no such account; 409 if an administrator tries to
            deactivate or demote themselves.
    """
    user = (
        await session.execute(sa.select(User).where(User.id == _as_uuid(user_id)))
    ).scalar_one_or_none()
    if user is None:
        raise ApiError(status_code=404, detail="user_not_found")

    # An administrator locking themselves out is recoverable only by direct
    # database access, which on a hosted database means a support ticket.
    if user.id == actor.id and (payload.active is False or payload.role not in (None, Role.ADMIN)):
        raise ApiError(status_code=409, detail="cannot_demote_self")

    changed: list[str] = []
    if payload.name is not None and payload.name != user.name:
        user.name = payload.name
        changed.append("name")
    if payload.role is not None and payload.role != user.role:
        user.role = payload.role
        changed.append("role")
    if payload.active is not None and payload.active != user.active:
        user.active = payload.active
        changed.append("active")

    await audit.record(
        session,
        action=AuditAction.USER_DEACTIVATE if payload.active is False else AuditAction.USER_UPDATE,
        user_id=actor.id,
        user_email=actor.user.email,
        entity_type="user",
        entity_id=user.email,
        ip=client_ip(request),
        detail={"changed": changed},
    )
    await session.flush()
    return _summary(user)


@router.post("/auth/password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(
    payload: PasswordChange,
    actor: CurrentActorDep,
    request: Request,
    session: SessionDep,
) -> None:
    """Change your own password.

    The current password is required even though the caller is authenticated:
    it stops an unattended session on a shared clinical workstation from being
    turned into permanent access.

    Args:
        payload: the current and new passwords.
        actor: the authenticated caller.
        request: the incoming request.
        session: database session.

    Raises:
        ApiError: 401 if the current password is wrong.
    """
    if not verify_password(payload.current_password, actor.user.password_hash):
        await audit.record(
            session,
            action=AuditAction.LOGIN_FAILED,
            user_id=actor.id,
            user_email=actor.user.email,
            entity_type="user",
            entity_id=actor.user.email,
            ip=client_ip(request),
            detail={"reason": "password_change_rejected"},
        )
        # As in login: the raise rolls the transaction back, so the audit entry
        # is committed first or it never existed.
        await session.commit()
        raise ApiError(status_code=401, detail="invalid_credentials")

    actor.user.password_hash = hash_password(payload.new_password)
    await audit.record(
        session,
        action=AuditAction.PASSWORD_RESET,
        user_id=actor.id,
        user_email=actor.user.email,
        entity_type="user",
        entity_id=actor.user.email,
        ip=client_ip(request),
        detail={"self_service": True},
    )


@router.get("/admin/audit", response_model=Paginated[AuditLogEntry])
async def list_audit_log(
    actor: AdminDep,
    session: SessionDep,
    page: Annotated[PageParams, Depends()],
    action: str | None = None,
    entity_id: Annotated[str | None, Query(max_length=64)] = None,
) -> Paginated[AuditLogEntry]:
    """Read the audit log, newest first.

    Args:
        actor: the authenticated administrator.
        session: database session.
        page: pagination parameters.
        action: restrict to one action.
        entity_id: restrict to one participant code or address.

    Returns:
        One page of entries.
    """
    del actor
    query = sa.select(AuditLogRow)
    if action:
        query = query.where(AuditLogRow.action == action)
    if entity_id:
        query = query.where(AuditLogRow.entity_id == entity_id)

    total = (
        await session.execute(sa.select(sa.func.count()).select_from(query.subquery()))
    ).scalar_one()
    rows = (
        (
            await session.execute(
                query.order_by(AuditLogRow.at.desc()).offset(page.offset).limit(page.page_size)
            )
        )
        .scalars()
        .all()
    )
    return Paginated[AuditLogEntry](
        items=[
            AuditLogEntry(
                id=str(row.id),
                user_email=row.user_email,
                action=str(row.action),
                entity_type=row.entity_type,
                entity_id=row.entity_id,
                ip=row.ip,
                at=row.at,
            )
            for row in rows
        ],
        total=int(total),
        page=page.page,
        page_size=page.page_size,
    )


def _as_uuid(value: str) -> object:
    """Parse a path parameter as a UUID.

    Args:
        value: the raw path segment.

    Returns:
        The parsed UUID.

    Raises:
        ApiError: 404 rather than 422 for a malformed id — a caller probing
            with nonsense learns "no such thing", not "that was the wrong
            shape", which is one fewer signal.
    """
    import uuid

    try:
        return uuid.UUID(value)
    except ValueError as error:
        raise ApiError(status_code=404, detail="user_not_found") from error
