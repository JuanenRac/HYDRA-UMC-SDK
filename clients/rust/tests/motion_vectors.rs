// =============================================================================
// HYDRA-UMC-SDK - Rust reference client tests: the shared vectors of the motion contracts
// Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
// GPL-3.0-or-later - see LICENSE
// =============================================================================

use std::fs;
use std::path::PathBuf;

use serde_json::Value;

use hydra_umc_sdk::validate;

/// Checks the cases of `conformance/motion/schema-vectors.json`, the same ones the Python,
/// Go and TypeScript clients check: each valid payload is accepted and each invalid one is
/// refused, whole.
#[test]
fn motion_schema_vectors_get_their_verdict() {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("..")
        .join("..")
        .join("conformance")
        .join("motion")
        .join("schema-vectors.json");
    let Ok(text) = fs::read_to_string(&path) else {
        eprintln!("motion vectors not found; skipping (expected inside a HYDRA-UMC-SDK checkout)");
        return;
    };
    let doc: Value = serde_json::from_str(&text).expect("the motion vectors must be JSON");
    for contract in ["MotionRequest", "MotionProfile"] {
        for (kind, expected) in [("valid", true), ("invalid", false)] {
            let list = doc[contract][kind]
                .as_array()
                .unwrap_or_else(|| panic!("{contract} has no {kind} list"));
            assert!(list.len() >= 4, "{contract}: too few {kind} vectors");
            for entry in list {
                let name = entry["name"].as_str().unwrap_or("?");
                let verdict = validate(contract, &entry["payload"]).is_ok();
                assert_eq!(verdict, expected, "{contract} {kind} vector: {name}");
            }
        }
    }
}
