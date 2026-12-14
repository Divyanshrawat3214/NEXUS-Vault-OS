# Supabase cloud backend setup

Supabase is the selected provider for NEXUS cloud synchronization. This repository contains the initial database and private-storage security migration. **It is not yet a live cloud service, and the desktop app does not yet synchronize files.**

## Security model

- The Windows client encrypts each file locally with the existing NEXUS authenticated-encryption format before upload.
- The vault name and original filename metadata must also be encrypted on the client before being sent to Postgres.
- The Supabase Auth password is a separate account credential. It must never be reused as, derived from, or sent in place of the NEXUS vault master password.
- The NEXUS master password, derived AES key, and plaintext file contents never go to Supabase.
- Use the project publishable key in a desktop client. Never ship a Supabase secret/service-role key in the app, installer, repository, or user config.
- Postgres Row Level Security and private Storage policies scope data to the authenticated user.
- Object paths are immutable UUID-based names. Do not put original filenames or other plaintext personal data in paths.
- Downloads must use the user's access token against the private bucket. Avoid long-lived signed URLs.
- Cloud account access does not unlock the local vault. The user must separately enter the NEXUS master password to decrypt downloaded content.

## Apply the migration

1. Create a Supabase project and select a data region appropriate for the intended users and applicable data requirements.
2. Open the Supabase Dashboard SQL Editor.
3. Apply \`supabase/migrations/20261214000100_nexus_vault_cloud.sql\`.
4. In Storage, confirm that \`nexus-vault-ciphertext\` exists and is **Private**.
5. In Authentication settings, configure email confirmation and password recovery before enabling public sign-ups.
6. Run the RLS verification checks in [SUPABASE-SECURITY-TESTS.md](./SUPABASE-SECURITY-TESTS.md).

The migration creates:
- \`public.nexus_vaults\`: encrypted vault display-name metadata.
- \`public.nexus_vault_objects\`: encrypted object index, ciphertext size and SHA-256 digest.
- A private \`nexus-vault-ciphertext\` bucket with user-folder scoped read/insert/delete policies.

No service-role key is required by the desktop client. The migration deliberately grants no \`UPDATE\` permission; immutable object versions should be added as new object rows and new storage paths.

## Required client configuration

The future desktop cloud client will read these values from environment/configuration, never from source code:

- \`NEXUS_SUPABASE_URL\`: project URL (\`https://<project-ref>.supabase.co\`).
- \`NEXUS_SUPABASE_PUBLISHABLE_KEY\`: project publishable key (\`sb_publishable_...\`).
- \`NEXUS_SUPABASE_BUCKET\`: \`nexus-vault-ciphertext\`.

The publishable key is not a user credential; authorization must come from the user's Supabase Auth session and RLS. Do not put a secret key (\`sb_secret_...\`) or legacy service-role key in a desktop application. Do not commit \`.env\` files or access/refresh tokens.

## Not implemented yet

- Supabase project provisioning, deployment, region selection and Auth settings.
- Desktop account sign-up/sign-in UI and secure session persistence/revocation.
- Cloud vault/object client has an initial authenticated transport implementation in `desktop/nexus_core/cloud.py`; UI wiring, retries, resumable uploads and conflict handling remain pending.
- Device registration and device revocation UX.
- End-to-end tests against a real Supabase project and cross-account isolation.
- Account export/deletion, retention, backup and recovery workflows.

Until these are implemented and tested, NEXUS remains local-first and cloud sync/remote access must not be advertised as available.
