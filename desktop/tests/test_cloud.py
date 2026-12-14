from __future__ import annotations

import base64
import hashlib
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

from nexus_core.cloud import (
    CloudConfigurationError,
    CloudVaultError,
    SupabaseVaultClient,
)
from nexus_core.crypto import decrypt_bytes


USER_ID = str(uuid.uuid4())
VAULT_ID = str(uuid.uuid4())
OBJECT_ID = str(uuid.uuid4())


class Query:
    def __init__(self, client, table):
        self.client = client
        self.table = table
        self.payload = None
        self.filters = {}
        self.single_mode = False

    def insert(self, payload):
        self.payload = payload
        return self

    def select(self, columns):
        return self

    def order(self, *args, **kwargs):
        return self

    def eq(self, key, value):
        self.filters[key] = value
        return self

    def single(self):
        self.single_mode = True
        return self

    def delete(self):
        self.client.deleted_rows.append((self.table, dict(self.filters)))
        return self

    def execute(self):
        if self.table == "nexus_vaults" and self.payload:
            self.client.vault_payload = self.payload
            return SimpleNamespace(data=[{"id": VAULT_ID}])
        if self.table == "nexus_vault_objects" and self.payload:
            self.client.object_payload = self.payload
            return SimpleNamespace(data=[{"id": OBJECT_ID}])
        if self.table == "nexus_vault_objects" and self.single_mode:
            return SimpleNamespace(data=self.client.object_row)
        if self.table == "nexus_vaults":
            return SimpleNamespace(data=[])
        return SimpleNamespace(data=[])


class FakeStorageBucket:
    def __init__(self, client):
        self.client = client

    def upload(self, path, data, options):
        self.client.uploads[path] = data

    def download(self, path):
        return self.client.uploads[path]

    def remove(self, paths):
        self.client.removed.extend(paths)
        for path in paths:
            self.client.uploads.pop(path, None)


class FakeClient:
    def __init__(self):
        self.uploads = {}
        self.removed = []
        self.deleted_rows = []
        self.object_payload = None
        self.vault_payload = None
        self.object_row = None
        self.auth = SimpleNamespace(
            sign_up=lambda payload: payload,
            sign_in_with_password=lambda payload: payload,
            sign_out=lambda: None,
            get_user=lambda: SimpleNamespace(user=SimpleNamespace(id=USER_ID)),
        )
        self.storage = SimpleNamespace(from_=lambda bucket: FakeStorageBucket(self))

    def table(self, table):
        return Query(self, table)


def make_gateway(client=None):
    return SupabaseVaultClient(
        "https://example.supabase.co", "sb_publishable_test", client=client or FakeClient()
    )


def test_rejects_non_https_and_secret_keys():
    with pytest.raises(CloudConfigurationError):
        SupabaseVaultClient("http://example.supabase.co", "sb_publishable_test")
    with pytest.raises(CloudConfigurationError):
        SupabaseVaultClient("https://example.supabase.co", "sb_secret_do_not_use")


def test_cloud_vault_name_is_encrypted_before_insert():
    fake = FakeClient()
    gateway = make_gateway(fake)
    gateway.create_vault("Private Vault", "master password")
    encrypted = base64.b64decode(fake.vault_payload["encrypted_name"])
    assert decrypt_bytes(encrypted, "master password") == b"Private Vault"
    assert fake.vault_payload["encrypted_name"] != "Private Vault"


def test_upload_sends_only_ciphertext_and_encrypted_filename(tmp_path):
    fake = FakeClient()
    gateway = make_gateway(fake)
    source = tmp_path / "personal-secret.txt"
    source.write_text("plain secret payload", encoding="utf-8")
    object_id = gateway.upload_file(VAULT_ID, source, "master password")
    assert object_id == OBJECT_ID
    path, ciphertext = next(iter(fake.uploads.items()))
    assert path.startswith(f"{USER_ID}/{VAULT_ID}/")
    assert ciphertext != source.read_bytes()
    assert b"plain secret payload" not in ciphertext
    assert "personal-secret.txt" not in path
    assert fake.object_payload["encrypted_filename"] != "personal-secret.txt"
    assert fake.object_payload["ciphertext_sha256"] == hashlib.sha256(ciphertext).hexdigest()
    assert "owner_id" not in fake.object_payload


def test_download_checks_hash_and_decrypts(tmp_path):
    fake = FakeClient()
    gateway = make_gateway(fake)
    plaintext = b"download me"
    from nexus_core.crypto import encrypt_bytes
    ciphertext = encrypt_bytes(plaintext, "master password")
    encrypted_name = base64.b64encode(
        encrypt_bytes(b"restored.txt", "master password")
    ).decode("ascii")
    path = f"{USER_ID}/{VAULT_ID}/{OBJECT_ID}.nxv"
    fake.uploads[path] = ciphertext
    fake.object_row = {
        "id": OBJECT_ID,
        "vault_id": VAULT_ID,
        "storage_path": path,
        "encrypted_filename": encrypted_name,
        "ciphertext_sha256": hashlib.sha256(ciphertext).hexdigest(),
    }
    output = gateway.download_file(OBJECT_ID, tmp_path, "master password")
    assert output.name == "restored.txt"
    assert output.read_bytes() == plaintext


def test_download_rejects_ciphertext_tampering(tmp_path):
    fake = FakeClient()
    gateway = make_gateway(fake)
    path = f"{USER_ID}/{VAULT_ID}/{OBJECT_ID}.nxv"
    fake.uploads[path] = b"tampered"
    fake.object_row = {
        "id": OBJECT_ID,
        "vault_id": VAULT_ID,
        "storage_path": path,
        "encrypted_filename": "unused",
        "ciphertext_sha256": "0" * 64,
    }
    with pytest.raises(CloudVaultError, match="SHA-256"):
        gateway.download_file(OBJECT_ID, tmp_path, "master password")


def test_upload_metadata_failure_attempts_orphan_cleanup(tmp_path):
    class FailingQuery(Query):
        def execute(self):
            if self.table == "nexus_vault_objects" and self.payload:
                raise RuntimeError("simulated database failure")
            return super().execute()

    class FailingClient(FakeClient):
        def table(self, table):
            return FailingQuery(self, table)

    fake = FailingClient()
    gateway = make_gateway(fake)
    source = tmp_path / "a.txt"
    source.write_text("payload", encoding="utf-8")
    with pytest.raises(CloudVaultError, match="orphan cleanup"):
        gateway.upload_file(VAULT_ID, source, "master password")
    assert len(fake.removed) == 1
    assert not fake.uploads


def test_account_password_and_vault_master_password_are_separate_calls():
    fake = FakeClient()
    gateway = make_gateway(fake)
    gateway.sign_in("user@example.com", "account password")
    assert gateway.create_vault("Vault", "different master password") == VAULT_ID
