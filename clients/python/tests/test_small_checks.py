"""Identifiers with a trailing line break, signed commands without a store and coverage of failed tests."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hydra_umc_sdk import incident_transport, job_intake

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools"))
import hydra_project_tool  # noqa: E402


class TrailingLineBreakTest(unittest.TestCase):
    def test_an_identifier_ending_in_a_line_break_does_not_match(self) -> None:
        self.assertIsNone(incident_transport._ESCALATION_ID.fullmatch("a1\n"))
        source = (ROOT / "clients/python/src/hydra_umc_sdk/incident_transport.py").read_text(encoding="utf-8")
        self.assertNotIn("_ESCALATION_ID.match(", source)


class NoStoreTest(unittest.TestCase):
    def test_signed_commands_without_a_store_are_announced(self) -> None:
        with self.assertLogs(job_intake._LOG, "WARNING") as logs:
            job_intake.JobIntake(None, mock.Mock())
        self.assertIn("replayed", logs.output[0])


class CoverageTest(unittest.TestCase):
    def run_coverage(self, measure, strict: bool) -> int:
        with tempfile.TemporaryDirectory() as folder:
            floor = Path(folder) / hydra_project_tool.COVERAGE_FLOOR_FILE
            floor.parent.mkdir(parents=True, exist_ok=True)
            floor.write_text(json.dumps([{"stack": "python", "floor": 1, "source": "x"}]), encoding="utf-8")
            with mock.patch("builtins.print"):
                return hydra_project_tool.coverage(Path(folder), strict, measure)

    def test_failed_tests_fail_even_when_not_strict(self) -> None:
        def broken(entry, root):
            raise hydra_project_tool.TestsFailed("1")

        self.assertEqual(self.run_coverage(broken, False), 1)
        self.assertEqual(self.run_coverage(lambda e, r: None, False), 0)
