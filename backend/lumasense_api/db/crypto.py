"""Application-layer encryption for the identity vault.

The database is hosted (``docs/DATABASE_DECISION.md``), so direct identifiers are
encrypted **before** they leave this process. A full compromise of the hosted
database yields pseudonymous clinical data — ratings, capability flags, model
outputs — and nothing that names a child.

Fernet is AES-128-CBC with an HMAC-SHA256 authentication tag, so a tampered
ciphertext is rejected rather than silently decrypted to garbage.

Two consequences are accepted deliberately:

* **Ciphertext is not searchable.** Fernet randomises the IV, so the same name
  encrypts differently every time. Vault rows are read by ``participant_id``,
  which is how the API uses them.
* **Losing the key loses the identifiers.** Clinical data survives; the ability
  to say which child it belongs to does not. The key must be backed up
  independently of any database backup, or the two are lost together.
"""

from __future__ import annotations

from functools import lru_cache

import sqlalchemy as sa
from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from sqlalchemy.engine.interfaces import Dialect
from sqlalchemy.types import TypeDecorator

from lumasense_api.settings import get_settings


class VaultKeyError(RuntimeError):
    """The identity-vault key is missing, malformed, or does not fit the data."""


def generate_key() -> str:
    """Generate a new Fernet key.

    Returns:
        A base64url-encoded 32-byte key, safe to place in ``.env``.
    """
    return Fernet.generate_key().decode("ascii")


@lru_cache(maxsize=1)
def _cipher() -> MultiFernet:
    """Build the cipher from the configured key or keys.

    ``LUMASENSE_IDENTITY_VAULT_KEY`` may hold several comma-separated keys. The
    first encrypts; all of them decrypt. That is what makes key rotation a
    configuration change followed by a re-encryption pass, rather than an outage.

    Returns:
        The configured :class:`~cryptography.fernet.MultiFernet`.

    Raises:
        VaultKeyError: if no key is configured, or one is malformed.
    """
    secret = get_settings().identity_vault_key
    raw = secret.get_secret_value().strip() if secret is not None else ""
    if not raw:
        message = (
            "LUMASENSE_IDENTITY_VAULT_KEY is not set, so identifiers cannot be "
            "encrypted or read. Generate one with:\n"
            '  python -c "from lumasense_api.db.crypto import generate_key; print(generate_key())"'
        )
        raise VaultKeyError(message)

    try:
        keys = [Fernet(part.strip().encode("ascii")) for part in raw.split(",") if part.strip()]
    except (ValueError, TypeError) as error:
        message = "LUMASENSE_IDENTITY_VAULT_KEY is malformed; expected base64url 32-byte keys"
        raise VaultKeyError(message) from error

    return MultiFernet(keys)


class EncryptedString(TypeDecorator[str]):
    """A text column encrypted at rest with the identity-vault key.

    Stored as ASCII ciphertext, so the column is portable across PostgreSQL and
    SQLite and legible to no one holding only a database dump.
    """

    impl = sa.Text
    cache_ok = True

    def process_bind_param(self, value: str | None, dialect: Dialect) -> str | None:
        """Encrypt on the way in.

        Args:
            value: plaintext, or ``None``.
            dialect: the active dialect; unused.

        Returns:
            Ciphertext, or ``None`` when the value was ``None``.
        """
        del dialect
        if value is None:
            return None
        return _cipher().encrypt(value.encode("utf-8")).decode("ascii")

    def process_result_value(self, value: str | None, dialect: Dialect) -> str | None:
        """Decrypt on the way out.

        Args:
            value: ciphertext, or ``None``.
            dialect: the active dialect; unused.

        Returns:
            Plaintext, or ``None`` when the column was ``NULL``.

        Raises:
            VaultKeyError: if the configured key cannot read this ciphertext,
                which means the wrong key is loaded or the row was tampered
                with. Failing loudly beats returning a plausible wrong name.
        """
        del dialect
        if value is None:
            return None
        try:
            return _cipher().decrypt(value.encode("ascii")).decode("utf-8")
        except InvalidToken as error:
            message = (
                "An identity-vault row could not be decrypted with the configured "
                "key. Either LUMASENSE_IDENTITY_VAULT_KEY is wrong, or the row was "
                "written with a key that has since been dropped from rotation."
            )
            raise VaultKeyError(message) from error
