# NEXUS Windows Release Verification

This workflow produces a Windows installer, a portable build, a dependency-audit report and a SHA-256 manifest.

## Dependency audit

The Windows build installs `pip-audit` and audits the resolved Python environment. The report is uploaded as the `NEXUS-Vault-Dependency-Audit` workflow artifact. The audit step is intentionally non-blocking while findings are triaged; **a successful build does not mean the audit is clean**. Review the JSON report before distributing a build and remediate or explicitly assess every finding.

The current dependency requirements use bounded version ranges rather than a fully hash-locked dependency file. A future release-hardening step should introduce a reviewed lock file and build provenance/SBOM.

## SHA-256 verification

The `NEXUS-Vault-Installer` artifact includes `NEXUS-Vault-Setup.exe` and `SHA256SUMS.txt`. After downloading and extracting the artifact, run PowerShell in that directory:

```powershell
Get-FileHash .\NEXUS-Vault-Setup.exe -Algorithm SHA256
Get-Content .\SHA256SUMS.txt
```

Compare the computed hash with the installer line in the manifest. The manifest also records the application executable hash and whether Authenticode signatures were verified.

A checksum detects accidental corruption only when the expected manifest is obtained through a trusted channel. Because the manifest is distributed alongside the installer, it is not by itself proof against an attacker who can replace both files. A trusted Authenticode signature or independently published release hash is required for stronger provenance.

## Optional Authenticode signing

The workflow supports signing both `NEXUS-Vault.exe` and `NEXUS-Vault-Setup.exe` when the repository's Actions secrets are configured:

- `NEXUS_SIGNING_CERT_BASE64`: base64-encoded PFX code-signing certificate.
- `NEXUS_SIGNING_CERT_PASSWORD`: PFX password.

Keep the PFX and password only in GitHub Actions secrets; never commit them or print them in logs. Use a certificate issued by a trusted code-signing authority and protect access to repository secrets. The workflow uses SHA-256 file digests and an RFC 3161 timestamp service, then verifies both signatures. If the secrets are absent, the workflow deliberately creates an **unsigned** build and labels it as such in the manifest. Do not describe that artifact as signed.

Configuring secrets does not itself purchase, validate or provision a trusted certificate. The project owner must obtain a suitable certificate and configure the secrets before a signed release can be produced.

## Remaining release checks

- Install and launch on the target Windows PC.
- Verify the physical Arduino UNO R3 protocol on COM11 at 9600 baud, including wrong response and disconnect behavior.
- Exercise vault creation, import, reveal, export warning, delete and relaunch.
- Review dependency audit findings and use a reviewed, reproducible dependency lock.
- Verify installer and executable signatures on a clean Windows machine before public distribution.
- Publish a trusted release hash/signature and retain the build provenance/audit evidence.
