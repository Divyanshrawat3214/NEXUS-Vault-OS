"""Encrypted file operations coordinating crypto, storage and SQLite metadata."""
from __future__ import annotations

import os
import secrets
from pathlib import Path

from .crypto import decrypt_bytes, decrypt_file, encrypt_bytes, encrypt_file
from .database import Database


class VaultServiceError(RuntimeError):
    """Raised when a vault file operation cannot be completed safely."""


class VaultService:
    def __init__(self, database: Database, storage_root: str | Path):
        self.database = database
        self.storage_root = Path(storage_root).expanduser().resolve()
        self.storage_root.mkdir(parents=True, exist_ok=True)

    def _vault_dir(self, vault_id: int) -> Path:
        if isinstance(vault_id, bool) or not isinstance(vault_id, int) or vault_id < 1:
            raise ValueError("Invalid vault identifier")
        path = (self.storage_root / f"vault-{vault_id}").resolve()
        if path.parent != self.storage_root:
            raise VaultServiceError("Invalid vault storage path")
        return path

    def import_file(self, vault_id: int, source: str | Path, password: str) -> int:
        source_path = Path(source).expanduser().resolve(strict=True)
        if not source_path.is_file():
            raise ValueError("Selected source is not a regular file")
        vault_dir = self._vault_dir(vault_id)
        vault_dir.mkdir(parents=True, exist_ok=True)
        storage_name = f"{secrets.token_hex(24)}.nxv"
        encrypted_path = vault_dir / storage_name
        encrypted_name = encrypt_bytes(source_path.name.encode("utf-8"), password)
        try:
            encrypt_file(source_path, encrypted_path, password)
            record_id = self.database.add_record(
                vault_id,
                f"vault-{vault_id}/{storage_name}",
                encrypted_name,
                source_path.stat().st_size,
            )
        except Exception:
            encrypted_path.unlink(missing_ok=True)
            raise
        self.database.log_event("file.imported", f"Encrypted file record {record_id}")
        return record_id

    def list_files(self, vault_id: int, password: str) -> list[dict]:
        result = []
        for record in self.database.list_records(vault_id):
            encrypted_name = record["encrypted_original_name"]
            try:
                name = decrypt_bytes(encrypted_name, password).decode("utf-8")
            except (UnicodeError, ValueError) as exc:
                raise VaultServiceError("Stored filename metadata is invalid") from exc
            result.append({
                "id": record["id"],
                "name": name,
                "size": record["byte_size"],
                "created_at": record["created_at"],
            })
        return result

    def export_file(
        self, record_id: int, destination: str | Path, password: str
    ) -> Path:
        record = self._get_record(record_id)
        destination_path = Path(destination).expanduser().resolve()
        source_path = self._resolve_storage_name(record["storage_name"])
        try:
            decrypt_file(source_path, destination_path, password)
        except Exception:
            # Never leave a partial plaintext export behind.
            destination_path.unlink(missing_ok=True)
            raise
        self.database.log_event("file.exported", f"Encrypted file record {record_id}")
        return destination_path

    def export_with_original_name(
        self, record_id: int, destination_dir: str | Path, password: str
    ) -> Path:
        record = self._get_record(record_id)
        try:
            original_name = decrypt_bytes(
                record["encrypted_original_name"], password
            ).decode("utf-8")
        except Exception as exc:
            raise VaultServiceError("Could not authenticate stored filename") from exc
        # Only the basename is ever used; encrypted metadata is untrusted input.
        safe_name = Path(original_name).name
        if not safe_name or safe_name in {".", ".."}:
            raise VaultServiceError("Stored filename is unsafe")
        return self.export_file(
            record_id, Path(destination_dir).expanduser().resolve() / safe_name, password
        )

    def delete_file(self, record_id: int) -> bool:
        record = self._get_record(record_id)
        encrypted_path = self._resolve_storage_name(record["storage_name"])
        # SSDs and copy-on-write filesystems cannot guarantee physical erasure.
        # Remove the encrypted blob and its metadata; do not claim secure overwrite.
        removed = self.database.remove_record(record_id)
        if removed:
            try:
                encrypted_path.unlink(missing_ok=True)
            except OSError as exc:
                raise VaultServiceError(
                    "Metadata removed but encrypted blob could not be deleted"
                ) from exc
            self.database.log_event("file.deleted", f"Encrypted file record {record_id}")
        return removed

    def _get_record(self, record_id: int) -> dict:
        if isinstance(record_id, bool) or not isinstance(record_id, int) or record_id < 1:
            raise ValueError("Invalid file record identifier")
        with self.database.connection() as db:
            row = db.execute(
                """SELECT id, vault_id, storage_name, encrypted_original_name,
                          byte_size, created_at
                   FROM vault_records WHERE id = ?""",
                (record_id,),
            ).fetchone()
        if row is None:
            raise VaultServiceError("File record does not exist")
        return dict(row)

    def _resolve_storage_name(self, stored_name: str) -> Path:
        candidate = (self.storage_root / stored_name).resolve()
        if candidate == self.storage_root or self.storage_root not in candidate.parents:
            raise VaultServiceError("Stored file path is outside the vault storage root")
        return candidate
