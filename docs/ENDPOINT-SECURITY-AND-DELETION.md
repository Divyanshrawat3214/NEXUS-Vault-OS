# NEXUS Endpoint Security and Deletion Policy

This document defines what NEXUS can and cannot promise. It is a product security boundary, not a certification or guarantee.

## Windows endpoint threat boundary

NEXUS encrypts files at rest in its managed vault using AES-256-GCM and Scrypt-derived key material. That helps protect encrypted vault blobs when they are copied or read without the password.

It does **not** guarantee protection when the Windows endpoint is compromised. Malware running as the logged-in user may inspect process memory, capture keystrokes, take screenshots, alter files before import, or read files after export. Administrator/kernel compromise can bypass application-level controls. A keylogger may capture a master password as it is typed.

### Mitigations to implement and verify

- [ ] Keep the app, Python/PySide6, cryptography and serial dependencies patched; pin reviewed release dependencies.
- [ ] Sign Windows binaries and installer with a trusted code-signing certificate before broad distribution; publish SHA-256 release hashes.
- [ ] Use Windows DPAPI only for non-vault convenience secrets where justified; never silently persist the vault master password or plaintext vault key.
- [ ] Minimize plaintext lifetime in memory and temporary storage; avoid clipboard copies and automatic plaintext previews.
- [ ] Create exports only at user-selected destinations; warn that exported files are outside vault protection.
- [ ] Do not log passwords, tokens, filenames, file contents, encryption keys or serial challenge secrets.
- [ ] Recommend current Windows security updates, Microsoft Defender/endpoint protection, standard (non-admin) daily accounts, screen lock and disk encryption such as BitLocker.
- [ ] Add dependency auditing, installer provenance, secure update process and a documented vulnerability-reporting channel.

### Non-guarantee

Even after these mitigations, NEXUS cannot promise complete protection from keyloggers, malware, malicious administrators, compromised firmware, or a compromised Windows installation. The UI and README must state this plainly.

## Deletion and SSD behavior

The current delete operation removes the encrypted vault blob through normal filesystem deletion and removes its SQLite record. It does not overwrite physical NAND cells and cannot guarantee removal from SSD remapped blocks, wear-leveling areas, snapshots, filesystem journals, backups, cloud copies or forensic remnants.

The product must call this **delete encrypted copy** or **remove vault copy**, not secure erase or physical sanitization.

### Safer future design

- [ ] Evaluate envelope encryption: random per-file data-encryption keys (DEKs), with DEKs wrapped by a vault key.
- [ ] Store wrapped DEKs separately from ciphertext and ensure all metadata/backups are included in the key lifecycle review.
- [ ] For a crypto-erasure feature, delete every wrapped DEK and relevant recoverable key copy, then document backup/replica retention. This can make ciphertext computationally inaccessible only if key copies are truly gone and the crypto design is sound.
- [ ] Do not promise physical SSD sanitization. For high-assurance media sanitization, direct users to the device manufacturer's supported sanitize/crypto-erase process or an appropriate professional process.
- [ ] Add tests for interrupted deletion, orphaned blobs, stale metadata, backup retention and recovery behavior before changing the deletion model.

## Current behavior

- File contents are encrypted locally using AES-256-GCM with Scrypt-based key derivation.
- Original filenames are stored as encrypted metadata.
- Exported files are plaintext at the selected destination and are no longer protected by the vault.
- Delete removes the encrypted blob and its metadata using normal filesystem/database operations.
- No secure physical erase, crypto-erasure, malware prevention, endpoint integrity attestation or keylogger detection is claimed.
