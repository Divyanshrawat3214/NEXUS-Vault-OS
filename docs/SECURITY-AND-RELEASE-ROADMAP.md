# NEXUS Security and Release Completion Plan

This document separates work that can be implemented and tested in the repository from checks that require the target Windows PC, the physical Arduino UNO R3, or an explicitly chosen cloud service.

## Verified in CI (2026-12-14)

- [x] Desktop test suite: 37 tests passed on the Windows runner (Python 3.11) after the first cloud transport was added; four additional static Supabase migration guard tests were added in commit `ff0141d` and are awaiting CI.
- [x] Python module compilation.
- [x] PyInstaller standalone application generated and checked.
- [x] Inno Setup compiled `NEXUS-Vault-Setup.exe` successfully.
- [x] Installer artifact uploaded as `NEXUS-Vault-Installer`.
- [x] Portable application artifact uploaded as `NEXUS-Vault-Windows`.

CI proves that packaging completed on GitHub's Windows runner. It does not prove that the installer launches correctly on the user's PC or that the currently installed Arduino firmware speaks the committed protocol.

## Release gate: target Windows PC and Arduino

- [ ] Download and extract the `NEXUS-Vault-Installer` artifact.
- [ ] Install NEXUS using `NEXUS-Vault-Setup.exe`.
- [ ] Launch from the Start menu and complete first-run master-password setup.
- [ ] With the UNO R3 connected on COM11 at 9600 baud, verify the exact serial exchange: `NEXUS:PING\n` → `NEXUS:PONG:UNO-R3-v1\n`.
- [ ] Verify a wrong/empty response keeps the vault locked.
- [ ] Disconnect the Arduino and verify launch fails closed; reconnect and verify a fresh launch succeeds.
- [ ] Exercise create vault, import, reveal filename, export, delete encrypted copy, lock and relaunch.
- [ ] Verify uninstall/reinstall behavior and confirm user vault data is not unexpectedly removed.

These checks require the user's Windows machine and physical board. They must not be marked complete based only on CI.

## Security engineering backlog

### Hardware authentication

- [ ] Keep USB-presence mode clearly labelled as device-presence gating, not cryptographic authentication.
- [ ] Design an optional nonce-based HMAC-SHA-256 challenge-response protocol with replay protection, strict message parsing, timeouts and negative tests.
- [ ] Design a safe per-device key provisioning and recovery process before enabling challenge-response.
- [ ] Evaluate the UNO R3 trust boundary: a secret embedded in ordinary Arduino flash can be extracted by an attacker with physical access. Do not describe that as tamper-resistant hardware authentication. For stronger assurance, use a secure-element device and a reviewed provisioning process.
- [ ] Do not enable a new protocol until firmware, desktop client, provisioning, migration and physical tests all pass.

### Cloud synchronization and remote access

- [x] Select Supabase as the cloud provider. Project region, account settings, budget and retention policy still require owner configuration.
- [x] Add an initial Supabase schema with owner-scoped RLS and a private ciphertext-only Storage bucket; add setup and two-account security test plans.
- [x] Add an initial Python cloud transport for Supabase Auth and client-side-encrypted upload/download, ciphertext SHA-256 verification and best-effort orphan cleanup.
- [ ] Wire cloud sign-up/sign-in and sync into the desktop UI; implement secure token persistence/revocation and device authorization.
- [ ] Add streaming encryption/resumable uploads, retry/idempotency, immutable versions and conflict handling; current upload cap is 100 MiB.
- [ ] Apply the migration to a real Supabase project and pass two-account RLS/Storage isolation tests.
- [ ] Threat-model metadata leakage, compromised accounts, server compromise and lost devices.
- [ ] Deploy and verify sync only after project configuration, UI integration and real-project security tests pass.
- [ ] Add remote access only through authenticated, encrypted APIs; never expose the local SQLite database or an unauthenticated desktop control port.

Cloud sync and remote access are not safe “checkbox features”: they introduce a server, identity, network attack surface, operational cost and privacy decisions. They remain out of scope until those choices are made.

### Endpoint and data protection

- [ ] Document that keyloggers, screen capture, malware with the user's privileges, administrator compromise and exported plaintext files are outside the vault's complete control.
- [ ] Minimize plaintext lifetime and avoid logging secrets; review crash reports, temporary files, clipboard use and export destinations.
- [ ] Review dependency updates, installer provenance, code signing and release hashes.
- [ ] Keep the best-effort deletion warning. Ordinary file deletion is not guaranteed physical erasure on SSDs, snapshots or backups.
- [ ] Consider crypto-erasure only after key hierarchy, per-file key management, backups and recovery are designed and tested.

## Current security claims

NEXUS currently uses AES-256-GCM authenticated encryption with Scrypt-derived keys for file encryption, a master-password verifier, local SQLite metadata/audit records, expiring in-memory sessions and a fail-closed Arduino USB-presence check. The Arduino check is not cryptographic hardware authentication. Supabase schema and an initial cloud transport are present in source, but the migration is not deployed and the desktop UI is not connected; no usable cloud sync or remote access is currently available. NEXUS does not guarantee protection from a compromised host, keyloggers, malware, or plaintext after export. Deleting an encrypted file is not certified physical secure erasure.

## Definition of done

A task is complete only when its implementation, automated tests, documentation and (where hardware/OS/network dependent) real-world verification are all recorded. Never infer a target-PC or physical-device test from a successful GitHub Actions build.
