"""Master-password authentication and in-memory session management."""
from __future__ import annotations

import hmac
import sqlite3
import secrets
import time
from dataclasses import dataclass

from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

from .database import Database


_SALT_BYTES = 16
_KEY_BYTES = 32
_SCRYPT_N = 2**15
_SCRYPT_R = 8
_SCRYPT_P = 1


class AuthenticationError(RuntimeError):
    """Raised when authentication setup or verification cannot proceed."""


@dataclass(frozen=True)
class Session:
    token: str
    created_at: float
    expires_at: float


class AuthManager:
    """One local master credential; sessions are never persisted to disk."""

    def __init__(
        self,
        database: Database,
        session_timeout_seconds: int = 900,
        max_failed_attempts: int = 5,
        lockout_seconds: int = 60,
        clock=time.time,
    ):
        if session_timeout_seconds < 60:
            raise ValueError("Session timeout must be at least 60 seconds")
        if max_failed_attempts < 1 or lockout_seconds < 1:
            raise ValueError("Invalid lockout configuration")
        self.database = database
        self.session_timeout_seconds = session_timeout_seconds
        self.max_failed_attempts = max_failed_attempts
        self.lockout_seconds = lockout_seconds
        self._clock = clock
        self._sessions: dict[str, Session] = {}
        with self.database.connection() as db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS master_credential (
                    singleton_id INTEGER PRIMARY KEY CHECK(singleton_id = 1),
                    salt BLOB NOT NULL,
                    verifier BLOB NOT NULL,
                    failed_attempts INTEGER NOT NULL DEFAULT 0,
                    locked_until REAL NOT NULL DEFAULT 0
                )
                """
            )

    @staticmethod
    def _derive(password: str, salt: bytes) -> bytes:
        return Scrypt(
            salt=salt, length=_KEY_BYTES, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P
        ).derive(password.encode("utf-8"))

    def is_configured(self) -> bool:
        with self.database.connection() as db:
            return db.execute(
                "SELECT 1 FROM master_credential WHERE singleton_id = 1"
            ).fetchone() is not None

    def configure_master_password(self, password: str) -> None:
        if not isinstance(password, str) or len(password) < 10:
            raise ValueError("Master password must be at least 10 characters")
        if len(password) > 1024:
            raise ValueError("Master password is too long")
        salt = secrets.token_bytes(_SALT_BYTES)
        verifier = self._derive(password, salt)
        if self.is_configured():
            raise AuthenticationError("A master password is already configured")
        with self.database.connection() as db:
            try:
                db.execute(
                    """INSERT INTO master_credential(singleton_id, salt, verifier)
                       VALUES(1, ?, ?)""",
                    (salt, verifier),
                )
            except sqlite3.IntegrityError as exc:
                raise AuthenticationError(
                    "A master password is already configured"
                ) from exc

    def authenticate(self, password: str) -> Session:
        now = self._clock()
        valid = False
        with self.database.connection() as db:
            row = db.execute(
                """SELECT salt, verifier, failed_attempts, locked_until
                   FROM master_credential WHERE singleton_id = 1"""
            ).fetchone()
            if row is None:
                raise AuthenticationError("Master password has not been configured")
            if row["locked_until"] > now:
                raise AuthenticationError("Authentication temporarily locked")
            try:
                candidate = self._derive(password, row["salt"])
            except (AttributeError, TypeError, UnicodeError, ValueError):
                candidate = b"\x00" * _KEY_BYTES
            valid = hmac.compare_digest(candidate, row["verifier"])
            if not valid:
                failures = row["failed_attempts"] + 1
                locked_until = (
                    now + self.lockout_seconds
                    if failures >= self.max_failed_attempts
                    else 0
                )
                db.execute(
                    """UPDATE master_credential
                       SET failed_attempts = ?, locked_until = ?
                       WHERE singleton_id = 1""",
                    (0 if locked_until else failures, locked_until),
                )
            else:
                db.execute(
                    """UPDATE master_credential
                       SET failed_attempts = 0, locked_until = 0
                       WHERE singleton_id = 1"""
                )
        if not valid:
            raise AuthenticationError("Incorrect master password")
        token = secrets.token_urlsafe(32)
        session = Session(
            token=token,
            created_at=now,
            expires_at=now + self.session_timeout_seconds,
        )
        self._sessions[token] = session
        return session

    def is_session_valid(self, token: str | None) -> bool:
        if not token:
            return False
        session = self._sessions.get(token)
        if session is None:
            return False
        if self._clock() >= session.expires_at:
            self._sessions.pop(token, None)
            return False
        return True

    def logout(self, token: str | None) -> None:
        if token:
            self._sessions.pop(token, None)

    def invalidate_all_sessions(self) -> None:
        self._sessions.clear()
