from pathlib import Path

import pytest

from nexus_core.crypto import (
    VaultCryptoError,
    decrypt_bytes,
    decrypt_file,
    encrypt_bytes,
    encrypt_file,
)


def test_round_trip():
    original = b"NEXUS encrypted vault test payload"
    encrypted = encrypt_bytes(original, "correct horse battery staple")
    assert encrypted != original
    assert decrypt_bytes(encrypted, "correct horse battery staple") == original


def test_each_encryption_uses_fresh_salt_and_nonce():
    first = encrypt_bytes(b"same", "password")
    second = encrypt_bytes(b"same", "password")
    assert first != second
    assert first[4:32] != second[4:32]


def test_wrong_password_fails_closed():
    encrypted = encrypt_bytes(b"secret", "right")
    with pytest.raises(VaultCryptoError):
        decrypt_bytes(encrypted, "wrong")


def test_tampering_fails_closed():
    encrypted = bytearray(encrypt_bytes(b"secret", "password"))
    encrypted[-1] ^= 1
    with pytest.raises(VaultCryptoError):
        decrypt_bytes(bytes(encrypted), "password")


def test_truncated_blob_rejected():
    with pytest.raises(VaultCryptoError):
        decrypt_bytes(b"NXV1", "password")


def test_file_round_trip(tmp_path: Path):
    source = tmp_path / "report.pdf"
    encrypted = tmp_path / "opaque.nxv"
    restored = tmp_path / "restored.pdf"
    source.write_bytes(b"%PDF-1.7 example")
    encrypt_file(source, encrypted, "password")
    assert b"report.pdf" not in encrypted.read_bytes()
    decrypt_file(encrypted, restored, "password")
    assert restored.read_bytes() == source.read_bytes()
