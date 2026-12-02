# =============================================================================
# HYDRA-UMC-SDK - VisibleDetections contract tests
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The answer of GET /detections of a vision node: the fixtures, every way it can be wrong and the freshness read."""

from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from hydra_umc_sdk import detections_are_current, validate_visible_detections
from hydra_umc_sdk.validation import ContractValidationError, validate

FIXTURES = Path(__file__).resolve().parents[3] / "conformance" / "fixtures" / "v1"


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class VisibleDetectionsTests(unittest.TestCase):
    def test_the_fixtures(self) -> None:
        validate("VisibleDetections", fixture("visible-detections.valid.json"))
        with self.assertRaises(ContractValidationError):
            validate("VisibleDetections", fixture("visible-detections.invalid.json"))

    def test_an_empty_list_is_valid(self) -> None:
        validate_visible_detections({"detections": []})

    def test_every_wrong_shape_is_refused(self) -> None:
        base = fixture("visible-detections.valid.json")
        item = base["detections"][0]
        wrong = [
            {},
            {"detections": "person"},
            {"detections": [item] * 65},
            {"detections": [item], "schema_version": "1.0"},
            {"detections": [dict(item, extra=1)]},
            {"detections": [{k: v for k, v in item.items() if k != "age_ms"}]},
            {"detections": [dict(item, label="")]},
            {"detections": [dict(item, label="x" * 101)]},
            {"detections": [dict(item, confidence=-0.1)]},
            {"detections": [dict(item, confidence=float("nan"))]},
            {"detections": [dict(item, confidence=True)]},
            {"detections": [dict(item, age_ms=-1)]},
            {"detections": [dict(item, age_ms=60001)]},
            {"detections": [dict(item, age_ms=1.5)]},
            {"detections": ["person"]},
        ]
        for payload in wrong:
            with self.subTest(payload=str(payload)[:80]), self.assertRaises(ContractValidationError):
                validate_visible_detections(copy.deepcopy(payload))

    def test_the_limits_are_valid(self) -> None:
        validate_visible_detections({"detections": [{"label": "x" * 100, "confidence": 1, "age_ms": 60000}] * 64})
        validate_visible_detections({"detections": [{"label": "x", "confidence": 0, "age_ms": 0}]})

    def test_only_current_detections_are_kept(self) -> None:
        payload = {"detections": [{"label": "person", "confidence": 0.9, "age_ms": 100}, {"label": "box", "confidence": 0.5, "age_ms": 900}]}
        self.assertEqual([d["label"] for d in detections_are_current(payload, 500)], ["person"])
        self.assertEqual(len(detections_are_current(payload, 900)), 2)
        self.assertEqual(detections_are_current(payload, 0), [])

    def test_a_bad_answer_is_an_error_never_an_empty_list(self) -> None:
        with self.assertRaises(ContractValidationError):
            detections_are_current({"detections": [{"label": "person"}]}, 500)
        with self.assertRaises(ContractValidationError):
            detections_are_current({"detections": []}, -1)
        with self.assertRaises(ContractValidationError):
            detections_are_current({"detections": []}, True)


if __name__ == "__main__":
    unittest.main()
