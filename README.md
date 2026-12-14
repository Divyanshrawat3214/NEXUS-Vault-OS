# NEXUS Vault OS

NEXUS is planned as a Windows desktop encrypted-file vault with Arduino UNO R3 USB-presence verification, a security center, and a personal portfolio.

## Public portfolio

The first portfolio implementation lives in [`portfolio/`](./portfolio/). It uses plain HTML, CSS and JavaScript, with a responsive layout, reduced-motion support, scroll reveals, animated orbital artwork, and project filtering.

A GitHub Actions workflow at `.github/workflows/pages.yml` deploys the `portfolio/` directory to GitHub Pages when it is enabled for this repository. To publish it, open **Settings → Pages** and select **GitHub Actions** as the build and deployment source. After the workflow succeeds, GitHub will show the live URL in that section.

The contact email has intentionally not been invented. Add a verified public email address before enabling the contact link.

## Desktop application implementation

The desktop foundation is now being developed under `desktop/`:

- `desktop/nexus_core/crypto.py` — AES-256-GCM encryption core with Scrypt key derivation.
- `desktop/nexus_core/database.py` — SQLite schema for vault metadata, encrypted names, audit events and settings.
- `desktop/nexus_core/auth.py` — master-password verifier, persistent failed-login lockout and in-memory expiring sessions.
- `desktop/nexus_core/hardware.py` — fail-closed Arduino USB-presence handshake (Mode A).
- `desktop/nexus_ui/` and `desktop/main.py` — initial PySide6 setup/login flow and dashboard.
- `desktop/tests/` — unit tests for crypto, database, authentication and serial protocol behavior.

This is an **in-progress foundation**, not a complete vault release. The GUI currently supports master-password setup/login, USB presence gating, session expiry, vault creation, encrypted file import, filename reveal, export, deletion of the encrypted copy, and a Security Center view of recent local audit events. Authentication outcomes and device-verification outcomes are added to the audit log; passwords, file contents and original filenames are not logged. Physical secure erasure is not claimed: SSD wear-levelling and filesystem snapshots can retain remnants. Configurable session timeout (60–3600 seconds) is available in the Security Center and takes effect on the next launch. The GitHub Actions run for the current desktop implementation completed successfully: 30 tests passed and Python module compilation succeeded on Python 3.11. Additional security settings, packaging, Windows GUI/hardware end-to-end verification, and a Windows executable build remain outstanding.


## Windows desktop build

A Windows GitHub Actions workflow at `.github/workflows/windows-desktop-build.yml` builds the PySide6 application with PyInstaller on a Windows runner, then packages it with Inno Setup 6 into a standard Windows installer (`NEXUS-Vault-Setup.exe`). It runs tests and compilation first, verifies both the app executable and installer, and uploads `NEXUS-Vault-Installer` plus the optional portable `NEXUS-Vault-Windows` folder artifact.

To build manually on Windows:

```powershell
cd desktop
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-build.txt
python -m pytest -q
python -m PyInstaller --noconfirm --clean --windowed --name NEXUS-Vault --collect-all PySide6 --collect-all shiboken6 main.py
```

For normal installation, use the generated `NEXUS-Vault-Setup.exe` artifact: run it, follow the installer, then launch NEXUS Vault OS from the Start menu (or optional desktop shortcut). The portable alternative is the entire `desktop/dist/NEXUS-Vault/` folder, not just the EXE. The installer places program files under Program Files; the app stores its database and encrypted files under the current Windows user's local application-data directory, so uninstalling the app does not intentionally remove vault data. A successful CI build proves the installer was generated, not that it has been exercised on the target PC; first launch, Windows SmartScreen behavior, and physical Arduino COM-port verification remain required before calling this a tested release.

## Hardware verification baseline

The earlier local Windows setup used an Arduino UNO R3 over USB serial at 9600 baud on COM11. A prior local source revision reportedly received repeated `NEXUS:PONG:UNO-R3-v1` responses and blocked login when the board was disconnected; 15 tests passed on that earlier revision. The current committed serial client expects `NEXUS:PING` and the exact `NEXUS:PONG:UNO-R3-v1` response. Compatibility with the currently installed firmware and the committed source has not yet been re-verified.

USB-presence mode is the supported mode for this build plan. Challenge-response provisioning is incomplete and must remain disabled. No claim of production security certification is made.

## Current status

- [x] Initial repository documentation
- [x] Responsive public portfolio source
- [x] GitHub Pages deployment workflow
- [ ] Verify portfolio in a browser and publish Pages
- [x] Commit the initial desktop core, SQLite/authentication layers, Arduino presence client and PySide6 dashboard
- [ ] Verify the serial command/response against the installed Arduino firmware
- [x] Run desktop test suite in GitHub Actions (30 passed; Python 3.11)
- [ ] Verify the Windows GUI and Arduino handshake on the target PC
- [x] Implement encrypted file import, listing, export and encrypted-copy deletion flows
- [x] Add initial Security Center audit-log view and filename reveal control
- [x] Add configurable session timeout (60–3600 seconds; applies next launch)
- [ ] Add further security settings and end-to-end tests
- [ ] Verify Windows installer workflow and download its artifact
- [ ] Install and launch the setup on the target Windows PC; verify Arduino COM11
- [ ] Launch the packaged app on the target Windows PC and verify Arduino COM11
