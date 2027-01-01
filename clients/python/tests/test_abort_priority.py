"""A stop is not held back: not by its age, not by a queue, not by another stop and not by a port that is being reopened."""

from __future__ import annotations

import json
import threading
import time
import unittest
from types import SimpleNamespace

from hydra_umc_sdk.bridge_transport import MessageDispatcher
from hydra_umc_sdk.serial_link import ReconnectingSerialConnection
from hydra_umc_sdk.signed_commands import sign_command, verify_command

KEY = b"k" * 32


class ExpiredAbortTest(unittest.TestCase):
    def check(self, topic: str, phase: str) -> bool:
        signed = sign_command(topic, {"phase": phase}, KEY, now_ms=1_000_000, expires_in_ms=1_000)
        return verify_command(topic, signed, KEY, now_ms=9_000_000).ok

    def test_an_expired_abort_with_a_good_signature_is_accepted(self) -> None:
        self.assertTrue(self.check("hydra/cnc/cmd/job", "ABORT"))

    def test_an_accepted_expired_abort_is_written_to_the_log(self) -> None:
        signed = sign_command("hydra/cnc/cmd/job", {"phase": "ABORT", "idempotency_key": "stop\n1"}, KEY, now_ms=1_000_000, expires_in_ms=1_000)
        with self.assertLogs("hydra_umc_sdk.signed_commands", level="WARNING") as logs:
            verdict = verify_command("hydra/cnc/cmd/job", signed, KEY, now_ms=9_000_000)
        self.assertTrue(verdict.ok and verdict.expired)
        self.assertEqual(len(logs.records), 1)
        line = logs.records[0].getMessage()
        self.assertIn("AUDIT accepted an expired ABORT", line)
        self.assertIn("expired_for_ms=7999000", line)
        self.assertNotIn("\n", line)

    def test_a_current_abort_is_not_reported_as_expired(self) -> None:
        signed = sign_command("hydra/cnc/cmd/job", {"phase": "ABORT"}, KEY, now_ms=1_000_000, expires_in_ms=1_000)
        with self.assertNoLogs("hydra_umc_sdk.signed_commands"):
            verdict = verify_command("hydra/cnc/cmd/job", signed, KEY, now_ms=1_000_500)
        self.assertTrue(verdict.ok)
        self.assertFalse(verdict.expired)

    def test_an_expired_abort_with_a_bad_signature_is_refused(self) -> None:
        signed = sign_command("hydra/cnc/cmd/job", {"phase": "ABORT"}, b"x" * 32, now_ms=1_000_000, expires_in_ms=1_000)
        with self.assertNoLogs("hydra_umc_sdk.signed_commands"):
            verdict = verify_command("hydra/cnc/cmd/job", signed, KEY, now_ms=9_000_000)
        self.assertFalse(verdict.ok)
        self.assertIn("signature", verdict.reason)

    def test_any_other_expired_command_is_still_refused(self) -> None:
        self.assertFalse(self.check("hydra/cnc/cmd/job", "PROCESS"))
        self.assertFalse(self.check("hydra/cnc/cmd/other", "ABORT"))

    def test_an_altered_abort_is_still_refused(self) -> None:
        signed = sign_command("hydra/cnc/cmd/job", {"phase": "ABORT"}, KEY, now_ms=1_000_000, expires_in_ms=1_000)
        signed["extra"] = 1
        self.assertFalse(verify_command("hydra/cnc/cmd/job", signed, KEY, now_ms=9_000_000).ok)


class _Bridge:
    def __init__(self) -> None:
        self.release = threading.Event()
        self.blocked = threading.Event()
        self.seen: list[str] = []
        self.arrived = threading.Condition()

    def handle_message(self, topic: str, payload: bytes, *, retained: bool = False) -> list:
        name = json.loads(payload).get("id", topic)
        if name == "running":
            self.blocked.set()
            self.release.wait(5)
        with self.arrived:
            self.seen.append(name)
            self.arrived.notify_all()
        return []

    def wait_for(self, name: str) -> bool:
        with self.arrived:
            return self.arrived.wait_for(lambda: name in self.seen, timeout=2)


def message(suffix: str, **body: str) -> SimpleNamespace:
    return SimpleNamespace(topic=f"p/{suffix}", payload=json.dumps(body).encode(), retain=False)


class DispatcherStopTest(unittest.TestCase):
    def setUp(self) -> None:
        self.bridge = _Bridge()
        self.dispatcher = MessageDispatcher(self.bridge, "p/", frozenset({"cmd/hold", "cmd/reset"}))
        self.addCleanup(self.dispatcher.close)
        self.addCleanup(self.bridge.release.set)

    def send(self, suffix: str, **body: str) -> None:
        self.dispatcher.on_message(None, None, message(suffix, **body))

    def test_an_abort_runs_while_a_job_is_running_and_cancels_the_queued_ones(self) -> None:
        self.send("cmd/job", id="running", phase="PROCESS")
        self.assertTrue(self.bridge.blocked.wait(2))
        self.send("cmd/job", id="queued", phase="PROCESS")
        self.send("cmd/status", id="status")
        self.send("cmd/job", id="abort", phase="ABORT")
        self.assertTrue(self.bridge.wait_for("abort"))
        self.assertEqual(self.dispatcher.stats()["cancelled"], 1)
        self.bridge.release.set()
        self.assertTrue(self.bridge.wait_for("status"))
        self.assertNotIn("queued", self.bridge.seen)

    def test_a_stop_that_blocks_does_not_hold_another_stop(self) -> None:
        self.send("cmd/hold", id="running")
        self.assertTrue(self.bridge.blocked.wait(2))
        self.send("cmd/reset", id="reset")
        self.assertTrue(self.bridge.wait_for("reset"))


class SerialReopenTest(unittest.TestCase):
    def test_a_write_is_not_left_waiting_for_a_port_that_never_opens(self) -> None:
        opening = threading.Event()
        release = threading.Event()

        def connect():
            opening.set()
            release.wait(6)
            raise OSError("gone")

        link = ReconnectingSerialConnection(connect)

        def first() -> None:
            try:
                link.write(b"?")
            except OSError:
                pass

        thread = threading.Thread(target=first, daemon=True)
        thread.start()
        self.assertTrue(opening.wait(2))
        started = time.monotonic()
        with self.assertRaises(OSError):
            link.write(b"!")
        self.assertLess(time.monotonic() - started, 5)
        release.set()
        thread.join(2)


if __name__ == "__main__":
    unittest.main()
