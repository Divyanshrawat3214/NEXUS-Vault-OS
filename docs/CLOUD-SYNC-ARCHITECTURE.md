# NEXUS Cloud Sync and Remote Access Architecture (Draft)

Status: architecture proposal only. No cloud provider, production endpoint, remote listener, or synchronization feature is enabled by this document.

## Security goals

1. The cloud service stores opaque encrypted vault objects and minimal synchronization metadata.
2. File contents and original filenames are encrypted on the client before upload. The server never receives the vault master password or plaintext file keys.
3. Desktop-to-service traffic uses HTTPS/TLS. Authentication is separate from the local vault master password.
4. Users can revoke a device/session. Access is deny-by-default, scoped to the authenticated account and vault.
5. The desktop app remains usable offline. Sync failure must never corrupt the local vault.
6. Remote access means access to a cloud sync API, not remote control of the user's Windows desktop.

## Proposed components

- **Desktop client:** retains local AES-GCM encryption and creates opaque encrypted objects before upload.
- **Identity/API service:** account registration, login, short-lived access tokens, refresh-token rotation, device/session revocation, rate limiting and audit events.
- **Object storage:** stores ciphertext only, addressed by random object IDs. Private buckets; no public object URLs.
- **Metadata database:** account ownership, object IDs, sizes, version numbers, timestamps and tombstones. No plaintext filenames, passwords, or encryption keys.
- **Key model:** account authentication keys and vault encryption keys are distinct. The server must not derive, escrow, log, or back up plaintext vault keys. Recovery must be an explicit user-controlled recovery-key design.
- **Transport:** HTTPS only; secure cookies or bearer tokens with short expiry; refresh-token rotation and reuse detection; strict CORS allowlist; CSRF protection if cookies are used.

## Sync protocol

1. Authenticate the user with the identity service.
2. Obtain a scoped, short-lived upload authorization for a random object ID.
3. Upload the already-encrypted NEXUS blob over TLS.
4. Commit metadata with an idempotency key and expected version.
5. Download only ciphertext objects authorized for the account.
6. Verify local object authentication tags before presenting any plaintext.
7. Resolve concurrent edits with immutable object versions and explicit conflict copies; never silently overwrite.
8. Deletion creates a server tombstone first; physical object removal follows retention/backup policy and is not represented as instant physical erasure.

## Required server controls

- Password hashing with Argon2id (or a reviewed equivalent), unique salts and parameter review.
- MFA or passkeys before public production launch.
- Short-lived access tokens, rotating refresh tokens, device/session revocation.
- Per-account and per-IP rate limits, login throttling, generic authentication errors.
- Strict request schemas, size limits, content-type checks, random object IDs and ownership checks on every object operation.
- PostgreSQL constraints and transactions; private object storage; secrets from deployment secret manager.
- Structured audit events without passwords, tokens, file names, ciphertext contents or key material.
- Encrypted backups, restore drills, retention controls, abuse monitoring and incident response.
- Dependency pinning/scanning, security headers, TLS configuration, logging redaction and independent security review.

## Explicit non-goals

- No server-side decryption or password reset that silently recovers vault keys.
- No public bucket or permanent unauthenticated download links.
- No direct inbound connection to the user's Windows PC.
- No exposing SQLite, the desktop GUI, or a remote shell over the network.
- No claim that cloud storage protects a compromised endpoint or a keylogger.

## Decisions required before implementation/deployment

- Hosting/provider and deployment region.
- Account identity model and email verification provider.
- Object-storage provider, cost limits and retention/backup policy.
- Privacy policy, account deletion behavior and applicable legal requirements.
- Whether MFA/passkeys are mandatory at launch.
- User-controlled recovery-key UX and consequences of losing all recovery material.

## Release gates

- [ ] Threat model and data-flow review approved.
- [ ] Provider, region, cost and retention decisions recorded.
- [ ] API and database schema reviewed.
- [ ] Unit, integration, authorization-negative, abuse/rate-limit and concurrency tests pass.
- [ ] Client-side encryption and key-recovery design reviewed.
- [ ] Staging deployment, TLS, secret rotation, backup/restore and monitoring verified.
- [ ] Independent security review before public production launch.

Until these decisions and gates are completed, cloud sync and remote access remain unimplemented.
