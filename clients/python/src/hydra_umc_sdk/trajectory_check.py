# =============================================================================
# HYDRA-UMC-SDK - Timing check of a timed trajectory
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The timing rules of a trajectory that carries a time on every point, the same for every service that plans, stores or plays one.

A timed trajectory is a list of points; each point has `t` (seconds from the start of the motion) and the same set of numeric axes (`j1` to `j6`, or `x`, `y`, `z`,
...). A controller that gets one with a time that goes back, two points at the same time or a sudden jump would divide by zero or ask for an infinite speed, so the
rules are checked before anything is stored or sent:

- every value is a finite number (never a boolean) and the list has 1 to `MAX_POINTS` points;
- all points carry the same axes;
- `t` is at least 0 and **strictly increasing**: a step of `min_step_s` or less (including zero) is refused, and so is a step backwards;
- a point has at least one axis besides `t`;
- when `max_speed` is given (axis units per second, one number for every axis or one number per axis), no axis moves faster than that between two points; every limit must
  be a finite number above zero and name an axis of the points (`bad-limit` otherwise).

Nothing is repaired: a trajectory that fails is refused whole, because a planner that drops points or stretches the time changes the motion that was approved.
The vectors in `conformance/trajectory/timing-vectors.json` are the shared cases for every client.
"""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from .validation import ContractValidationError

MAX_POINTS = 10000
DEFAULT_MIN_STEP_S = 1e-3
TIME_KEY = "t"

# The codes of the findings, stable: services and tests compare them, not the text.
CODES = ("not-a-list", "too-many-points", "bad-point", "not-finite", "mixed-axes", "negative-time", "time-not-increasing", "zero-duration", "too-fast", "bad-limit")


def _is_number(value: Any) -> bool:
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:  # an integer too large for a float is refused, not a crash
        return False


def trajectory_issues(
    points: Any,
    *,
    min_step_s: float = DEFAULT_MIN_STEP_S,
    max_speed: float | Mapping[str, float] | None = None,
) -> list[tuple[int, str]]:
    """Every finding as (index of the point, code); an empty list means the timing is valid. The index is that of the later point of a pair."""
    if type(min_step_s) not in (int, float) or not math.isfinite(min_step_s) or min_step_s <= 0:
        raise ValueError("min_step_s must be a finite number above zero")
    if not isinstance(points, Sequence) or isinstance(points, (str, bytes)):
        return [(-1, "not-a-list")]
    if not 1 <= len(points) <= MAX_POINTS:
        return [(-1, "too-many-points")]
    # A limit that cannot be compared would switch the speed check off without a word.
    if max_speed is not None:
        limits = list(max_speed.values()) if isinstance(max_speed, Mapping) else [max_speed]
        if not all(_is_number(limit) and limit > 0 for limit in limits):
            return [(-1, "bad-limit")]
    issues: list[tuple[int, str]] = []
    axes: tuple[str, ...] | None = None
    previous: Mapping[str, float] | None = None
    for index, point in enumerate(points):
        if not isinstance(point, Mapping) or TIME_KEY not in point or len(point) < 2:
            issues.append((index, "bad-point"))
            previous = None
            continue
        if not all(_is_number(v) for v in point.values()):
            issues.append((index, "not-finite"))
            previous = None
            continue
        point_axes = tuple(sorted(k for k in point if k != TIME_KEY))
        if axes is None:
            axes = point_axes
        elif point_axes != axes:
            issues.append((index, "mixed-axes"))
            previous = None
            continue
        if point[TIME_KEY] < 0:
            issues.append((index, "negative-time"))
        if previous is not None:
            step = point[TIME_KEY] - previous[TIME_KEY]
            if step < 0:
                issues.append((index, "time-not-increasing"))
            elif step <= min_step_s:
                issues.append((index, "zero-duration"))
            elif max_speed is not None and _too_fast(point, previous, step, axes or (), max_speed):
                issues.append((index, "too-fast"))
        previous = point
    if isinstance(max_speed, Mapping) and axes is not None and set(max_speed) - set(axes):
        issues.append((-1, "bad-limit"))  # a limit for an axis that does not exist (a misspelt name) limits nothing
    return issues


def _too_fast(point: Mapping[str, float], previous: Mapping[str, float], step: float, axes: tuple[str, ...], max_speed: float | Mapping[str, float]) -> bool:
    for axis in axes:
        limit = max_speed.get(axis) if isinstance(max_speed, Mapping) else max_speed
        if limit is None:
            continue
        if abs(point[axis] - previous[axis]) / step > limit:
            return True
    return False


def validate_trajectory_timing(points: Any, **options: Any) -> None:
    """Raises ContractValidationError naming the first finding, or returns when the timing is valid."""
    issues = trajectory_issues(points, **options)
    if issues:
        index, code = issues[0]
        where = "the list" if index < 0 else f"point {index}"
        raise ContractValidationError(f"trajectory refused at {where}: {code}" + (f" (and {len(issues) - 1} more)" if len(issues) > 1 else ""))
