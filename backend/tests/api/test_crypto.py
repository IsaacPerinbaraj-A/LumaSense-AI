"""Identity-vault encryption.

The property that matters: a database dump contains no identifiers. Everything
here exists to keep that true, including the awkward parts — a wrong key must
raise rather than return something plausible, and the same name must not encrypt
to the same ciphertext twice.
"""

from __future__ import annotations

import pytest
from cryptography.fernet import Fernet
from sqlalchemy.dialects import sqlite

from lumasense_api.db.crypto import EncryptedString, VaultKeyError, _cipher, generate_key

pytestmark = pytest.mark.laptop_safe

CHILD_NAME = "Aarav Krishnan"

#: Any dialect will do — EncryptedString ignores it; the signature wants one.
DIALECT = sqlite.dialect()


def _encrypt(value: str) -> str:
    """Encrypt through the column type, as a write would.

    Args:
        value: plaintext.

    Returns:
        The stored ciphertext.
    """
    stored = EncryptedString().process_bind_param(value, DIALECT)
    assert stored is not None
    return stored


def test_round_trip() -> None:
    stored = _encrypt(CHILD_NAME)
    assert EncryptedString().process_result_value(stored, DIALECT) == CHILD_NAME


def test_ciphertext_does_not_contain_the_plaintext() -> None:
    # The whole point: a database dump must not read as names.
    assert CHILD_NAME not in _encrypt(CHILD_NAME)


def test_encryption_is_not_deterministic() -> None:
    # Fernet randomises the IV, so identical names produce different ciphertext.
    # A consequence, tested here so nobody later "optimises" it into an index:
    # encrypted columns cannot be searched or joined on.
    assert _encrypt(CHILD_NAME) != _encrypt(CHILD_NAME)


def test_null_stays_null() -> None:
    assert EncryptedString().process_bind_param(None, DIALECT) is None
    assert EncryptedString().process_result_value(None, DIALECT) is None


def test_unicode_survives_the_round_trip() -> None:
    # Guardian names are recorded in Tamil as often as in English.
    tamil = "மீனா கிருஷ்ணன்"
    assert EncryptedString().process_result_value(_encrypt(tamil), DIALECT) == tamil


def test_a_wrong_key_raises_rather_than_returning_a_plausible_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    stored = _encrypt(CHILD_NAME)
    _cipher.cache_clear()
    monkeypatch.setenv("LUMASENSE_IDENTITY_VAULT_KEY", generate_key())
    from lumasense_api.settings import get_settings

    get_settings.cache_clear()
    try:
        with pytest.raises(VaultKeyError, match="could not be decrypted"):
            EncryptedString().process_result_value(stored, DIALECT)
    finally:
        get_settings.cache_clear()
        _cipher.cache_clear()


def test_tampered_ciphertext_is_rejected() -> None:
    # Fernet authenticates, so a flipped byte fails rather than decrypting to
    # a different name.
    stored = _encrypt(CHILD_NAME)
    tampered = stored[:-4] + ("AAAA" if not stored.endswith("AAAA") else "BBBB")
    with pytest.raises(VaultKeyError):
        EncryptedString().process_result_value(tampered, DIALECT)


def test_a_missing_key_fails_loudly(monkeypatch: pytest.MonkeyPatch) -> None:
    _cipher.cache_clear()
    monkeypatch.setenv("LUMASENSE_IDENTITY_VAULT_KEY", "")
    from lumasense_api.settings import get_settings

    get_settings.cache_clear()
    try:
        with pytest.raises(VaultKeyError, match="not set"):
            _encrypt(CHILD_NAME)
    finally:
        get_settings.cache_clear()
        _cipher.cache_clear()


def test_key_rotation_reads_ciphertext_written_with_the_old_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Rotation should be a configuration change plus a re-encryption pass, not
    # an outage. Old key second, new key first.
    old_key = generate_key()
    _cipher.cache_clear()
    monkeypatch.setenv("LUMASENSE_IDENTITY_VAULT_KEY", old_key)
    from lumasense_api.settings import get_settings

    get_settings.cache_clear()
    written_with_old = _encrypt(CHILD_NAME)

    new_key = Fernet.generate_key().decode("ascii")
    _cipher.cache_clear()
    monkeypatch.setenv("LUMASENSE_IDENTITY_VAULT_KEY", f"{new_key},{old_key}")
    get_settings.cache_clear()
    try:
        assert EncryptedString().process_result_value(written_with_old, DIALECT) == CHILD_NAME
        # New writes use the first key.
        assert EncryptedString().process_result_value(_encrypt(CHILD_NAME), DIALECT) == CHILD_NAME
    finally:
        get_settings.cache_clear()
        _cipher.cache_clear()


def test_generated_keys_are_valid_fernet_keys() -> None:
    Fernet(generate_key().encode("ascii"))
