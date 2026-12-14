from pathlib import Path

import pytest

from nexus_core.database import Database
from nexus_core.vault_service import VaultService, VaultServiceError


PASSWORD = "correct horse battery"


@pytest.fixture
def vault(tmp_path):
    database = Database(tmp_path / "nexus.sqlite3")
    database.initialize()
    vault_id = database.create_vault("Personal")
    service = VaultService(database, tmp_path / "encrypted-storage")
    source = tmp_path / "hello secret.txt"
    source.write_text("private payload", encoding="utf-8")
    return database, service, vault_id, source


def test_import_encrypts_payload_and_hides_original_name(vault):
    database, service, vault_id, source = vault
    record_id = service.import_file(vault_id, source, PASSWORD)
    record = database.list_records(vault_id)[0]
    encrypted_path = service._resolve_storage_name(record["storage_name"])
    assert encrypted_path.exists()
    assert encrypted_path.read_bytes() != source.read_bytes()
    assert source.name.encode() not in record["encrypted_original_name"]
    assert record["id"] == record_id


def test_list_and_export_round_trip(vault, tmp_path):
    _, service, vault_id, source = vault
    record_id = service.import_file(vault_id, source, PASSWORD)
    assert service.list_files(vault_id, PASSWORD)[0]["name"] == source.name
    exported = service.export_with_original_name(record_id, tmp_path / "exports", PASSWORD)
    assert exported.read_text(encoding="utf-8") == "private payload"


def test_wrong_password_cannot_list_or_export(vault, tmp_path):
    _, service, vault_id, source = vault
    record_id = service.import_file(vault_id, source, PASSWORD)
    with pytest.raises(Exception):
        service.list_files(vault_id, "wrong password")
    with pytest.raises(Exception):
        service.export_file(record_id, tmp_path / "leak.txt", "wrong password")
    assert not (tmp_path / "leak.txt").exists()


def test_delete_removes_encrypted_blob_and_metadata(vault):
    database, service, vault_id, source = vault
    record_id = service.import_file(vault_id, source, PASSWORD)
    stored = service._resolve_storage_name(database.list_records(vault_id)[0]["storage_name"])
    assert service.delete_file(record_id) is True
    assert not stored.exists()
    assert database.list_records(vault_id) == []
    with pytest.raises(VaultServiceError):
        service.delete_file(record_id)


def test_rejects_invalid_vault_and_record_paths(vault):
    _, service, _, source = vault
    with pytest.raises(ValueError):
        service.import_file(0, source, PASSWORD)
    with pytest.raises(ValueError):
        service.list_files(-1, PASSWORD)


def test_storage_name_traversal_is_rejected(vault):
    _, service, _, _ = vault
    with pytest.raises(VaultServiceError):
        service._resolve_storage_name("../../outside.txt")
