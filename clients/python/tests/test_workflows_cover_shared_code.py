"""The workflows run the tests of the code they are for."""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
WORKFLOWS = ROOT / ".github" / "workflows"


class CoverageTest(unittest.TestCase):
    def test_every_kotlin_test_of_the_shared_module_is_run(self) -> None:
        text = (WORKFLOWS / "generated-clients.yml").read_text(encoding="utf-8")
        self.assertIn('"clients/kotlin_app_common/**"', text)
        tests = list((ROOT / "clients" / "kotlin_app_common" / "src" / "test").rglob("*Test.kt"))
        self.assertTrue(tests)
        for test in tests:
            self.assertIn(f"com.hydraumc.common.{test.stem}", text)

    def test_the_dart_tests_run_on_any_conformance_change_and_on_a_pull_request(self) -> None:
        text = (WORKFLOWS / "dart-common.yml").read_text(encoding="utf-8")
        self.assertIn("pull_request:", text)
        self.assertEqual(text.count('"conformance/**"'), 2)


if __name__ == "__main__":
    unittest.main()
