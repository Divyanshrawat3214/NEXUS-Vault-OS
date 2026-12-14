# NEXUS Vault OS

NEXUS is a Windows desktop encrypted-file vault with Arduino UNO R3 USB-presence verification, a security center, and a personal portfolio.

## Public portfolio

The first portfolio implementation lives in [`portfolio/`](./portfolio/). It uses plain HTML, CSS and JavaScript, with a responsive layout, reduced-motion support, scroll reveals, animated orbital artwork, and project filtering.

A GitHub Actions workflow at `.github/workflows/pages.yml` deploys the `portfolio/` directory to GitHub Pages when it is enabled for this repository. To publish it, open **Settings → Pages** and select **GitHub Actions** as the build and deployment source. After the workflow succeeds, GitHub will show the live URL in that section.

The contact email has intentionally not been invented. Add a verified public email address before enabling the contact link.

## Desktop application

The desktop application is under `desktop/`:

- `desktop/nexus_core/crypto.py` — AES-256-GCM file encryption with Scrypt key derivation.
- `desktop/nexus_core/database.py` — SQLite vault metadata, encrypted names, audit events and settings.
- `desktop/nexus_core/auth.py` — master-password verifier, persistent failed-login lockout and expiring in-memory sessions.
- `desktop/nexus_core/hardware.py` — fail-closed Arduino USB-presence handshake (Mode A).
- `desktop/nexus_ui/` and `desktop/main.py` — PySide6 setup/login flow and dashboard, including a warning before exporting plaintext outside the vault.
- `desktop/tests/` — unit tests for crypto, database, authentication, vault operations and serial protocol behavior.

The GUI supports master-password setup/login, USB-presence gating, session expiry, vault creation, encrypted file import, filename reveal, export, deletion of the encrypted copy, and a Security Center view of recent local audit events. Passwords, file contents and original filenames are not intentionally logged. Configurable session timeout (60–3600 seconds) is available in the Security Center and takes effect on the next launch.

### Current security boundary

The Arduino feature currently verifies USB serial presence using an exact request/response. It is **not cryptographic hardware authentication** and can be imitated by a device that reproduces the response. Challenge-response provisioning is not implemented and must not be assumed active.

NEXUS does not guarantee protection against malware, keyloggers, administrator-level compromise, a compromised Windows host, or plaintext files after export. Deleting an encrypted file removes its normal filesystem entry and metadata; it is not guaranteed physical secure erasure on SSDs, snapshots or backups. There is currently no cloud synchronization or remote access.

## Windows installer and CI

The Windows GitHub Actions workflow at `.github/workflows/windows-desktop-build.yml` builds the PySide6 application with PyInstaller and packages it with Inno Setup 6.

**Latest verified packaging run:** [GitHub Actions run #4](https://github.com/Divyanshrawat3214/NEXUS-Vault-OS/actions/runs/49288531558)

- 37 desktop tests passed on the Windows runner (Python 3.11) after the first Supabase transport was added. Four additional static migration guard tests are awaiting CI.
- Python module compilation succeeded.
- Standalone application executable was generated and checked.
- Inno Setup successfully compiled `NEXUS-Vault-Setup.exe`; installer existence was verified.
- Artifacts `NEXUS-Vault-Installer` and `NEXUS-Vault-Windows` were uploaded.

The installer artifact is a CI artifact, not yet a fully verified public release. GitHub Actions artifact downloads are available from the run page and expire after the configured retention period. The workflow now audits resolved Python dependencies and uploads the audit report, plus a SHA-256 manifest for the installer and main executable. The audit is non-blocking while findings are reviewed; inspect its report before distribution. Optional Authenticode signing is supported when a trusted PFX certificate and password are configured as GitHub Actions secrets. Without those secrets the artifact remains explicitly unsigned, so Windows SmartScreen may display a warning. See [Windows release verification](./docs/RELEASE-VERIFICATION.md).

For a manual build on Windows:

```powershell
cd desktop
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-build.txt
python -m pytest -q
python -m PyInstaller --noconfirm --clean --windowed --name NEXUS-Vault --collect-all PySide6 --collect-all shiboken6 main.py
```

For normal installation, run `NEXUS-Vault-Setup.exe` and follow the installer. The portable alternative is the entire `desktop/dist/NEXUS-Vault/` folder, not just the EXE. The installer places program files under Program Files; the app stores its database and encrypted files under the current Windows user's local application-data directory. Uninstalling the app does not intentionally remove vault data.

**Still required on the target PC:** install and launch the installer, create/unlock the vault, verify the committed serial exchange against the physical UNO R3 on COM11 at 9600 baud, test wrong/empty responses and disconnect fail-closed behavior, and exercise import/export/delete/relaunch. A successful CI build does not replace these checks.

## Security and release roadmap

See [docs/SECURITY-AND-RELEASE-ROADMAP.md](./docs/SECURITY-AND-RELEASE-ROADMAP.md) for the complete remaining checklist and release gates. The [cloud sync architecture](./docs/CLOUD-SYNC-ARCHITECTURE.md) describes the client-side-encrypted design. Supabase is now the selected provider; an initial owner-scoped SQL migration, private ciphertext bucket policies and Python cloud transport are committed. The migration is not deployed, the transport is not wired into the desktop UI, and no live sync is available. See [Supabase setup](./docs/SUPABASE-SETUP.md) and [cloud security tests](./docs/SUPABASE-SECURITY-TESTS.md). [Endpoint security and deletion policy](./docs/ENDPOINT-SECURITY-AND-DELETION.md) documents the malware/keylogger boundary and why ordinary SSD deletion is not physical secure erasure.

Cloud synchronization and remote access are not yet usable: the Supabase migration is not deployed and the initial transport is not connected to the UI. They will not be enabled as unauthenticated shortcuts. Stronger hardware authentication requires a secure provisioning design; a secret stored in ordinary UNO flash is not tamper-resistant.

## Current status

- [x] Initial repository documentation and responsive portfolio source
- [x] GitHub Pages deployment workflow (publishing/browser verification still pending)
- [x] Desktop crypto, SQLite, authentication, vault service and PySide6 dashboard
- [x] Arduino USB-presence protocol client and simulated protocol tests
- [x] Desktop CI tests (30 passed on Windows packaging runner)
- [x] Windows standalone build and installer packaging workflow
- [x] Windows installer artifact generated and uploaded by GitHub Actions
- [x] Export flow warns that decrypted files are plaintext outside NEXUS protection
- [x] Windows CI dependency-audit report and SHA-256 release manifest added
- [ ] Configure trusted code-signing certificate and verify signed release on a clean Windows machine
- [ ] Install and launch the installer on the target Windows PC
- [ ] Verify the physical UNO R3 firmware protocol on COM11 and disconnect fail-closed behavior
- [ ] Complete target-PC vault import/export/delete/relaunch checks
- [ ] Design and test cryptographic challenge-response with an honest hardware trust model
- [x] Document client-side-encrypted cloud sync and authenticated remote API architecture (implementation/deployment pending)
- [x] Document endpoint compromise/keylogger limitations and honest SSD deletion claims
- [x] Select Supabase and add initial owner-scoped RLS schema/private ciphertext bucket migration
- [x] Add initial Python cloud transport with client-side encryption, Auth, ciphertext hash verification and best-effort cleanup
- [ ] Configure and deploy a real Supabase project; run two-account isolation tests
- [ ] Integrate cloud account and sync flows into the desktop UI; secure token persistence/device revocation
- [ ] Add resumable large-file uploads, retries, version conflicts and account recovery/deletion workflows
- [ ] Implement remote account access only through the authenticated cloud API; no inbound desktop control port
- [ ] Complete endpoint hardening, dependency/provenance review and signed release process
- [ ] Design and test per-file key management/crypto-erasure; do not claim physical SSD erasure
