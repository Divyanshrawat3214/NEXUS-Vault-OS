# NEXUS Vault OS

A Python desktop vault application with Arduino UNO R3 USB-presence verification.

## Project structure

- `nexus/` — desktop application, authentication, vault, database, security and hardware integration.
- `firmware/` — Arduino UNO R3 firmware.
- `tests/` — automated tests.
- `docs/` — security and verification notes.

## Hardware

The currently verified setup uses an Arduino UNO R3 over USB serial at 9600 baud (COM port is configurable; the tested Windows setup used COM11). USB-presence verification is the supported mode. Challenge-response provisioning is not complete and should remain disabled.

## Verification status

The previously reported baseline was 15 passing automated tests. The Windows environment also previously verified repeated `NEXUS:PONG:UNO-R3-v1` responses and fail-closed login behavior when the Arduino was disconnected. These results should be re-run against the exact source revision before release.

## Status

This repository is being populated. Do not treat it as a release build until the application source, firmware, tests, and packaging have been committed and verified together.
