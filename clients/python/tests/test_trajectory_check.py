# =============================================================================
# HYDRA-UMC-SDK - Tests of the timing check of a timed trajectory
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The shared vectors of conformance/trajectory, the refusals and a seeded walk over random trajectories."""
from __future__ import annotations

import json
import random
import unittest
from pathlib import Path

from hydra_umc_sdk.trajectory_check import CODES, MAX_POINTS, trajectory_issues, validate_trajectory_timing
from hydra_umc_sdk.validation import ContractValidationError

VECTORS = Path(__file__).resolve().parents[3] / "conformance" / "trajectory" / "timing-vectors.json"


class SharedVectors(unittest.TestCase):
    def test_every_vector_gives_exactly_its_findings(self) -> None:
        cases = json.loads(VECTORS.read_text(encoding="utf-8"))["cases"]
        self.assertGreaterEqual(len(cases), 10)
        for case in cases:
            with self.subTest(case["name"]):
                found = [list(item) for item in trajectory_issues(case["points"], **case["options"])]
                self.assertEqual(found, case["expect"])

    def test_every_code_is_known_and_the_main_failures_are_covered_by_a_vector(self) -> None:
        cases = json.loads(VECTORS.read_text(encoding="utf-8"))["cases"]
        used = {code for case in cases for _, code in case["expect"]}
        self.assertTrue(used <= set(CODES))
        self.assertTrue({"time-not-increasing", "zero-duration", "too-fast", "mixed-axes", "bad-point", "not-finite", "negative-time"} <= used)


class Refusals(unittest.TestCase):
    def test_the_validator_raises_naming_the_first_finding(self) -> None:
        points = [{"t": 0, "j1": 0}, {"t": 0, "j1": 1}, {"t": -1, "j1": 2}]
        with self.assertRaisesRegex(ContractValidationError, "point 1: zero-duration .*2 more"):
            validate_trajectory_timing(points)

    def test_a_valid_trajectory_returns_none(self) -> None:
        self.assertIsNone(validate_trajectory_timing([{"t": 0, "j1": 0}, {"t": 1, "j1": 1}], max_speed=2))

    def test_nan_and_infinity_are_refused_as_values_and_as_times(self) -> None:
        for bad in (float("nan"), float("inf")):
            self.assertEqual(trajectory_issues([{"t": 0, "j1": bad}]), [(0, "not-finite")])
            self.assertEqual(trajectory_issues([{"t": bad, "j1": 0}]), [(0, "not-finite")])

    def test_more_points_than_the_ceiling_are_refused_whole(self) -> None:
        points = [{"t": i, "j1": 0} for i in range(MAX_POINTS + 1)]
        self.assertEqual(trajectory_issues(points), [(-1, "too-many-points")])

    def test_a_bad_option_is_a_programming_error_not_a_finding(self) -> None:
        for bad in (0, -1, float("nan"), True):
            with self.assertRaises(ValueError):
                trajectory_issues([{"t": 0}], min_step_s=bad)


class SeededWalk(unittest.TestCase):
    def test_random_increasing_trajectories_pass_and_any_single_break_is_found(self) -> None:
        rng = random.Random(20240601)
        for _ in range(200):
            count = rng.randint(2, 40)
            t = 0.0
            points = []
            for _ in range(count):
                points.append({"t": t, "j1": rng.uniform(-1, 1), "j2": rng.uniform(-1, 1)})
                t += rng.uniform(0.01, 1.0)
            self.assertEqual(trajectory_issues(points), [])
            victim = rng.randint(1, count - 1)
            broken = [dict(p) for p in points]
            broken[victim]["t"] = broken[victim - 1]["t"] - rng.choice((0.0, 0.0005, 1.0))
            codes = {code for index, code in trajectory_issues(broken) if index == victim}
            self.assertTrue(codes & {"zero-duration", "time-not-increasing"}, (victim, codes))

    def test_an_integer_too_large_for_a_float_is_refused(self) -> None:
        self.assertEqual(trajectory_issues([{"t": 0, "j1": 10**400}]), [(0, "not-finite")])


class LimitsThatCannotBeComparedTests(unittest.TestCase):
    def test_a_limit_that_is_not_finite_and_positive_refuses_the_trajectory(self) -> None:
        from hydra_umc_sdk.trajectory_check import trajectory_issues

        points = [{"t": 0, "j1": 0}, {"t": 0.01, "j1": 1000}]
        for bad in (float("nan"), float("inf"), 0, -1, "fast", {"j1": float("nan")}):
            self.assertEqual(trajectory_issues(points, max_speed=bad), [(-1, "bad-limit")], repr(bad))


if __name__ == "__main__":
    unittest.main()
