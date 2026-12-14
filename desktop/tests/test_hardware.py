from nexus_core.hardware import ArduinoController, HardwareError


class FakeSerial:
    def __init__(self, response, *args, **kwargs):
        self.response = response
        self.written = b""

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def reset_input_buffer(self):
        pass

    def write(self, data):
        self.written += data

    def flush(self):
        pass

    def readline(self):
        return self.response


def test_accepts_only_exact_uno_response():
    controller = ArduinoController(
        serial_factory=lambda *a, **k: FakeSerial(b"NEXUS:PONG:UNO-R3-v1\n"),
        sleep=lambda _: None,
    )
    assert controller.verify_presence() is True


def test_rejects_wrong_board_response_and_fails_closed():
    controller = ArduinoController(
        attempts=2,
        serial_factory=lambda *a, **k: FakeSerial(b"NEXUS:PONG:OTHER\n"),
        sleep=lambda _: None,
    )
    try:
        controller.verify_presence()
    except HardwareError as exc:
        assert "access remains locked" in str(exc)
    else:
        raise AssertionError("Unexpected board response must be rejected")


def test_rejects_empty_response():
    controller = ArduinoController(
        attempts=1,
        serial_factory=lambda *a, **k: FakeSerial(b""),
        sleep=lambda _: None,
    )
    try:
        controller.verify_presence()
    except HardwareError:
        pass
    else:
        raise AssertionError("Empty response must be rejected")


def test_sends_ping_command():
    instances = []

    def factory(*args, **kwargs):
        instance = FakeSerial(b"NEXUS:PONG:UNO-R3-v1\n")
        instances.append(instance)
        return instance

    controller = ArduinoController(serial_factory=factory, sleep=lambda _: None)
    controller.verify_presence()
    assert instances[0].written == b"NEXUS:PING\n"
