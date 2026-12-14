"""Fail-closed Arduino USB-presence check for the NEXUS desktop app.

Supported mode: USB Presence (Mode A). No button, challenge-response, or
security bypass is implemented here.
"""
from __future__ import annotations

import time
from typing import Callable


class HardwareError(RuntimeError):
    """Raised when the configured Arduino is absent or fails its handshake."""


class ArduinoController:
    COMMAND = b"NEXUS:PING\n"
    EXPECTED_RESPONSE = "NEXUS:PONG:UNO-R3-v1"

    def __init__(
        self,
        port: str = "COM11",
        baud: int = 9600,
        timeout: float = 1.0,
        attempts: int = 3,
        serial_factory: Callable | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ):
        if not port:
            raise ValueError("A serial port must be configured")
        if baud <= 0 or timeout <= 0 or attempts < 1:
            raise ValueError("Invalid serial connection settings")
        self.port = port
        self.baud = baud
        self.timeout = timeout
        self.attempts = attempts
        self._serial_factory = serial_factory
        self._sleep = sleep

    def _factory(self):
        if self._serial_factory is not None:
            return self._serial_factory
        try:
            import serial
        except ImportError as exc:
            raise HardwareError(
                "pyserial is not installed; Arduino verification is unavailable"
            ) from exc
        return serial.Serial

    def verify_presence(self) -> bool:
        """Return True only after receiving the exact supported board response."""
        factory = self._factory()
        last_error: Exception | None = None
        for attempt in range(self.attempts):
            try:
                with factory(
                    self.port, self.baud, timeout=self.timeout, write_timeout=self.timeout
                ) as connection:
                    if hasattr(connection, "reset_input_buffer"):
                        connection.reset_input_buffer()
                    connection.write(self.COMMAND)
                    if hasattr(connection, "flush"):
                        connection.flush()
                    response = connection.readline().decode(
                        "utf-8", errors="replace"
                    ).strip()
                    if response == self.EXPECTED_RESPONSE:
                        return True
                    last_error = HardwareError(
                        "Arduino returned an unexpected or empty response"
                    )
            except Exception as exc:
                last_error = exc
            if attempt + 1 < self.attempts:
                self._sleep(0.15)
        raise HardwareError(
            f"Arduino presence check failed on {self.port}; access remains locked"
        ) from last_error
