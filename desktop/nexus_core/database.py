"""SQLite persistence layer for NEXUS Vault.

The database stores metadata only. File contents and sensitive names must be
encrypted by the vault service before they are passed to this layer.
"""
from __future__ import annotations

import os
import sqlite3
from pathlib import PurePosixPath
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


SCHEMA_VERSION = 1


class DatabaseError(RuntimeError):
    """Raised when the NEXUS database cannot safely complete an operation."""


class Database:
    def __init__(self, path: str | Path):
        self.path = Path(path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        """Create the initial schema; safe to call each time the app starts."""
        try:
            with self.connection() as db:
                db.execute("PRAGMA journal_mode = WAL")
                db.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS schema_info (
                        singleton_id INTEGER PRIMARY KEY CHECK (singleton_id = 1),
                        version INTEGER NOT NULL
                    );

                    CREATE TABLE IF NOT EXISTS vaults (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        name TEXT NOT NULL,
                        created_at TEXT NOT NULL DEFAULT
                            (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
                        CHECK (length(trim(name)) BETWEEN 1 AND 80)
                    );

                    CREATE TABLE IF NOT EXISTS vault_records (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        vault_id INTEGER NOT NULL REFERENCES vaults(id)
                            ON DELETE CASCADE,
                        storage_name TEXT NOT NULL UNIQUE,
                        encrypted_original_name BLOB NOT NULL,
                        byte_size INTEGER NOT NULL CHECK (byte_size >= 0),
                        created_at TEXT NOT NULL DEFAULT
                            (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
                    );

                    CREATE INDEX IF NOT EXISTS idx_vault_records_vault
                        ON vault_records(vault_id, created_at DESC);

                    CREATE TABLE IF NOT EXISTS audit_events (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        event_type TEXT NOT NULL,
                        detail TEXT NOT NULL DEFAULT '',
                        created_at TEXT NOT NULL DEFAULT
                            (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
                    );

                    CREATE TABLE IF NOT EXISTS app_settings (
                        key TEXT PRIMARY KEY,
                        value TEXT NOT NULL
                    );
                    """
                )
                row = db.execute(
                    "SELECT version FROM schema_info WHERE singleton_id = 1"
                ).fetchone()
                if row is None:
                    db.execute(
                        "INSERT INTO schema_info(singleton_id, version) VALUES(1, ?)",
                        (SCHEMA_VERSION,),
                    )
                elif row["version"] != SCHEMA_VERSION:
                    raise DatabaseError(
                        f"Unsupported database schema version: {row['version']}"
                    )
        except sqlite3.Error as exc:
            raise DatabaseError("Could not initialize the NEXUS database") from exc

    def create_vault(self, name: str) -> int:
        clean_name = name.strip()
        if not 1 <= len(clean_name) <= 80:
            raise ValueError("Vault name must contain 1 to 80 characters")
        with self.connection() as db:
            cursor = db.execute("INSERT INTO vaults(name) VALUES(?)", (clean_name,))
            return int(cursor.lastrowid)

    def list_vaults(self) -> list[dict]:
        with self.connection() as db:
            rows = db.execute(
                "SELECT id, name, created_at FROM vaults ORDER BY id"
            ).fetchall()
            return [dict(row) for row in rows]

    def add_record(
        self,
        vault_id: int,
        storage_name: str,
        encrypted_original_name: bytes,
        byte_size: int,
    ) -> int:
        relative_name = PurePosixPath(storage_name)
        if (
            not storage_name
            or relative_name.is_absolute()
            or "\\" in storage_name
            or any(part in {"", ".", ".."} for part in relative_name.parts)
            or len(relative_name.parts) > 2
        ):
            raise ValueError("Storage name must be a safe relative vault path")
        if not isinstance(encrypted_original_name, bytes) or not encrypted_original_name:
            raise ValueError("Encrypted original name must be non-empty bytes")
        if isinstance(byte_size, bool) or not isinstance(byte_size, int) or byte_size < 0:
            raise ValueError("Byte size must be a non-negative integer")
        with self.connection() as db:
            cursor = db.execute(
                """INSERT INTO vault_records
                   (vault_id, storage_name, encrypted_original_name, byte_size)
                   VALUES (?, ?, ?, ?)""",
                (vault_id, storage_name, encrypted_original_name, byte_size),
            )
            return int(cursor.lastrowid)

    def list_records(self, vault_id: int) -> list[dict]:
        with self.connection() as db:
            rows = db.execute(
                """SELECT id, vault_id, storage_name, encrypted_original_name,
                          byte_size, created_at
                   FROM vault_records WHERE vault_id = ?
                   ORDER BY created_at DESC, id DESC""",
                (vault_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def remove_record(self, record_id: int) -> bool:
        with self.connection() as db:
            cursor = db.execute("DELETE FROM vault_records WHERE id = ?", (record_id,))
            return cursor.rowcount == 1

    def log_event(self, event_type: str, detail: str = "") -> int:
        if not event_type.strip() or len(event_type) > 80:
            raise ValueError("Event type must contain 1 to 80 characters")
        if len(detail) > 500:
            raise ValueError("Event detail must be at most 500 characters")
        with self.connection() as db:
            cursor = db.execute(
                "INSERT INTO audit_events(event_type, detail) VALUES(?, ?)",
                (event_type.strip(), detail),
            )
            return int(cursor.lastrowid)

    def list_events(self, limit: int = 100) -> list[dict]:
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("Limit must be between 1 and 1000")
        with self.connection() as db:
            rows = db.execute(
                """SELECT id, event_type, detail, created_at FROM audit_events
                   ORDER BY id DESC LIMIT ?""",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def set_setting(self, key: str, value: str) -> None:
        if not key or len(key) > 100:
            raise ValueError("Setting key must contain 1 to 100 characters")
        with self.connection() as db:
            db.execute(
                """INSERT INTO app_settings(key, value) VALUES(?, ?)
                   ON CONFLICT(key) DO UPDATE SET value = excluded.value""",
                (key, value),
            )

    def get_setting(self, key: str, default: str | None = None) -> str | None:
        with self.connection() as db:
            row = db.execute(
                "SELECT value FROM app_settings WHERE key = ?", (key,)
            ).fetchone()
            return row["value"] if row else default


def default_database_path() -> Path:
    """Return a per-user writable location, never the install directory."""
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
    else:
        root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    return root / "NEXUS-Vault" / "nexus.sqlite3"
