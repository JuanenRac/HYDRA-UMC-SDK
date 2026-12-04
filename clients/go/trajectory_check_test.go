// =============================================================================
// HYDRA-UMC-SDK - Go reference client tests: the shared vectors of the timing check
// Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
// GPL-3.0-or-later - see LICENSE
// =============================================================================

package hydraumc

import (
	"encoding/json"
	"math"
	"os"
	"path/filepath"
	"testing"
)

func TestTrajectoryVectors(t *testing.T) {
	data, err := os.ReadFile(filepath.Join("..", "..", "conformance", "trajectory", "timing-vectors.json"))
	if err != nil {
		t.Skipf("shared vectors not present: %v", err)
	}
	var doc struct {
		Cases []struct {
			Name    string `json:"name"`
			Points  any    `json:"points"`
			Options struct {
				MinStepS float64 `json:"min_step_s"`
				MaxSpeed any     `json:"max_speed"`
			} `json:"options"`
			Expect [][2]any `json:"expect"`
		} `json:"cases"`
	}
	if err := json.Unmarshal(data, &doc); err != nil {
		t.Fatal(err)
	}
	if len(doc.Cases) < 15 {
		t.Fatalf("too few cases: %d", len(doc.Cases))
	}
	for _, c := range doc.Cases {
		options := TrajectoryOptions{MinStepS: c.Options.MinStepS}
		switch limit := c.Options.MaxSpeed.(type) {
		case float64:
			options.MaxSpeed = &limit
		case map[string]any:
			options.MaxSpeedByAxis = map[string]float64{}
			for axis, value := range limit {
				options.MaxSpeedByAxis[axis] = value.(float64)
			}
		}
		issues, err := TrajectoryIssues(c.Points, options)
		if err != nil {
			t.Fatalf("%s: %v", c.Name, err)
		}
		if len(issues) != len(c.Expect) {
			t.Fatalf("%s: got %v, want %v", c.Name, issues, c.Expect)
		}
		for i, want := range c.Expect {
			if issues[i].Index != int(want[0].(float64)) || issues[i].Code != want[1].(string) {
				t.Fatalf("%s: got %v, want %v", c.Name, issues, c.Expect)
			}
		}
	}
}

func TestTrajectoryRefusals(t *testing.T) {
	issues, err := TrajectoryIssues([]any{map[string]any{"t": 0, "j1": math.Inf(1)}}, TrajectoryOptions{})
	if err != nil || len(issues) != 1 || issues[0].Code != "not-finite" {
		t.Fatalf("a value that is not finite must be refused: %v %v", issues, err)
	}
	if _, err := TrajectoryIssues([]any{}, TrajectoryOptions{MinStepS: -1}); err == nil {
		t.Fatal("a negative minimum step must be an error")
	}
	if ValidateTrajectoryTiming([]any{}, TrajectoryOptions{}) == nil {
		t.Fatal("an empty list must be refused")
	}
	if err := ValidateTrajectoryTiming([]any{map[string]any{"t": 0, "j1": 1}}, TrajectoryOptions{}); err != nil {
		t.Fatal(err)
	}
}
