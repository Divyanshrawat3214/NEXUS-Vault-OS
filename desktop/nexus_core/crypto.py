"""Authenticated file encryption primitives for NEXUS Vault.

The encrypted blob contains no original filename or plaintext metadata.
Key material is derived from the user's master password with scrypt.
"""
from __future__ import annotations

import os
import secrets
import struct
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

MAGIC = b"NXV1"
SALT_SIZE = 16
NONCE_SIZE = 12
KEY_SIZE = 32
# Header: magic (4), salt (16), nonce (12)
HEADER = struct.Struct(">4s16s12s")
SCRYPT_N = 2**15
SCRYPT_R = 8
SCRYPT_P = 1


class VaultCryptoError(Exception):
    """Raised when encrypted data is invalid or cannot be authenticated."""


def derive_key(password: str, salt: bytes) -> bytes:
    if not isinstance(password, str) or not password:
        raise ValueError("Master password must not be empty")
    if len(salt) != SALT_SIZE:
        raise ValueError("Invalid salt length")
    return Scrypt(salt=salt, length=KEY_SIZE, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P).derive(
        password.encode("utf-8")
    )


def encrypt_bytes(plaintext: bytes, password: str) -> bytes:
    if not isinstance(plaintext, bytes):
        raise TypeError("plaintext must be bytes")
    salt = secrets.token_bytes(SALT_SIZE)
    nonce = secrets.token_bytes(NONCE_SIZE)
    key = derive_key(password, salt)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, MAGIC)
    return HEADER.pack(MAGIC, salt, nonce) + ciphertext


def decrypt_bytes(blob: bytes, password: str) -> bytes:
    if not isinstance(blob, bytes) or len(blob) < HEADER.size + 16:
        raise VaultCryptoError("Encrypted file is truncated or invalid")
    magic, salt, nonce = HEADER.unpack(blob[: HEADER.size])
    if magic != MAGIC:
        raise VaultCryptoError("Unrecognized encrypted file format")
    try:
        return AESGCM(derive_key(password, salt)).decrypt(
            nonce, blob[HEADER.size :], MAGIC
        )
    except (InvalidTag, ValueError) as exc:
        # InvalidTag and malformed key material must fail closed.
        raise VaultCryptoError("Authentication failed: wrong password or damaged file") from exc


def encrypt_file(source: Path, destination: Path, password: str) -> None:
    source = Path(source)
    destination = Path(destination)
    if source.resolve() == destination.resolve():
        raise ValueError("Source and destination must be different")
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = encrypt_bytes(source.read_bytes(), password)
    _atomic_write(destination, payload)


def decrypt_file(source: Path, destination: Path, password: str) -> None:
    source = Path(source)
    destination = Path(destination)
    if source.resolve() == destination.resolve():
        raise ValueError("Source and destination must be different")
    plaintext = decrypt_bytes(source.read_bytes(), password)
    destination.parent.mkdir(parents=True, exist_ok=True)
    _atomic_write(destination, plaintext)


def _atomic_write(destination: Path, data: bytes) -> None:
    destination = Path(destination)
    temporary = destination.with_name(f".{destination.name}.{secrets.token_hex(8)}.tmp")
    try:
        with temporary.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, destination)
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
