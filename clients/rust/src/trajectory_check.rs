// =============================================================================
// HYDRA-UMC-SDK - Rust reference client: timing check of a timed trajectory
// Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
// GPL-3.0-or-later - see LICENSE
// =============================================================================
//! The same timing rules as the Python client (`trajectory_check.py`), on the shared cases of
//! `conformance/trajectory/timing-vectors.json`. Nothing is repaired: a trajectory with a
//! finding is refused whole.

use std::collections::BTreeMap;

use serde_json::Value;

/// The most points a trajectory may have.
pub const MAX_TRAJECTORY_POINTS: usize = 10_000;
/// A step of this many seconds or less is refused.
pub const DEFAULT_MIN_STEP_S: f64 = 1e-3;

/// The speed limit, in axis units per second.
#[derive(Debug, Clone)]
pub enum MaxSpeed {
    /// One number for every axis.
    All(f64),
    /// One number per axis; an axis without a number is free.
    PerAxis(BTreeMap<String, f64>),
}

/// The optional limits of the check.
#[derive(Debug, Clone)]
pub struct TrajectoryOptions {
    pub min_step_s: f64,
    pub max_speed: Option<MaxSpeed>,
}

impl Default for TrajectoryOptions {
    fn default() -> Self {
        Self {
            min_step_s: DEFAULT_MIN_STEP_S,
            max_speed: None,
        }
    }
}

/// One finding: the index of the later point of a pair (-1 for the whole list) and a stable code.
pub type TrajectoryIssue = (i64, &'static str);

fn too_fast(
    point: &BTreeMap<&str, f64>,
    previous: &BTreeMap<&str, f64>,
    step: f64,
    max_speed: &MaxSpeed,
) -> bool {
    point
        .iter()
        .filter(|(axis, _)| **axis != "t")
        .any(|(axis, value)| {
            let limit = match max_speed {
                MaxSpeed::All(limit) => Some(*limit),
                MaxSpeed::PerAxis(limits) => limits.get(*axis).copied(),
            };
            limit.is_some_and(|limit| (value - previous[axis]).abs() / step > limit)
        })
}

/// Every finding of a list of points; an empty list means the timing is valid.
///
/// # Errors
/// When `min_step_s` is not a finite number above zero.
pub fn trajectory_issues(
    points: &Value,
    options: &TrajectoryOptions,
) -> Result<Vec<TrajectoryIssue>, &'static str> {
    if !options.min_step_s.is_finite() || options.min_step_s <= 0.0 {
        return Err("min_step_s must be a finite number above zero");
    }
    let Some(list) = points.as_array() else {
        return Ok(vec![(-1, "not-a-list")]);
    };
    if list.is_empty() || list.len() > MAX_TRAJECTORY_POINTS {
        return Ok(vec![(-1, "too-many-points")]);
    }
    // A limit that cannot be compared would switch the speed check off without a word.
    let usable = |limit: &f64| limit.is_finite() && *limit > 0.0;
    let limits_are_usable = match &options.max_speed {
        Some(MaxSpeed::All(limit)) => usable(limit),
        Some(MaxSpeed::PerAxis(limits)) => limits.values().all(usable),
        None => true,
    };
    if !limits_are_usable {
        return Ok(vec![(-1, "bad-limit")]);
    }
    let mut issues = Vec::new();
    let mut axes: Option<Vec<&str>> = None;
    let mut previous: Option<BTreeMap<&str, f64>> = None;
    for (position, raw) in list.iter().enumerate() {
        let index = position as i64;
        let Some(object) = raw
            .as_object()
            .filter(|o| o.contains_key("t") && o.len() > 1)
        else {
            issues.push((index, "bad-point"));
            previous = None;
            continue;
        };
        let mut point = BTreeMap::new();
        for (key, value) in object {
            if let Some(number) = value.as_f64().filter(|n| n.is_finite()) {
                point.insert(key.as_str(), number);
            }
        }
        if point.len() != object.len() {
            issues.push((index, "not-finite"));
            previous = None;
            continue;
        }
        let point_axes: Vec<&str> = point.keys().copied().filter(|k| *k != "t").collect();
        match &axes {
            None => axes = Some(point_axes),
            Some(first) if *first != point_axes => {
                issues.push((index, "mixed-axes"));
                previous = None;
                continue;
            }
            Some(_) => {}
        }
        if point["t"] < 0.0 {
            issues.push((index, "negative-time"));
        }
        if let Some(before) = &previous {
            let step = point["t"] - before["t"];
            if step < 0.0 {
                issues.push((index, "time-not-increasing"));
            } else if step <= options.min_step_s {
                issues.push((index, "zero-duration"));
            } else if options
                .max_speed
                .as_ref()
                .is_some_and(|limit| too_fast(&point, before, step, limit))
            {
                issues.push((index, "too-fast"));
            }
        }
        previous = Some(point);
    }
    if let (Some(MaxSpeed::PerAxis(limits)), Some(axes)) = (&options.max_speed, &axes) {
        // a limit for an axis that does not exist limits nothing
        if limits.keys().any(|axis| !axes.contains(&axis.as_str())) {
            issues.push((-1, "bad-limit"));
        }
    }
    Ok(issues)
}
