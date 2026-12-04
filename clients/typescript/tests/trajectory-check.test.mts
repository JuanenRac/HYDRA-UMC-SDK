// =============================================================================
// HYDRA-UMC-SDK - TypeScript reference client tests: the shared vectors of the timing check
// Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
// GPL-3.0-or-later - see LICENSE
// =============================================================================

import assert from "node:assert/strict";
import * as fs from "node:fs";
import * as path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { ContractValidationError, trajectoryIssues, validateTrajectoryTiming } from "../dist/index.js";

const here = path.dirname(fileURLToPath(import.meta.url));
const VECTORS = path.resolve(here, "..", "..", "..", "conformance", "trajectory", "timing-vectors.json");

interface Case {
  name: string;
  points: unknown;
  options: { min_step_s?: number; max_speed?: number | Record<string, number> };
  expect: [number, string][];
}

test("the shared trajectory vectors give the same findings", { skip: !fs.existsSync(VECTORS) }, () => {
  const doc = JSON.parse(fs.readFileSync(VECTORS, "utf-8")) as { cases: Case[] };
  assert.ok(doc.cases.length >= 15);
  for (const c of doc.cases) {
    const options = { minStepS: c.options.min_step_s, maxSpeed: c.options.max_speed };
    assert.deepEqual(trajectoryIssues(c.points, options), c.expect, c.name);
  }
});

test("a value that is not finite and a wrong minimum step are refused", () => {
  assert.deepEqual(trajectoryIssues([{ t: 0, j1: Infinity }]), [[0, "not-finite"]]);
  assert.throws(() => trajectoryIssues([{ t: 0 }], { minStepS: 0 }), RangeError);
  assert.throws(() => validateTrajectoryTiming([]), ContractValidationError);
  validateTrajectoryTiming([{ t: 0, j1: 1 }]);
});
