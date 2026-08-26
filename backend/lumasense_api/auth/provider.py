"""The authentication seam.

The build specification requires JWT to sit behind an interface so that
Keycloak or an institutional OIDC provider can replace it without touching a
route. NIEPMD is a government institute; single sign-on is a plausible
requirement later, and retrofitting it through scattered token handling is the
kind of change that goes wrong.

So: everything outside this package asks :class:`AuthProvider` for a principal
and never learns that a token exists.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

import jwt

from lumasense_shared import Role

#: Access tokens are short. A stolen one is only useful until it expires, and
#: the refresh token is what carries the long-lived grant.
ACCESS_TOKEN_TTL = timedelta(minutes=30)
REFRESH_TOKEN_TTL = timedelta(days=7)

#: HMAC with a shared secret. Asymmetric signing would matter if a third party
#: had to verify tokens without being able to mint them; here the only verifier
#: is the service that issues them.
ALGORITHM = "HS256"

#: Distinguishes the two token kinds. Without it, a refresh token would be
#: accepted as an access token — it is, after all, a validly signed JWT from
#: the same issuer — which would hand a seven-day credential to anything that
#: only ever should have had thirty minutes.
ACCESS_TOKEN_TYPE = "access"  # noqa: S105  a claim value, not a credential
REFRESH_TOKEN_TYPE = "refresh"  # noqa: S105


class AuthError(Exception):
    """Authentication failed.

    Carries no detail about *why* on purpose: the caller turns this into one
    response for every failure mode.
    """


@dataclass(frozen=True, slots=True)
class Principal:
    """Who is making a request, as the API layer sees them."""

    user_id: uuid.UUID
    email: str
    role: Role


@dataclass(frozen=True, slots=True)
class TokenPair:
    """An issued access and refresh token."""

    access_token: str
    refresh_token: str
    expires_in: int
    token_type: str = "bearer"  # noqa: S105  a type name, not a credential


class AuthProvider(Protocol):
    """What the API needs from an authentication mechanism."""

    def issue(self, principal: Principal) -> TokenPair:
        """Mint a token pair for a principal.

        Args:
            principal: the authenticated user.

        Returns:
            The issued tokens.
        """
        ...

    def verify_access(self, token: str) -> Principal:
        """Resolve an access token to a principal.

        Args:
            token: the bearer token.

        Returns:
            The principal it identifies.

        Raises:
            AuthError: if the token is invalid, expired, or of the wrong kind.
        """
        ...

    def verify_refresh(self, token: str) -> Principal:
        """Resolve a refresh token to a principal.

        Args:
            token: the refresh token.

        Returns:
            The principal it identifies.

        Raises:
            AuthError: if the token is invalid, expired, or of the wrong kind.
        """
        ...


class JwtAuthProvider:
    """Stateless JWT authentication.

    Chosen for P3 because it needs no session store, which keeps Redis out of
    the critical path for signing in. The cost is that a token cannot be
    revoked before it expires — hence the short access lifetime, and why P12's
    deployment notes call for a denylist if that becomes insufficient.
    """

    def __init__(self, secret: str, *, issuer: str = "lumasense-api") -> None:
        if len(secret) < 32:
            message = "the JWT secret must be at least 32 characters"
            raise ValueError(message)
        self._secret = secret
        self._issuer = issuer

    def issue(self, principal: Principal) -> TokenPair:
        """Mint a token pair.

        Args:
            principal: the authenticated user.

        Returns:
            The issued tokens.
        """
        now = datetime.now(UTC)
        return TokenPair(
            access_token=self._encode(principal, ACCESS_TOKEN_TYPE, now, ACCESS_TOKEN_TTL),
            refresh_token=self._encode(principal, REFRESH_TOKEN_TYPE, now, REFRESH_TOKEN_TTL),
            expires_in=int(ACCESS_TOKEN_TTL.total_seconds()),
        )

    def verify_access(self, token: str) -> Principal:
        """Resolve an access token.

        Args:
            token: the bearer token.

        Returns:
            The principal it identifies.

        Raises:
            AuthError: if the token is not a valid, unexpired access token.
        """
        return self._decode(token, ACCESS_TOKEN_TYPE)

    def verify_refresh(self, token: str) -> Principal:
        """Resolve a refresh token.

        Args:
            token: the refresh token.

        Returns:
            The principal it identifies.

        Raises:
            AuthError: if the token is not a valid, unexpired refresh token.
        """
        return self._decode(token, REFRESH_TOKEN_TYPE)

    def _encode(
        self,
        principal: Principal,
        token_type: str,
        now: datetime,
        ttl: timedelta,
    ) -> str:
        """Build one signed token.

        Args:
            principal: the subject.
            token_type: access or refresh.
            now: issue time.
            ttl: how long it lives.

        Returns:
            The encoded JWT.
        """
        claims: dict[str, Any] = {
            "sub": str(principal.user_id),
            "email": principal.email,
            "role": principal.role.value,
            "typ": token_type,
            "iss": self._issuer,
            "iat": int(now.timestamp()),
            "exp": int((now + ttl).timestamp()),
            # A unique id per token, so a future denylist has something to name.
            "jti": str(uuid.uuid4()),
        }
        return jwt.encode(claims, self._secret, algorithm=ALGORITHM)

    def _decode(self, token: str, expected_type: str) -> Principal:
        """Verify a token and extract its principal.

        Args:
            token: the encoded JWT.
            expected_type: the token kind this call will accept.

        Returns:
            The principal.

        Raises:
            AuthError: if verification fails for any reason.
        """
        try:
            claims = jwt.decode(
                token,
                self._secret,
                algorithms=[ALGORITHM],
                issuer=self._issuer,
                options={"require": ["exp", "iat", "sub", "iss"]},
            )
        except jwt.PyJWTError as error:
            raise AuthError from error

        if claims.get("typ") != expected_type:
            # A refresh token presented as a bearer token, or the reverse.
            raise AuthError

        try:
            return Principal(
                user_id=uuid.UUID(str(claims["sub"])),
                email=str(claims["email"]),
                role=Role(str(claims["role"])),
            )
        except (KeyError, ValueError) as error:
            raise AuthError from error
