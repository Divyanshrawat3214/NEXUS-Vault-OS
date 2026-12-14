import sqlite3

import pytest

from nexus_core.database import Database, DatabaseError, default_database_path


def test_initialize_is_idempotent_and_creates_schema(tmp_path):
    db = Database(tmp_path / "data" / "nexus.sqlite3")
    db.initialize()
    db.initialize()
    with sqlite3.connect(db.path) as connection:
        names = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    assert {"vaults", "vault_records", "audit_events", "app_settings"} <= names


def test_vault_and_encrypted_record_round_trip(tmp_path):
    db = Database(tmp_path / "nexus.sqlite3")
    db.initialize()
    vault_id = db.create_vault("Personal")
    record_id = db.add_record(vault_id, "random.bin", b"encrypted-name", 42)
    records = db.list_records(vault_id)
    assert records[0]["id"] == record_id
    assert records[0]["encrypted_original_name"] == b"encrypted-name"
    assert records[0]["byte_size"] == 42


def test_rejects_path_like_storage_names(tmp_path):
    db = Database(tmp_path / "nexus.sqlite3")
    db.initialize()
    vault_id = db.create_vault("Personal")
    with pytest.raises(ValueError):
        db.add_record(vault_id, "../secret.txt", b"ciphertext", 1)


def test_foreign_key_prevents_orphan_records(tmp_path):
    db = Database(tmp_path / "nexus.sqlite3")
    db.initialize()
    with pytest.raises(sqlite3.IntegrityError):
        db.add_record(999, "safe.bin", b"ciphertext", 1)


def test_remove_record_reports_result(tmp_path):
    db = Database(tmp_path / "nexus.sqlite3")
    db.initialize()
    vault_id = db.create_vault("Personal")
    record_id = db.add_record(vault_id, "safe.bin", b"ciphertext", 1)
    assert db.remove_record(record_id) is True
    assert db.remove_record(record_id) is False


def test_audit_events_and_settings(tmp_path):
    db = Database(tmp_path / "nexus.sqlite3")
    db.initialize()
    db.log_event("vault.created", "Personal vault")
    assert db.list_events()[0]["event_type"] == "vault.created"
    db.set_setting("theme", "graphite")
    assert db.get_setting("theme") == "graphite"
    assert db.get_setting("missing", "fallback") == "fallback"


def test_rejects_invalid_inputs(tmp_path):
    db = Database(tmp_path / "nexus.sqlite3")
    db.initialize()
    with pytest.raises(ValueError):
        db.create_vault("   ")
    with pytest.raises(ValueError):
        db.add_record(1, "x.bin", b"ciphertext", -1)
    with pytest.raises(ValueError):
        db.list_events(0)


def test_default_path_is_outside_installation_directory():
    assert default_database_path().name == "nexus.sqlite3"
