# NEXUS Vault OS

NEXUS is planned as a Windows desktop encrypted-file vault with Arduino UNO R3 USB-presence verification, a security center, and a personal portfolio.

## Public portfolio

The first portfolio implementation lives in [`portfolio/`](./portfolio/). It uses plain HTML, CSS and JavaScript, with a responsive layout, reduced-motion support, scroll reveals, animated orbital artwork, and project filtering.

A GitHub Actions workflow at `.github/workflows/pages.yml` deploys the `portfolio/` directory to GitHub Pages when it is enabled for this repository. To publish it, open **Settings → Pages** and select **GitHub Actions** as the build and deployment source. After the workflow succeeds, GitHub will show the live URL in that section.

The contact email has intentionally not been invented. Add a verified public email address before enabling the contact link.

## Planned desktop application structure

- `nexus/` — desktop application, authentication, vault, database, security and hardware integration.
- `firmware/` — Arduino UNO R3 firmware.
- `tests/` — automated tests.
- `docs/` — security and verification notes.

**Important:** The desktop application source and firmware have not yet been committed to this repository. The portfolio is the first implementation milestone, not a complete desktop release.

## Hardware verification baseline

The previously tested Windows setup used an Arduino UNO R3 over USB serial at 9600 baud on COM11. USB-presence verification was exercised with repeated `NEXUS:PONG:UNO-R3-v1` responses, and login was blocked when the board was disconnected. The reported baseline was 15 passing tests on the earlier local source revision. These results must be re-run against the exact source revision before release.

USB-presence mode is the supported mode for this build plan. Challenge-response provisioning is incomplete and must remain disabled. No claim of production security certification is made.

## Current status

- [x] Initial repository documentation
- [x] Responsive public portfolio source
- [x] GitHub Pages deployment workflow
- [ ] Verify portfolio in a browser and publish Pages
- [ ] Integrate and commit the desktop application source
- [ ] Re-run desktop, hardware and security tests against the committed source
- [ ] Build and verify the Windows executable
