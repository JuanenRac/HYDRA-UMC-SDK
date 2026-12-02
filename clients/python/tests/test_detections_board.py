# =============================================================================
# HYDRA-UMC-SDK - DetectionsBoard contract tests
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================

from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from hydra_umc_sdk import ContractValidationError, detections_are_current, find_detection, validate

FIXTURES = Path(__file__).resolve().parents[3] / "conformance" / "fixtures" / "v1"


def _fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _board(*items) -> dict:
    return {"detections": [{"label": label, "confidence": confidence, "age_ms": age} for label, confidence, age in items]}


class DetectionsBoardTests(unittest.TestCase):
    def test_the_fixtures_are_judged_as_their_names_say(self):
        validate("DetectionsBoard", _fixture("detections-board.valid.json"))
        with self.assertRaises(ContractValidationError):
            validate("DetectionsBoard", _fixture("detections-board.invalid.json"))

    def test_an_empty_list_is_a_valid_answer(self):
        validate("DetectionsBoard", {"detections": []})

    def test_the_shape_is_closed_and_typed(self):
        base = _fixture("detections-board.valid.json")
        cases = [
            ("a missing list", lambda b: b.pop("detections")),
            ("an extra field", lambda b: b.update(extra=1)),
            ("a list that is not a list", lambda b: b.update(detections={})),
            ("an item that is not an object", lambda b: b["detections"].append("x")),
            ("an empty label", lambda b: b["detections"][0].update(label="")),
            ("a label over 64 characters", lambda b: b["detections"][0].update(label="x" * 65)),
            ("a confidence over 1", lambda b: b["detections"][0].update(confidence=1.01)),
            ("a negative confidence", lambda b: b["detections"][0].update(confidence=-0.1)),
            ("a boolean confidence", lambda b: b["detections"][0].update(confidence=True)),
            ("a negative age", lambda b: b["detections"][0].update(age_ms=-1)),
            ("a fractional age", lambda b: b["detections"][0].update(age_ms=1.5)),
            ("a missing age", lambda b: b["detections"][0].pop("age_ms")),
            ("an extra item field", lambda b: b["detections"][0].update(box={})),
            ("more than 64 items", lambda b: b.update(detections=[{"label": "a", "confidence": 0.5, "age_ms": 1}] * 65)),
        ]
        for name, mutate in cases:
            with self.subTest(name):
                payload = copy.deepcopy(base)
                mutate(payload)
                with self.assertRaises(ContractValidationError):
                    validate("DetectionsBoard", payload)

    def test_64_items_are_the_most_the_node_lists(self):
        validate("DetectionsBoard", {"detections": [{"label": "a", "confidence": 0.5, "age_ms": 1}] * 64})

    def test_current_means_every_detection_is_young_enough(self):
        self.assertTrue(detections_are_current(_board(("a", 0.9, 100), ("b", 0.5, 2000)), 2000))
        self.assertFalse(detections_are_current(_board(("a", 0.9, 100), ("b", 0.5, 2001)), 2000))
        self.assertTrue(detections_are_current({"detections": []}, 0))

    def test_a_missing_or_malformed_answer_is_never_current(self):
        for bad in (None, [], "x", {}, {"detections": "x"}, _board(("a", 2, 1))):
            with self.subTest(bad=bad):
                self.assertFalse(detections_are_current(bad, 2000))

    def test_the_age_limit_must_be_a_whole_number(self):
        for bad in (-1, 1.5, True, "1"):
            with self.subTest(bad=bad), self.assertRaises(ContractValidationError):
                detections_are_current({"detections": []}, bad)

    def test_find_returns_the_strongest_match_that_is_sure_and_young_enough(self):
        board = _board(("housing", 0.9, 100), ("housing", 0.7, 100), ("fiducial", 0.99, 100))
        self.assertEqual(find_detection(board, "housing", 0.5, 2000)["confidence"], 0.9)
        self.assertIsNone(find_detection(board, "housing", 0.95, 2000))
        self.assertIsNone(find_detection(board, "gripper", 0.1, 2000))
        self.assertIsNone(find_detection(board, "housing", 0.5, 50))

    def test_find_on_an_invalid_board_finds_nothing(self):
        self.assertIsNone(find_detection({"detections": [{"label": "housing"}]}, "housing", 0.0, 2000))
        self.assertIsNone(find_detection(None, "housing", 0.0, 2000))


if __name__ == "__main__":
    unittest.main()
