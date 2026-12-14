from pathlib import Path


MIGRATION = (
    Path(__file__).resolve().parents[2]
    / "supabase"
    / "migrations"
    / "20261214000100_nexus_vault_cloud.sql"
)


def test_cloud_tables_enable_row_level_security():
    sql = MIGRATION.read_text(encoding="utf-8").lower()
    assert "alter table public.nexus_vaults enable row level security" in sql
    assert "alter table public.nexus_vault_objects enable row level security" in sql
    assert "owner_id = (select auth.uid())" in sql


def test_cloud_bucket_is_private_and_user_scoped():
    sql = MIGRATION.read_text(encoding="utf-8").lower()
    assert "'nexus-vault-ciphertext', 'nexus-vault-ciphertext', false" in sql
    assert "bucket_id = 'nexus-vault-ciphertext'" in sql
    assert "(storage.foldername(name))[1] = (select auth.uid())::text" in sql


def test_cloud_schema_does_not_grant_anonymous_access_or_updates():
    sql = MIGRATION.read_text(encoding="utf-8").lower()
    assert "revoke all on public.nexus_vaults from anon, authenticated" in sql
    assert "revoke all on public.nexus_vault_objects from anon, authenticated" in sql
    assert "grant select, insert, delete on public.nexus_vaults to authenticated" in sql
    assert "grant select, insert, delete on public.nexus_vault_objects to authenticated" in sql
    assert "grant update" not in sql


def test_cloud_object_paths_are_uuid_scoped_and_filename_metadata_encrypted():
    sql = MIGRATION.read_text(encoding="utf-8").lower()
    assert "encrypted_filename text not null" in sql
    assert "ciphertext_sha256 text not null" in sql
    assert "storage_path = owner_id::text || '/' || vault_id::text || '/' || id::text || '.nxv'" in sql
