// =============================================================================
// HYDRA-UMC-SDK - TypeScript reference client tests: the shared vectors of the motion contracts
// Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
// GPL-3.0-or-later - see LICENSE
// =============================================================================

import assert from "node:assert/strict";
import * as fs from "node:fs";
import * as path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { type ContractName, isValid } from "../dist/index.js";

const here = path.dirname(fileURLToPath(import.meta.url));
const VECTORS = path.resolve(here, "..", "..", "..", "conformance", "motion", "schema-vectors.json");

interface Vector {
  name: string;
  payload: unknown;
}

// The cases the Python, Go and Rust clients check too: each valid payload is accepted and
// each invalid one is refused, whole.
test("the shared motion vectors get their verdict", { skip: !fs.existsSync(VECTORS) }, () => {
  const doc = JSON.parse(fs.readFileSync(VECTORS, "utf-8")) as Record<string, { valid: Vector[]; invalid: Vector[] }>;
  for (const contract of ["MotionRequest", "MotionProfile"] as ContractName[]) {
    const set = doc[contract];
    assert.ok(set, `${contract}: no vectors`);
    assert.ok(set.valid.length >= 4, `${contract}: too few valid vectors`);
    assert.ok(set.invalid.length >= 20, `${contract}: too few invalid vectors`);
    for (const entry of set.valid) {
      assert.equal(isValid(contract, entry.payload), true, `${contract} valid vector: ${entry.name}`);
    }
    for (const entry of set.invalid) {
      assert.equal(isValid(contract, entry.payload), false, `${contract} invalid vector: ${entry.name}`);
    }
  }
});
