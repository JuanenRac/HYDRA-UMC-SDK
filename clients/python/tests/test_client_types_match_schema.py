"""The hand written types of the other languages declare what the schemas admit, and a warned success is not "applied"."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

from hydra_umc_sdk.server_api import parse_command_result

ROOT = Path(__file__).resolve().parents[3]
SCHEMA = json.loads((ROOT / "contracts" / "json-schema" / "v1" / "project-manifest.schema.json").read_text(encoding="utf-8"))


def block(path: str, start: str) -> str:
    text = (ROOT / path).read_text(encoding="utf-8")
    body = text[text.index(start):]
    return body[: body.index("\n}")]


class ProjectManifestTypesTest(unittest.TestCase):
    def check(self, body: str, pattern: str) -> None:
        declared = set(re.findall(pattern, body, re.MULTILINE))
        self.assertEqual(sorted(set(SCHEMA["properties"]) - declared), [])

    def test_rust(self) -> None:
        self.check(block("clients/rust/src/types.rs", "pub struct ProjectManifest {"), r"^\s*pub (\w+):")

    def test_go(self) -> None:
        self.check(block("clients/go/types.go", "type ProjectManifest struct {"), r'json:"(\w+)')

    def test_typescript(self) -> None:
        self.check(block("clients/typescript/src/types.ts", "export interface ProjectManifest {"), r"^\s*(\w+)\??:")


class AppliedInFullTest(unittest.TestCase):
    def test_a_success_with_a_warning_is_not_applied_in_full(self) -> None:
        self.assertTrue(parse_command_result({"success": True}).applied_in_full)
        self.assertFalse(parse_command_result({"success": True, "warnings": [{"code": "limit"}]}).applied_in_full)
        self.assertFalse(parse_command_result({"success": False}).applied_in_full)


if __name__ == "__main__":
    unittest.main()
