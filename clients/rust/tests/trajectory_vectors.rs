// =============================================================================
// HYDRA-UMC-SDK - Rust reference client tests: the shared vectors of the timing check
// Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
// GPL-3.0-or-later - see LICENSE
// =============================================================================

use std::collections::BTreeMap;
use std::fs;
use std::path::PathBuf;

use serde_json::{Value, json};

use hydra_umc_sdk::trajectory_check::{MaxSpeed, TrajectoryOptions, trajectory_issues};

#[test]
fn the_shared_trajectory_vectors_give_the_same_findings() {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../conformance/trajectory/timing-vectors.json");
    let Ok(text) = fs::read_to_string(path) else {
        return; // a copy of the client without the shared vectors
    };
    let doc: Value = serde_json::from_str(&text).expect("the vectors are JSON");
    let cases = doc["cases"].as_array().expect("cases");
    assert!(cases.len() >= 15);
    for case in cases {
        let mut options = TrajectoryOptions::default();
        if let Some(step) = case["options"]["min_step_s"].as_f64() {
            options.min_step_s = step;
        }
        let limit = &case["options"]["max_speed"];
        if let Some(all) = limit.as_f64() {
            options.max_speed = Some(MaxSpeed::All(all));
        } else if let Some(per_axis) = limit.as_object() {
            let limits: BTreeMap<String, f64> = per_axis
                .iter()
                .map(|(axis, v)| (axis.clone(), v.as_f64().expect("a number")))
                .collect();
            options.max_speed = Some(MaxSpeed::PerAxis(limits));
        }
        let found = trajectory_issues(&case["points"], &options).expect("valid options");
        let found: Vec<Value> = found.iter().map(|(i, code)| json!([i, code])).collect();
        assert_eq!(Value::Array(found), case["expect"], "{}", case["name"]);
    }
}

#[test]
fn a_wrong_minimum_step_is_an_error() {
    let options = TrajectoryOptions {
        min_step_s: 0.0,
        max_speed: None,
    };
    assert!(trajectory_issues(&json!([{"t": 0}]), &options).is_err());
}
