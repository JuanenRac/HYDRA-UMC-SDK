"""The shared pieces of the services: a failing check is not "ok", a slow client does not keep a place, a secret is covered whatever shape it has, and the stop is heard first."""

from __future__ import annotations

import http.client
import importlib.util
import json
import socket
import sys
import threading
import time
import types
import unittest
from http.server import BaseHTTPRequestHandler
from pathlib import Path

from hydra_umc_sdk import global_stop
from hydra_umc_sdk.bridge_transport import MessageDispatcher, open_bridge_client

CANONICAL = Path(__file__).resolve().parents[3] / "tools" / "canonical"


def load(name: str):
    package = "canonical_rows"
    sys.modules.setdefault(package, types.ModuleType(package)).__path__ = [str(CANONICAL)]  # type: ignore[attr-defined]
    spec = importlib.util.spec_from_file_location(f"{package}.{name}", CANONICAL / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


COMMON = load("http_common")
HEALTH = load("health_route")
REDACTION = load("redaction")


def serve(test: unittest.TestCase, server) -> int:
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    test.addCleanup(server.server_close)
    test.addCleanup(server.shutdown)
    return server.server_address[1]


class HealthChecksTest(unittest.TestCase):
    def ask(self, checks) -> tuple[int, dict]:
        class Handler(HEALTH.HealthRouteMixin):
            def log_message(self, format: str, *args: object) -> None:  # noqa: A002
                pass

            def metrics_checks(self) -> dict[str, bool]:
                return checks()

            def do_GET(self) -> None:  # noqa: N802
                self.serve_health()

        server = COMMON.BoundedThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.health_open = True
        connection = http.client.HTTPConnection("127.0.0.1", serve(self, server), timeout=5)
        self.addCleanup(connection.close)
        connection.request("GET", "/health")
        response = connection.getresponse()
        return response.status, json.loads(response.read())

    def test_a_failing_check_answers_503_with_its_name(self) -> None:
        status, body = self.ask(lambda: {"data": False, "disk": True})
        self.assertEqual((status, body["status"], body["failed"]), (503, "failing", ["data"]))

    def test_passing_checks_answer_ok(self) -> None:
        status, body = self.ask(lambda: {"data": True})
        self.assertEqual((status, body["status"]), (200, "ok"))
        self.assertNotIn("failed", body)

    def test_checks_that_raise_are_not_passed(self) -> None:
        def broken() -> dict[str, bool]:
            raise RuntimeError("boom")

        self.assertEqual(self.ask(broken)[0], 503)


class RequestDeadlineTest(unittest.TestCase):
    def test_a_client_that_trickles_its_headers_is_cut_and_not_served(self) -> None:
        served: list[str] = []

        class Handler(BaseHTTPRequestHandler):
            timeout = 5.0

            def log_message(self, format: str, *args: object) -> None:  # noqa: A002
                pass

            def do_GET(self) -> None:  # noqa: N802
                served.append(self.path)
                COMMON.write_json(self, 200, {})

        server = COMMON.BoundedThreadingHTTPServer(("127.0.0.1", 0), Handler, max_threads=1, request_deadline_seconds=0.5)
        port = serve(self, server)
        slow = socket.create_connection(("127.0.0.1", port), timeout=5)
        self.addCleanup(slow.close)
        slow.sendall(b"GET /slow HTTP/1.1\r\n")
        started = time.monotonic()
        try:
            while time.monotonic() - started < 3:
                slow.sendall(b"X-A: 1\r\n")
                time.sleep(0.1)
        except OSError:
            pass
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        self.addCleanup(connection.close)
        connection.request("GET", "/other")
        self.assertEqual(connection.getresponse().status, 200)
        self.assertEqual(served, ["/other"])

    def test_a_slow_answer_is_still_sent(self) -> None:
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:  # noqa: A002
                pass

            def do_GET(self) -> None:  # noqa: N802
                time.sleep(0.6)
                COMMON.write_json(self, 200, {"late": True})

        server = COMMON.BoundedThreadingHTTPServer(("127.0.0.1", 0), Handler, request_deadline_seconds=0.2)
        connection = http.client.HTTPConnection("127.0.0.1", serve(self, server), timeout=5)
        self.addCleanup(connection.close)
        connection.request("GET", "/")
        self.assertEqual(json.loads(connection.getresponse().read()), {"late": True})


class RedactWholeValueTest(unittest.TestCase):
    def test_a_secret_key_covers_lists_and_objects(self) -> None:
        for key, value in (("password", ["sample-value"]), ("password", {"value": "sample-value"}), ("api_key", ["sample-value"]), ("passphrase", "sample-value")):
            with self.subTest(key=key, value=value):
                self.assertNotIn("sample-value", json.dumps(REDACTION.redact_json({key: value})))

    def test_an_absent_or_boolean_value_stays(self) -> None:
        plain = {"password": None, "token": False, "secret": []}
        self.assertEqual(REDACTION.redact_json(plain), plain)


class _Client:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def subscribe(self, topic: str, qos: int = 0) -> tuple[int, int]:
        self.calls.append(topic)
        return (0, len(self.calls))

    def publish(self, *args: object, **kwargs: object) -> None:
        pass

    def connect(self, host: str, port: int) -> None:
        pass

    def reconnect_delay_set(self, **kwargs: object) -> None:
        pass

    def will_set(self, *args: object, **kwargs: object) -> None:
        pass

    def username_pw_set(self, *args: object) -> None:
        pass


class StopHeardFirstTest(unittest.TestCase):
    def test_the_stop_is_subscribed_before_the_commands_and_silence_is_warned(self) -> None:
        guard = global_stop.GlobalStopGuard(global_stop.GlobalStopSettings(enabled=True))
        client = _Client()
        mqtt = types.SimpleNamespace(CallbackAPIVersion=types.SimpleNamespace(VERSION2=2), Client=lambda *a, **k: client)
        dispatcher = MessageDispatcher(None, "p/")  # type: ignore[arg-type]
        self.addCleanup(dispatcher.close)
        saved = global_stop.UNKNOWN_WARNING_SECONDS
        global_stop.UNKNOWN_WARNING_SECONDS = 0.05
        self.addCleanup(setattr, global_stop, "UNKNOWN_WARNING_SECONDS", saved)
        open_bridge_client("h", 1, client_id="c", topic_prefix="p/", dispatcher=dispatcher, mqtt_module=mqtt,
                           on_connected=global_stop.follow_on_connect(guard))
        with self.assertLogs("hydra_umc_sdk.global_stop", "WARNING") as logs:
            client.on_connect(client, None, None, None)  # type: ignore[attr-defined]
            time.sleep(0.25)
        self.assertEqual(client.calls, [guard.topic, "p/cmd/#"])
        self.assertIn("unknown", logs.output[0])


if __name__ == "__main__":
    unittest.main()
