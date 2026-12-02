// =============================================================================
// HYDRA-UMC-SDK - Go reference client tests: the shared vectors of the motion contracts
// Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
// GPL-3.0-or-later - see LICENSE
// =============================================================================

package hydraumc

import (
	"encoding/json"
	"os"
	"path/filepath"
	"testing"
)

type motionVector struct {
	Name    string          `json:"name"`
	Payload json.RawMessage `json:"payload"`
}

type motionVectorSet struct {
	Valid   []motionVector `json:"valid"`
	Invalid []motionVector `json:"invalid"`
}

// TestMotionSchemaVectors checks the cases of conformance/motion/schema-vectors.json, the
// same ones the Python, Rust and TypeScript clients check: each valid payload is accepted and
// each invalid one is refused, whole.
func TestMotionSchemaVectors(t *testing.T) {
	path, err := filepath.Abs(filepath.Join("..", "..", "conformance", "motion", "schema-vectors.json"))
	if err != nil {
		t.Fatalf("cannot resolve the motion vectors: %v", err)
	}
	data, err := os.ReadFile(path)
	if err != nil {
		t.Skipf("motion vectors not found at %s (expected inside a HYDRA-UMC-SDK checkout)", path)
	}
	var doc map[string]json.RawMessage
	if err := json.Unmarshal(data, &doc); err != nil {
		t.Fatalf("the motion vectors are not JSON: %v", err)
	}
	for _, contract := range []string{"MotionRequest", "MotionProfile"} {
		var set motionVectorSet
		if err := json.Unmarshal(doc[contract], &set); err != nil {
			t.Fatalf("the vectors of %s are malformed: %v", contract, err)
		}
		if len(set.Valid) < 4 || len(set.Invalid) < 20 {
			t.Fatalf("%s: too few vectors (%d valid, %d invalid)", contract, len(set.Valid), len(set.Invalid))
		}
		for _, entry := range set.Valid {
			if err := ValidateJSON(contract, []byte(entry.Payload)); err != nil {
				t.Errorf("%s valid vector %q was refused: %v", contract, entry.Name, err)
			}
		}
		for _, entry := range set.Invalid {
			if err := ValidateJSON(contract, []byte(entry.Payload)); err == nil {
				t.Errorf("%s invalid vector %q was accepted", contract, entry.Name)
			}
		}
	}
}
