# Supabase security verification plan

Run these checks in a non-production Supabase project after applying the migration.

## Required two-account isolation checks

Create test users A and B through Supabase Auth. Authenticate each using a publishable key and their own user access token.

1. A inserts a vault row with \`owner_id\` omitted. Confirm the default binds it to A.
2. A inserts a vault row explicitly naming B as \`owner_id\`. Confirm RLS rejects it.
3. A can select and delete only A's vault rows.
4. B cannot select, insert objects into, or delete A's vault rows.
5. A creates a ciphertext object under \`A_UUID/VAULT_UUID/OBJECT_UUID.nxv\`. Confirm insert and download succeed.
6. B cannot list, download, overwrite, or delete A's Storage object.
7. A cannot upload to a path whose first folder is B's user UUID.
8. Anonymous requests cannot read or write either application table or the private bucket.
9. The bucket remains private after migration.
10. The client sends only ciphertext bytes and encrypted filename/vault metadata. Inspect network payloads; no master password, derived key, plaintext filename or plaintext file bytes may appear.

## Negative and lifecycle checks

- Expired/revoked Auth session must not permit cloud operations.
- Failed upload must not create a metadata row that points to a missing object.
- Failed metadata insert after upload must trigger best-effort removal of the orphaned object.
- Delete must remove the database row and ciphertext object; test partial failure and document recovery.
- Test retry/idempotency, large-file resumable upload, duplicate/conflicting versions and interrupted downloads.
- Confirm ciphertext SHA-256 before decrypting; AES-GCM authentication must still be required.
- Test account deletion and retention/backup behavior before public release.

## Release gate

Do not enable cloud sync in the desktop UI until the above tests pass against an actual Supabase project. The SQL migration is a starting security boundary, not proof that the deployment is secure. Never test destructive lifecycle operations using production user data.
