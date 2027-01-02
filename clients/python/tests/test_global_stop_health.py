# =============================================================================
# HYDRA-UMC-SDK - The state of the global stop after a reconnect, a refusal and in health
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from hydra_umc_sdk.global_stop import GlobalStopGuard, GlobalStopSettings, follow_on_connect  # noqa: E402


class Client:
    on_subscribe = None

    def subscribe(self, topic, qos=0):
        return (0, 7)


class StateAfterReconnectTests(unittest.TestCase):
    def setUp(self):
        self.guard = GlobalStopGuard(GlobalStopSettings(enabled=True, strict=True))

    def test_an_old_ready_is_not_believed_after_a_reconnect(self):
        self.guard.observe(b'{"state": "READY"}')
        self.assertFalse(self.guard.blocks())
        follow_on_connect(self.guard)(Client())
        self.assertEqual(self.guard.state, "UNKNOWN")
        self.assertTrue(self.guard.blocks())

    def test_a_stop_survives_a_reconnect(self):
        self.guard.observe(b'{"state": "SAFE_STOP"}')
        self.guard.connection_renewed()
        self.assertEqual(self.guard.state, "SAFE_STOP")

    def test_a_refused_subscription_is_logged_and_shown_in_health(self):
        seen = []
        self.guard.add_listener(lambda: seen.append(self.guard.health_check()["state"]))
        client = Client()
        follow_on_connect(self.guard)(client)
        with self.assertLogs("hydra_umc_sdk.global_stop", "ERROR"):
            client.on_subscribe(client, None, 7, [128])
        self.assertEqual(seen, ["FAIL"])

    def test_health_passes_once_the_state_is_heard(self):
        self.assertEqual(self.guard.health_check()["state"], "FAIL")
        self.guard.observe(b'{"state": "READY"}')
        self.assertEqual(self.guard.health_check()["state"], "PASS")


if __name__ == "__main__":
    unittest.main()
