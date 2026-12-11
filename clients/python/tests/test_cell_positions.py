# =============================================================================
# HYDRA-UMC-SDK - CellPositions contract tests
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The feed of people positions: the fixtures, the two shapes it may have and every way it can be wrong."""

from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from hydra_umc_sdk import validate_cell_positions
from hydra_umc_sdk.validation import ContractValidationError, validate

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "conformance" / "fixtures" / "v1"

try:
    import jsonschema
except ImportError:  # pragma: no cover - optional
    jsonschema = None


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class CellPositionsTests(unittest.TestCase):
    def test_the_fixtures(self) -> None:
        validate("CellPositions", fixture("cell-positions.valid.json"))
        with self.assertRaises(ContractValidationError):
            validate("CellPositions", fixture("cell-positions.invalid.json"))

    def test_nobody_seen_and_blind_are_both_valid(self) -> None:
        base = fixture("cell-positions.valid.json")
        validate_cell_positions({**base, "objects": []})
        validate_cell_positions({"schema_version": "1.0", "evidence": "camera", "error": "no calibration"})

    def wrong_payloads(self) -> list:
        base = fixture("cell-positions.valid.json")
        item = base["objects"][0]

        def without(name: str) -> dict:
            payload = copy.deepcopy(base)
            del payload[name]
            return payload

        return [
            {},
            without("schema_version"),
            without("evidence"),
            without("observedAt"),
            without("calibration_version"),
            without("objects"),
            {**base, "evidence": "bench"},
            {**base, "error": "camera lost"},
            {"schema_version": "1.0", "evidence": "simulator"},
            {"schema_version": "1.0", "evidence": "simulator", "error": ""},
            {**base, "observedAt": "yesterday"},
            {**base, "observedAt": "2026-01-01T10:00:00"},
            {**base, "objects": None},
            {**base, "objects": [item] * 513},
            {**base, "objects": [{**item, "radiusM": -1}]},
            {**base, "objects": [{**item, "radiusM": True}]},
            {**base, "objects": [{**item, "id": "a b"}]},
            {**base, "objects": [{**item, "position": {"x": 1, "y": 1}}]},
            {**base, "objects": [{**item, "position": {"x": 1, "y": 1, "z": 2000}}]},
            {**base, "objects": [{**item, "extra": 1}]},
            {**base, "extra": 1},
        ]

    def test_every_wrong_shape_is_refused(self) -> None:
        for payload in self.wrong_payloads():
            with self.subTest(payload=str(payload)[:120]), self.assertRaises(ContractValidationError):
                validate_cell_positions(payload)

    @unittest.skipIf(jsonschema is None, "the optional jsonschema package is not installed")
    def test_the_schema_refuses_them_too(self) -> None:
        schema = json.loads((ROOT / "contracts" / "json-schema" / "v1" / "cell-positions.schema.json").read_text(encoding="utf-8"))
        validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.Draft202012Validator.FORMAT_CHECKER)
        self.assertTrue(validator.is_valid(fixture("cell-positions.valid.json")))
        for payload in self.wrong_payloads():
            if payload.get("observedAt") in ("yesterday", "2026-01-01T10:00:00"):
                continue  # a format, which jsonschema only checks with an optional package
            with self.subTest(payload=str(payload)[:120]):
                self.assertFalse(validator.is_valid(payload))


if __name__ == "__main__":
    unittest.main()
