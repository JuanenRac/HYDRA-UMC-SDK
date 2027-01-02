# =============================================================================
# HYDRA-UMC-SDK - Global stop, sign-in and command sequence of the server client
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Replays conformance/server-routes/cases_stop.json."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "clients" / "python" / "src"))

from hydra_umc_sdk import server_api as api  # noqa: E402

CASES = json.loads((ROOT / "conformance" / "server-routes" / "cases_stop.json").read_text(encoding="utf-8"))


def build(call, args):
    if call == "stopAll":
        return api.stop_all_request()
    if call == "stopAllRelease":
        return api.stop_all_release_request()
    if call == "login":
        return api.login_request(args["username"], args["password"], totp=args.get("totp"))
    if call == "refresh":
        return api.refresh_request(args["refreshToken"])
    return api.command_request(args["robotId"], args["command"], args.get("params"), seq=args.get("seq"))


KINDS = {"stale-sequence": api.StaleSequenceError, "global-stop-latched": api.GlobalStopLatchedError, "robot-disabled": api.RobotDisabledError}


class StopRoutesTests(unittest.TestCase):
    def test_requests(self):
        for case in CASES["requests"]:
            with self.subTest(case["name"]):
                request = build(case["call"], case["args"])
                self.assertEqual({"method": request.method, "path": request.path, "body": request.body}, case["expect"])

    def test_invalid_requests_are_not_built(self):
        for case in CASES["invalidRequests"]:
            with self.subTest(case["name"]), self.assertRaises(api.ServerRequestError):
                build(case["call"], case["args"])

    def test_errors_have_their_own_type(self):
        for case in CASES["errors"]:
            with self.subTest(case["name"]):
                error = api.parse_api_error(case["status"], case["body"])
                self.assertIs(type(error), KINDS[case["expect"]["kind"]])
                self.assertEqual(error.code, case["expect"]["code"])
                self.assertEqual(getattr(error, "last_seq", None), case["expect"].get("lastSeq"))
                self.assertEqual(getattr(error, "robot_id", None), case["expect"].get("robotId"))

    def test_client_keeps_the_new_token_and_reports_a_failed_stop(self):
        sent = []
        answers = [CASES["responses"]["session"], CASES["responses"]["stopAll"], CASES["responses"]["released"]]

        def transport(method, url, headers, data):
            sent.append((method, url, headers.get("Authorization"), data))
            return 200, json.dumps(answers[len(sent) - 1]).encode()

        client = api.ServerClient("http://host", transport=transport)
        session = client.login("alice", "pw-1")
        self.assertNotIn("r-2", repr(session))
        result = client.stop_all()
        self.assertFalse(result.success)
        self.assertEqual((result.stopped_count, result.failed_count), (1, 1))
        self.assertEqual(sent[1][2], "Bearer t-2")
        self.assertTrue(client.stop_all_release().announced)

    def test_an_unreadable_stop_answer_is_not_a_stop(self):
        with self.assertRaises(api.ServerResponseError):
            api.parse_stop_all({"stoppedCount": 1, "failedCount": 0})


if __name__ == "__main__":
    unittest.main()
