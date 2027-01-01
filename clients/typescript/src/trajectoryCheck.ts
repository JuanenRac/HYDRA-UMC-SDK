// =============================================================================
// HYDRA-UMC-SDK - TypeScript reference client: timing check of a timed trajectory
// Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
// GPL-3.0-or-later - see LICENSE
// =============================================================================
// The same rules as the Python client (`trajectory_check.py`) on the shared cases of
// `conformance/trajectory/timing-vectors.json`: every value is a finite number, the list has
// 1 to MAX_TRAJECTORY_POINTS points with the same axes, `t` is at least 0 and strictly
// increasing, and no axis moves faster than `maxSpeed`. A trajectory that fails is refused
// whole; nothing is repaired.

import { ContractValidationError } from "./validation";

export const MAX_TRAJECTORY_POINTS = 10000;
export const DEFAULT_MIN_STEP_S = 1e-3;

export type TrajectoryCode =
  | "not-a-list"
  | "too-many-points"
  | "bad-point"
  | "not-finite"
  | "mixed-axes"
  | "negative-time"
  | "time-not-increasing"
  | "zero-duration"
  | "too-fast"
  | "bad-limit";

/** The index of the later point of a pair (-1 for the whole list) and the stable code. */
export type TrajectoryIssue = [number, TrajectoryCode];

export interface TrajectoryOptions {
  minStepS?: number;
  /** Axis units per second: one number for every axis, or one number per axis. */
  maxSpeed?: number | Readonly<Record<string, number>>;
}

type Point = Record<string, number>;

function isPoint(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value) && Object.prototype.hasOwnProperty.call(value, "t");
}

function tooFast(point: Point, previous: Point, step: number, axes: string[], maxSpeed: NonNullable<TrajectoryOptions["maxSpeed"]>): boolean {
  return axes.some((axis) => {
    const limit = typeof maxSpeed === "number" ? maxSpeed : Object.prototype.hasOwnProperty.call(maxSpeed, axis) ? maxSpeed[axis] : undefined;
    return limit !== undefined && Math.abs(point[axis]! - previous[axis]!) / step > limit;
  });
}

/** Every finding; an empty list means the timing is valid. */
export function trajectoryIssues(points: unknown, options: TrajectoryOptions = {}): TrajectoryIssue[] {
  const minStep = options.minStepS ?? DEFAULT_MIN_STEP_S;
  if (!Number.isFinite(minStep) || minStep <= 0) throw new RangeError("minStepS must be a finite number above zero");
  if (!Array.isArray(points)) return [[-1, "not-a-list"]];
  if (points.length < 1 || points.length > MAX_TRAJECTORY_POINTS) return [[-1, "too-many-points"]];
  const maxSpeed = options.maxSpeed;
  if (maxSpeed !== undefined) {
    // A limit that cannot be compared would switch the speed check off without a word.
    const limits: unknown[] = typeof maxSpeed === "object" && maxSpeed !== null ? Object.values(maxSpeed) : [maxSpeed];
    if (!limits.every((limit) => typeof limit === "number" && Number.isFinite(limit) && limit > 0)) return [[-1, "bad-limit"]];
  }
  const issues: TrajectoryIssue[] = [];
  let axes: string[] | null = null;
  let previous: Point | null = null;
  for (let index = 0; index < points.length; index += 1) {
    const raw: unknown = points[index];
    if (!isPoint(raw) || Object.keys(raw).length < 2) {
      issues.push([index, "bad-point"]);
      previous = null;
      continue;
    }
    if (!Object.values(raw).every((v) => typeof v === "number" && Number.isFinite(v))) {
      issues.push([index, "not-finite"]);
      previous = null;
      continue;
    }
    const point = raw as Point;
    const pointAxes = Object.keys(point).filter((k) => k !== "t").sort();
    if (axes === null) {
      axes = pointAxes;
    } else if (JSON.stringify(pointAxes) !== JSON.stringify(axes)) {
      issues.push([index, "mixed-axes"]);
      previous = null;
      continue;
    }
    if (point["t"]! < 0) issues.push([index, "negative-time"]);
    if (previous !== null) {
      const step = point["t"]! - previous["t"]!;
      if (step < 0) issues.push([index, "time-not-increasing"]);
      else if (step <= minStep) issues.push([index, "zero-duration"]);
      else if (options.maxSpeed !== undefined && tooFast(point, previous, step, axes, options.maxSpeed)) issues.push([index, "too-fast"]);
    }
    previous = point;
  }
  if (typeof maxSpeed === "object" && axes !== null) {
    const known = axes;
    if (Object.keys(maxSpeed).some((axis) => !known.includes(axis))) issues.push([-1, "bad-limit"]);
  }
  return issues;
}

/** Throws a ContractValidationError naming the first finding, or returns when the timing is valid. */
export function validateTrajectoryTiming(points: unknown, options: TrajectoryOptions = {}): void {
  const issues = trajectoryIssues(points, options);
  const first = issues[0];
  if (!first) return;
  const where = first[0] < 0 ? "the list" : `point ${first[0]}`;
  const more = issues.length > 1 ? ` (and ${issues.length - 1} more)` : "";
  throw new ContractValidationError("TimedTrajectory", `trajectory refused at ${where}: ${first[1]}${more}`);
}
