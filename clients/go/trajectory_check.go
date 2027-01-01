// =============================================================================
// HYDRA-UMC-SDK - Go reference client: timing check of a timed trajectory
// Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
// GPL-3.0-or-later - see LICENSE
// =============================================================================

package hydraumc

import (
	"errors"
	"fmt"
	"math"
	"slices"
)

// The limits of the timing check, the same as the Python client's.
const (
	MaxTrajectoryPoints = 10000
	DefaultMinStepS     = 1e-3
)

// TrajectoryIssue is one finding: the index of the later point of a pair (-1 for the
// whole list) and a stable code.
type TrajectoryIssue struct {
	Index int
	Code  string
}

// TrajectoryOptions holds the optional limits. A zero MinStepS means DefaultMinStepS.
// MaxSpeed (one number for every axis) or MaxSpeedByAxis, in axis units per second.
type TrajectoryOptions struct {
	MinStepS       float64
	MaxSpeed       *float64
	MaxSpeedByAxis map[string]float64
}

func trajectoryNumber(v any) (float64, bool) {
	var f float64
	switch n := v.(type) {
	case float64:
		f = n
	case float32:
		f = float64(n)
	case int:
		f = float64(n)
	case int64:
		f = float64(n)
	default:
		return 0, false
	}
	return f, !math.IsNaN(f) && !math.IsInf(f, 0)
}

// TrajectoryIssues returns every finding of a decoded JSON list of points; an empty
// result means the timing is valid. Nothing is repaired: a trajectory with a finding is
// refused whole.
func TrajectoryIssues(points any, options TrajectoryOptions) ([]TrajectoryIssue, error) {
	minStep := options.MinStepS
	if minStep == 0 {
		minStep = DefaultMinStepS
	}
	if math.IsNaN(minStep) || math.IsInf(minStep, 0) || minStep < 0 {
		return nil, errors.New("MinStepS must be a finite number above zero")
	}
	list, ok := points.([]any)
	if !ok {
		return []TrajectoryIssue{{-1, "not-a-list"}}, nil
	}
	if len(list) < 1 || len(list) > MaxTrajectoryPoints {
		return []TrajectoryIssue{{-1, "too-many-points"}}, nil
	}
	// A limit that cannot be compared would switch the speed check off without a word.
	usable := func(limit float64) bool { return limit > 0 && !math.IsInf(limit, 0) }
	if options.MaxSpeedByAxis != nil {
		for _, limit := range options.MaxSpeedByAxis {
			if !usable(limit) {
				return []TrajectoryIssue{{-1, "bad-limit"}}, nil
			}
		}
	} else if options.MaxSpeed != nil && !usable(*options.MaxSpeed) {
		return []TrajectoryIssue{{-1, "bad-limit"}}, nil
	}
	issues := []TrajectoryIssue{}
	var axes []string
	var previous map[string]float64
	for index, raw := range list {
		object, isObject := raw.(map[string]any)
		if _, hasTime := object["t"]; !isObject || !hasTime || len(object) < 2 {
			issues = append(issues, TrajectoryIssue{index, "bad-point"})
			previous = nil
			continue
		}
		point := make(map[string]float64, len(object))
		pointAxes := []string{}
		finite := true
		for key, value := range object {
			number, good := trajectoryNumber(value)
			finite = finite && good
			point[key] = number
			if key != "t" {
				pointAxes = append(pointAxes, key)
			}
		}
		if !finite {
			issues = append(issues, TrajectoryIssue{index, "not-finite"})
			previous = nil
			continue
		}
		slices.Sort(pointAxes)
		if axes == nil {
			axes = pointAxes
		} else if !slices.Equal(pointAxes, axes) {
			issues = append(issues, TrajectoryIssue{index, "mixed-axes"})
			previous = nil
			continue
		}
		if point["t"] < 0 {
			issues = append(issues, TrajectoryIssue{index, "negative-time"})
		}
		if previous != nil {
			step := point["t"] - previous["t"]
			switch {
			case step < 0:
				issues = append(issues, TrajectoryIssue{index, "time-not-increasing"})
			case step <= minStep:
				issues = append(issues, TrajectoryIssue{index, "zero-duration"})
			case trajectoryTooFast(point, previous, step, axes, options):
				issues = append(issues, TrajectoryIssue{index, "too-fast"})
			}
		}
		previous = point
	}
	if axes != nil {
		for axis := range options.MaxSpeedByAxis {
			if !slices.Contains(axes, axis) {
				issues = append(issues, TrajectoryIssue{-1, "bad-limit"}) // a limit for an axis that does not exist limits nothing
				break
			}
		}
	}
	return issues, nil
}

func trajectoryTooFast(point, previous map[string]float64, step float64, axes []string, options TrajectoryOptions) bool {
	for _, axis := range axes {
		limit, limited := options.MaxSpeedByAxis[axis]
		if options.MaxSpeedByAxis == nil && options.MaxSpeed != nil {
			limit, limited = *options.MaxSpeed, true
		}
		if limited && math.Abs(point[axis]-previous[axis])/step > limit {
			return true
		}
	}
	return false
}

// ValidateTrajectoryTiming returns an error naming the first finding, or nil.
func ValidateTrajectoryTiming(points any, options TrajectoryOptions) error {
	issues, err := TrajectoryIssues(points, options)
	if err != nil || len(issues) == 0 {
		return err
	}
	where := "the list"
	if issues[0].Index >= 0 {
		where = fmt.Sprintf("point %d", issues[0].Index)
	}
	more := ""
	if len(issues) > 1 {
		more = fmt.Sprintf(" (and %d more)", len(issues)-1)
	}
	return fmt.Errorf("trajectory refused at %s: %s%s", where, issues[0].Code, more)
}
