"""Supabase cloud transport for client-encrypted NEXUS vault objects.

The caller must authenticate with Supabase Auth first. This module never accepts
or transmits the NEXUS master password except to local encryption functions.
"""
from __future__ import annotations

import base64
import hashlib
import os
import re
import uuid
from pathlib import Path

from .crypto import decrypt_bytes, encrypt_bytes


DEFAULT_BUCKET = "nexus-vault-ciphertext"
MAX_IN_MEMORY_UPLOAD_BYTES = 100 * 1024 * 1024


class CloudConfigurationError(ValueError):
    """Raised when the public Supabase project configuration is unsafe."""


class CloudVaultError(RuntimeError):
    """Raised when a cloud vault operation cannot be completed safely."""


def _validate_project_config(url: str, publishable_key: str) -> None:
    if not isinstance(url, str) or not url.strip():
        raise CloudConfigurationError("Supabase project URL is required")
    if not url.startswith("https://"):
        raise CloudConfigurationError("Supabase URL must use HTTPS")
    if not isinstance(publishable_key, str) or not publishable_key.strip():
        raise CloudConfigurationError("Supabase publishable key is required")
    lowered = publishable_key.lower()
    if lowered.startswith("sb_secret_") or "service_role" in lowered:
        raise CloudConfigurationError(
            "A Supabase secret/service-role key must never be used by the desktop app"
        )


def _safe_filename(value: str) -> str:
    if not isinstance(value, str):
        raise CloudVaultError("Encrypted filename metadata is invalid")
    name = value.replace("\\", "/").split("/")[-1]
    if (
        not name
        or name in {".", ".."}
        or name[-1:] in {" ", "."}
        or any(ord(ch) < 32 or ch in '<>:"|?*' for ch in name)
        or re.match(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\\.|$)", name, re.I)
    ):
        raise CloudVaultError("Stored filename is not safe on Windows")
    return name


class SupabaseVaultClient:
    """Authenticated, RLS-scoped client-side encryption gateway.

    Pass a publishable key only. Supabase Auth session is held by the SDK in
    memory; persistent token storage and device authorization are not enabled
    in this first client layer.
    """

    def __init__(
        self,
        project_url: str,
        publishable_key: str,
        bucket: str = DEFAULT_BUCKET,
        client=None,
    ):
        _validate_project_config(project_url, publishable_key)
        if bucket != DEFAULT_BUCKET:
            raise CloudConfigurationError("Unexpected NEXUS ciphertext bucket")
        if client is None:
            try:
                from supabase import create_client
            except ImportError as exc:
                raise CloudConfigurationError(
                    "Install the desktop cloud dependencies before using cloud sync"
                ) from exc
            client = create_client(project_url.rstrip("/"), publishable_key)
        self.client = client
        self.bucket = bucket

    @classmethod
    def from_environment(cls):
        return cls(
            os.environ.get("NEXUS_SUPABASE_URL", ""),
            os.environ.get("NEXUS_SUPABASE_PUBLISHABLE_KEY", ""),
            os.environ.get("NEXUS_SUPABASE_BUCKET", DEFAULT_BUCKET),
        )

    def sign_up(self, email: str, account_password: str):
        if not email or not account_password:
            raise ValueError("Cloud account email and password are required")
        # Account password is only sent to Supabase Auth. It is not a vault key.
        return self.client.auth.sign_up(
            {"email": email.strip(), "password": account_password}
        )

    def sign_in(self, email: str, account_password: str):
        if not email or not account_password:
            raise ValueError("Cloud account email and password are required")
        return self.client.auth.sign_in_with_password(
            {"email": email.strip(), "password": account_password}
        )

    def sign_out(self):
        self.client.auth.sign_out()

    def _user_id(self) -> str:
        try:
            response = self.client.auth.get_user()
            user = getattr(response, "user", None)
            user_id = str(getattr(user, "id", "") or "")
            return str(uuid.UUID(user_id))
        except Exception as exc:
            raise CloudVaultError("A valid Supabase account session is required") from exc

    def create_vault(self, vault_name: str, master_password: str) -> str:
        clean_name = vault_name.strip() if isinstance(vault_name, str) else ""
        if not 1 <= len(clean_name) <= 80:
            raise ValueError("Vault name must contain 1 to 80 characters")
        encrypted_name = base64.b64encode(
            encrypt_bytes(clean_name.encode("utf-8"), master_password)
        ).decode("ascii")
        result = (
            self.client.table("nexus_vaults")
            .insert({"encrypted_name": encrypted_name})
            .execute()
        )
        rows = getattr(result, "data", None) or []
        if len(rows) != 1 or not rows[0].get("id"):
            raise CloudVaultError("Cloud vault creation returned no vault identifier")
        return str(uuid.UUID(rows[0]["id"]))

    def list_vaults(self, master_password: str) -> list[dict]:
        result = (
            self.client.table("nexus_vaults")
            .select("id,encrypted_name,created_at")
            .order("created_at", desc=True)
            .execute()
        )
        output = []
        for row in getattr(result, "data", None) or []:
            try:
                raw = base64.b64decode(row["encrypted_name"], validate=True)
                name = decrypt_bytes(raw, master_password).decode("utf-8")
            except Exception as exc:
                raise CloudVaultError(
                    "Could not authenticate encrypted cloud vault metadata"
                ) from exc
            output.append({"id": row["id"], "name": name, "created_at": row["created_at"]})
        return output

    def upload_file(
        self, vault_id: str, source: str | Path, master_password: str
    ) -> str:
        owner_id = self._user_id()
        vault_id = str(uuid.UUID(vault_id))
        source_path = Path(source).expanduser().resolve(strict=True)
        if not source_path.is_file():
            raise ValueError("Selected source is not a regular file")
        if source_path.stat().st_size > MAX_IN_MEMORY_UPLOAD_BYTES:
            raise CloudVaultError(
                "This initial cloud uploader is limited to 100 MiB. "
                "Streaming encryption and resumable upload are not implemented yet."
            )

        # Encrypt bytes and filename locally before any cloud request.
        ciphertext = encrypt_bytes(source_path.read_bytes(), master_password)
        encrypted_filename = base64.b64encode(
            encrypt_bytes(source_path.name.encode("utf-8"), master_password)
        ).decode("ascii")
        object_id = str(uuid.uuid4())
        storage_path = f"{owner_id}/{vault_id}/{object_id}.nxv"
        digest = hashlib.sha256(ciphertext).hexdigest()

        try:
            self.client.storage.from_(self.bucket).upload(
                storage_path,
                ciphertext,
                {"content-type": "application/octet-stream", "upsert": "false"},
            )
        except Exception as exc:
            raise CloudVaultError("Encrypted cloud upload failed") from exc

        try:
            result = (
                self.client.table("nexus_vault_objects")
                .insert({
                    "vault_id": vault_id,
                    "storage_path": storage_path,
                    "encrypted_filename": encrypted_filename,
                    "ciphertext_size": len(ciphertext),
                    "ciphertext_sha256": digest,
                })
                .execute()
            )
            rows = getattr(result, "data", None) or []
            if len(rows) != 1 or not rows[0].get("id"):
                raise CloudVaultError("Cloud object metadata insert returned no identifier")
            return str(uuid.UUID(rows[0]["id"]))
        except Exception as exc:
            try:
                self.client.storage.from_(self.bucket).remove([storage_path])
            except Exception:
                pass
            if isinstance(exc, CloudVaultError):
                raise
            raise CloudVaultError(
                "Cloud metadata insert failed; orphan cleanup was attempted"
            ) from exc

    def download_file(
        self, object_id: str, destination_dir: str | Path, master_password: str
    ) -> Path:
        owner_id = self._user_id()
        object_id = str(uuid.UUID(object_id))
        result = (
            self.client.table("nexus_vault_objects")
            .select(
                "id,vault_id,storage_path,encrypted_filename,ciphertext_sha256"
            )
            .eq("id", object_id)
            .single()
            .execute()
        )
        row = getattr(result, "data", None)
        if not row:
            raise CloudVaultError("Cloud object was not found")
        expected_prefix = f"{owner_id}/{uuid.UUID(row['vault_id'])}/{object_id}.nxv"
        if row.get("storage_path") != expected_prefix:
            raise CloudVaultError("Cloud object path failed validation")

        try:
            ciphertext = self.client.storage.from_(self.bucket).download(expected_prefix)
            if hashlib.sha256(ciphertext).hexdigest() != row["ciphertext_sha256"]:
                raise CloudVaultError("Downloaded ciphertext SHA-256 does not match metadata")
            plaintext = decrypt_bytes(ciphertext, master_password)
            encrypted_name = base64.b64decode(row["encrypted_filename"], validate=True)
            filename = _safe_filename(decrypt_bytes(encrypted_name, master_password).decode("utf-8"))
        except CloudVaultError:
            raise
        except Exception as exc:
            raise CloudVaultError(
                "Download, integrity verification, or local decryption failed"
            ) from exc

        target_dir = Path(destination_dir).expanduser().resolve()
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / filename
        if target.exists():
            raise FileExistsError("Export destination already exists; choose another folder")
        temporary = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
        try:
            with temporary.open("xb") as stream:
                stream.write(plaintext)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
        return target

    def delete_object(self, object_id: str) -> bool:
        owner_id = self._user_id()
        object_id = str(uuid.UUID(object_id))
        result = (
            self.client.table("nexus_vault_objects")
            .select("id,vault_id,storage_path")
            .eq("id", object_id)
            .single()
            .execute()
        )
        row = getattr(result, "data", None)
        if not row:
            return False
        expected = f"{owner_id}/{uuid.UUID(row['vault_id'])}/{object_id}.nxv"
        if row.get("storage_path") != expected:
            raise CloudVaultError("Cloud object path failed validation")
        try:
            self.client.storage.from_(self.bucket).remove([expected])
            self.client.table("nexus_vault_objects").delete().eq("id", object_id).execute()
        except Exception as exc:
            raise CloudVaultError(
                "Cloud delete was incomplete; check the object and metadata before retrying"
            ) from exc
        return True
