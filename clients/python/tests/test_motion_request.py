# =============================================================================
# HYDRA-UMC-SDK - MotionRequest and MotionProfile contract tests
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The motion contracts of version 2.0: the shared vectors, every way a request or a profile can be wrong, what the machine takes of a request, and the
property that a request can only tighten (a fixed seed, ten thousand cases). Evidence: simulator."""

from __future__ import annotations

import copy
import json
import random
import unittest
from pathlib import Path

from hydra_umc_sdk import (
    MotionRefused,
    effective_motion,
    motion_profile_issues,
    motion_request_is_current,
    validate_motion_profile,
    validate_motion_request,
)
from hydra_umc_sdk.motion_request import DEFAULT_PRESETS, HARD_TCP_SPEED_MM_S
from hydra_umc_sdk.validation import ContractValidationError, validate

try:
    import jsonschema
except ImportError:  # pragma: no cover - optional test dependency
    jsonschema = None

REPO = Path(__file__).resolve().parents[3]
FIXTURES = REPO / "conformance" / "fixtures" / "v1"
MOTION = REPO / "conformance" / "motion"
SCHEMAS = REPO / "contracts" / "json-schema" / "v1"
JOINTS = {"j1": 0, "j2": -25, "j3": 20, "j4": 0, "j5": 0, "j6": 0}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def profile(**over):
    base = dict(copy.deepcopy(DEFAULT_PRESETS), schema_version="2.0", enabled=True)
    base.update(over)
    return base


def request(**over):
    base = {"schema_version": "2.0", "motion_type": "joint", "target": {"joints": dict(JOINTS)}}
    base.update(over)
    return base


class SchemaVectorTests(unittest.TestCase):
    def test_the_fixtures(self) -> None:
        for contract, stem in (("MotionRequest", "motion-request"), ("MotionProfile", "motion-profile")):
            validate(contract, load(FIXTURES / f"{stem}.valid.json"))
            with self.assertRaises(ContractValidationError):
                validate(contract, load(FIXTURES / f"{stem}.invalid.json"))

    def test_every_vector_gets_its_verdict(self) -> None:
        vectors = load(MOTION / "schema-vectors.json")
        for contract in ("MotionRequest", "MotionProfile"):
            self.assertGreaterEqual(len(vectors[contract]["valid"]), 4)
            self.assertGreaterEqual(len(vectors[contract]["invalid"]), 20)
            for entry in vectors[contract]["valid"]:
                with self.subTest(contract=contract, valid=entry["name"]):
                    validate(contract, copy.deepcopy(entry["payload"]))
            for entry in vectors[contract]["invalid"]:
                with self.subTest(contract=contract, invalid=entry["name"]), self.assertRaises(ContractValidationError):
                    validate(contract, copy.deepcopy(entry["payload"]))

    @unittest.skipIf(jsonschema is None, "the optional jsonschema package is not installed")
    def test_the_schema_and_the_validator_agree_on_every_vector(self) -> None:
        vectors = load(MOTION / "schema-vectors.json")
        for contract, stem in (("MotionRequest", "motion-request"), ("MotionProfile", "motion-profile")):
            schema = jsonschema.Draft202012Validator(load(SCHEMAS / f"{stem}.schema.json"))
            for kind, expected in (("valid", True), ("invalid", False)):
                for entry in vectors[contract][kind]:
                    self.assertEqual(schema.is_valid(entry["payload"]), expected, f"{contract} {kind}: {entry['name']}")

    def test_a_value_that_is_not_a_plain_number_is_refused(self) -> None:
        for bad in (float("nan"), float("inf"), -float("inf"), True, "1", None, [1]):
            with self.subTest(bad=repr(bad)), self.assertRaises(ContractValidationError):
                validate_motion_request(request(tcp_speed_limit_mm_s=bad))

    def test_no_zero_and_no_null_means_unlimited(self) -> None:
        for name in ("speed_pct", "accel_pct", "tcp_speed_limit_mm_s", "stop_min_speed_mm_s", "max_plans", "max_attempts", "deadline_ms", "valid_for_ms", "stop_ramp_ms"):
            for bad in (0, None):
                with self.subTest(field=name, bad=bad), self.assertRaises(ContractValidationError):
                    validate_motion_request(request(**{name: bad}))

    def test_a_target_of_another_type_is_refused(self) -> None:
        pose = {"x": 1, "y": 2, "z": 3, "a": 0, "b": 0, "c": 0, "frame": "base"}
        for motion_type, target in (("joint", {"pose": pose}), ("linear", {"joints": JOINTS}), ("jog", {"joints": JOINTS, "axis": "x", "amount": 1}), ("home", {"axis": "x"})):
            with self.subTest(motion_type=motion_type), self.assertRaises(ContractValidationError):
                validate_motion_request(request(motion_type=motion_type, target=target))

    def test_the_emergency_stop_is_not_a_motion_type(self) -> None:
        for name in ("stop", "stop-all", "estop", "emergency_stop", "pause"):
            with self.subTest(name=name), self.assertRaises(ContractValidationError):
                validate_motion_request(request(motion_type=name, target={}))

    def test_a_malformed_payload_is_an_error_never_another_exception(self) -> None:
        for bad in (None, 5, "x", [], [{}], {"schema_version": []}, {"schema_version": "2.0", "motion_type": [], "target": {}}, {"schema_version": "2.0", "motion_type": {}, "target": {}}):
            with self.subTest(bad=repr(bad)), self.assertRaises(ContractValidationError):
                validate_motion_request(bad)  # type: ignore[arg-type]
            with self.subTest(profile=repr(bad)), self.assertRaises(ContractValidationError):
                validate_motion_profile(bad)  # type: ignore[arg-type]


class ProfileTests(unittest.TestCase):
    def test_the_defaults_are_a_valid_ordered_profile(self) -> None:
        validate_motion_profile(profile())
        self.assertEqual(motion_profile_issues(profile()), [])
        self.assertLessEqual(max(p["tcp_speed_limit_mm_s"] for p in DEFAULT_PRESETS.values()), HARD_TCP_SPEED_MM_S)

    def test_presets_that_get_stricter_as_they_get_faster_are_reported(self) -> None:
        wrong = profile()
        wrong["slow"]["tcp_speed_limit_mm_s"] = 200
        wrong["medium"]["end_tolerance"]["pos_mm"] = 0.1
        issues = motion_profile_issues(wrong)
        self.assertTrue(any("slow.tcp_speed_limit_mm_s" in item for item in issues), issues)
        self.assertTrue(any("slow.end_tolerance.pos_mm" in item for item in issues), issues)
        self.assertEqual(motion_profile_issues(profile(defaultPreset="fast")), ["defaultPreset is above maxPreset"])

    def test_the_machine_is_off_unless_it_says_otherwise(self) -> None:
        for off in (profile(enabled=False), {k: v for k, v in profile().items() if k != "enabled"}):
            with self.assertRaises(MotionRefused):
                effective_motion(request(), off)

    def test_a_type_that_is_not_allowed_is_refused(self) -> None:
        pose = {"x": 1, "y": 2, "z": 3, "a": 0, "b": 0, "c": 0, "frame": "base"}
        with self.assertRaises(MotionRefused):
            effective_motion(request(motion_type="linear", target={"pose": pose}), profile())
        effective_motion(request(motion_type="linear", target={"pose": pose}), profile(allowedTypes=["linear"]))
        with self.assertRaises(MotionRefused):
            effective_motion(request(), profile(allowedTypes=[]))


class EffectiveMotionTests(unittest.TestCase):
    def test_the_shared_clip_vectors(self) -> None:
        vectors = load(MOTION / "clip-vectors.json")
        self.assertGreaterEqual(len(vectors["cases"]), 10)
        for case in vectors["cases"]:
            with self.subTest(case=case["name"]):
                result = effective_motion(copy.deepcopy(case["request"]), copy.deepcopy(case["profile"]))
                self.assertEqual(result["effective"], case["effective"])
                self.assertEqual(result["clipped"], case["clipped"])
        for case in vectors["refused"]:
            with self.subTest(refused=case["name"]), self.assertRaises(ContractValidationError):
                effective_motion(copy.deepcopy(case["request"]), copy.deepcopy(case["profile"]))

    def test_an_absent_field_is_the_value_of_the_preset_never_no_limit(self) -> None:
        taken = effective_motion(request(), profile())["effective"]
        for name in ("tcp_speed_limit_mm_s", "speed_pct", "accel_pct", "end_settle_ms", "stop_ramp_ms", "stop_min_speed_mm_s", "deadline_ms"):
            self.assertGreater(taken[name], 0, name)
            self.assertEqual(taken[name], DEFAULT_PRESETS["slow"][name], name)
        self.assertEqual(taken["end_tolerance"], DEFAULT_PRESETS["slow"]["end_tolerance"])
        self.assertEqual(taken["preset"], "slow")

    def test_the_request_is_not_changed(self) -> None:
        asked = request(speed_pct=100, tcp_speed_limit_mm_s=250)
        before = copy.deepcopy(asked)
        effective_motion(asked, profile())
        self.assertEqual(asked, before)

    def test_a_request_can_only_tighten_ten_thousand_cases(self) -> None:
        rng = random.Random(20261202)
        names = ("slow", "medium", "fast")
        for case in range(10000):
            machine = profile(maxPreset=rng.choice(names), defaultPreset="slow")
            asked = request(preset=rng.choice((*names, "custom")))
            if rng.random() < 0.8:
                asked["speed_pct"] = rng.choice((1, 10, 30, 60, 100, round(rng.uniform(1, 100), 3)))
            if rng.random() < 0.8:
                asked["accel_pct"] = round(rng.uniform(1, 100), 3)
            if rng.random() < 0.8:
                asked["tcp_speed_limit_mm_s"] = round(rng.uniform(1, 250), 3)
            if rng.random() < 0.8:
                asked["end_tolerance"] = {"pos_mm": round(rng.uniform(0.01, 5), 3), "rot_deg": round(rng.uniform(0.01, 5), 3)}
            if rng.random() < 0.8:
                asked["end_settle_ms"] = rng.randint(0, 5000)
            if rng.random() < 0.8:
                asked["stop_ramp_ms"] = rng.randint(20, 2000)
            if rng.random() < 0.8:
                asked["stop_min_speed_mm_s"] = round(rng.uniform(0.5, 50), 3)
            if rng.random() < 0.8:
                asked["deadline_ms"] = rng.randint(100, 600000)
            result = effective_motion(asked, machine)
            taken = result["effective"]
            ceiling = machine[taken["limits_of"]]
            self.assertLessEqual(names.index(taken["limits_of"]), names.index(machine["maxPreset"]), case)
            self.assertLessEqual(taken["tcp_speed_limit_mm_s"], min(ceiling["tcp_speed_limit_mm_s"], HARD_TCP_SPEED_MM_S), case)
            self.assertLessEqual(taken["speed_pct"], ceiling["speed_pct"], case)
            self.assertLessEqual(taken["accel_pct"], ceiling["accel_pct"], case)
            self.assertLessEqual(taken["end_tolerance"]["pos_mm"], ceiling["end_tolerance"]["pos_mm"], case)
            self.assertLessEqual(taken["end_tolerance"]["rot_deg"], ceiling["end_tolerance"]["rot_deg"], case)
            self.assertGreaterEqual(taken["end_settle_ms"], ceiling["end_settle_ms"], case)
            self.assertGreaterEqual(taken["stop_ramp_ms"], ceiling["stop_ramp_ms"], case)
            self.assertLessEqual(taken["stop_min_speed_mm_s"], ceiling["stop_min_speed_mm_s"], case)
            self.assertLessEqual(taken["deadline_ms"], ceiling["deadline_ms"], case)
            for name in ("tcp_speed_limit_mm_s", "speed_pct", "accel_pct", "deadline_ms", "stop_min_speed_mm_s"):
                if name in asked:
                    self.assertLessEqual(taken[name], asked[name], f"{case} {name}: the request was loosened")
            for name in ("end_settle_ms", "stop_ramp_ms"):
                if name in asked:
                    self.assertGreaterEqual(taken[name], asked[name], f"{case} {name}: the request was loosened")
            for entry in result["clipped"]:
                self.assertNotEqual(entry["requested"], entry["applied"])
            validate_motion_request(asked)


class CurrentTests(unittest.TestCase):
    def test_a_request_is_current_only_inside_its_validity(self) -> None:
        self.assertTrue(motion_request_is_current(5000, 1000, 1000))
        self.assertTrue(motion_request_is_current(5000, 1000, 6000))
        self.assertFalse(motion_request_is_current(5000, 1000, 6001))

    def test_a_request_from_the_future_or_a_bad_number_is_never_current(self) -> None:
        self.assertFalse(motion_request_is_current(5000, 2000, 1000))
        for bad in (-1, 1.5, True, None, "5"):
            self.assertFalse(motion_request_is_current(bad, 1, 2))  # type: ignore[arg-type]
            self.assertFalse(motion_request_is_current(5000, bad, 2))  # type: ignore[arg-type]
            self.assertFalse(motion_request_is_current(5000, 1, bad))  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
