"""Password hashing.

Argon2id, the winner of the Password Hashing Competition and what OWASP
recommends for new systems. Parameters are the library defaults, which track
current guidance; pinning our own would freeze them at whatever was reasonable
the day this was written.

Nothing here ever returns or logs a password.
"""

from __future__ import annotations

import contextlib

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

#: One hasher for the process. Constructing it is cheap; hashing is deliberately
#: not, which is the point.
_HASHER = PasswordHasher()

#: Verified against when no user matched, so that a wrong email and a wrong
#: password take the same time. Without this, response latency alone reveals
#: which staff accounts exist — a timing oracle no error-message discipline can
#: close. The value is a real Argon2 hash of a string nobody knows.
_DUMMY_HASH = _HASHER.hash("lumasense-no-such-user")


def hash_password(password: str) -> str:
    """Hash a password for storage.

    Args:
        password: the plaintext password.

    Returns:
        An Argon2id hash, including its parameters and salt.
    """
    return _HASHER.hash(password)


def verify_password(password: str, stored_hash: str | None) -> bool:
    """Check a password against a stored hash.

    Args:
        password: the plaintext offered at login.
        stored_hash: the hash on the user row, or ``None`` when no user matched.

    Returns:
        True if the password matches. ``None`` for ``stored_hash`` always
        returns False, but only after doing the same work a real check would.
    """
    if stored_hash is None:
        # Burn the same time rather than returning early. The failure is the
        # expected outcome and carries no information worth logging.
        with contextlib.suppress(VerifyMismatchError, VerificationError, InvalidHashError):
            _HASHER.verify(_DUMMY_HASH, password)
        return False

    try:
        _HASHER.verify(stored_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False
    return True


def needs_rehash(stored_hash: str) -> bool:
    """Whether a stored hash was made with weaker parameters than current.

    Lets a successful login transparently upgrade an old hash, so raising the
    cost factor later does not require a password reset for everyone.

    Args:
        stored_hash: the hash on the user row.

    Returns:
        True if the hash should be replaced.
    """
    try:
        return _HASHER.check_needs_rehash(stored_hash)
    except InvalidHashError:
        return True
