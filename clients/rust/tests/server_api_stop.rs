// =============================================================================
// HYDRA-UMC-SDK - Rust tests: global stop, sign-in and command sequence
// Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
// GPL-3.0-or-later - see LICENSE
// =============================================================================

use std::fs;
use std::path::PathBuf;

use serde_json::Value;

use hydra_umc_sdk::server_api::*;

fn cases() -> Value {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("..")
        .join("..")
        .join("conformance")
        .join("server-routes")
        .join("cases_stop.json");
    serde_json::from_str(&fs::read_to_string(path).expect("the stop cases exist"))
        .expect("valid JSON")
}

fn build(call: &str, args: &Value) -> Result<ServerRequest, ServerRequestError> {
    let text = |key: &str| args.get(key).and_then(Value::as_str);
    match call {
        "stopAll" => Ok(stop_all_request()),
        "stopAllRelease" => Ok(stop_all_release_request()),
        "login" => login_request(
            text("username").unwrap_or(""),
            text("password").unwrap_or(""),
            text("totp"),
        ),
        "refresh" => refresh_request(text("refreshToken").unwrap_or("")),
        _ => command_request_sequenced(
            args["robotId"].as_i64().unwrap_or(-1),
            text("command").unwrap_or(""),
            args.get("params"),
            None,
            None,
            args["seq"].as_i64().unwrap_or(0),
        ),
    }
}

#[test]
fn the_requests_of_the_shared_stop_cases() {
    for case in cases()["requests"].as_array().unwrap() {
        let request = build(case["call"].as_str().unwrap(), &case["args"]).unwrap();
        let expect = &case["expect"];
        assert_eq!(request.method, expect["method"].as_str().unwrap());
        assert_eq!(request.path, expect["path"].as_str().unwrap());
        assert_eq!(request.body.unwrap_or(Value::Null), expect["body"]);
    }
    for case in cases()["invalidRequests"].as_array().unwrap() {
        assert!(build(case["call"].as_str().unwrap(), &case["args"]).is_err());
    }
}

#[test]
fn the_stop_errors_have_their_own_kind() {
    for case in cases()["errors"].as_array().unwrap() {
        let status = case["status"].as_u64().unwrap() as u16;
        let error = parse_api_error(status, Some(&case["body"]));
        assert_eq!(error.code(), case["expect"]["code"].as_str());
        match case["expect"]["kind"].as_str().unwrap() {
            "stale-sequence" => assert!(matches!(
                error,
                ApiError::StaleSequence {
                    last_seq: Some(12),
                    ..
                }
            )),
            "global-stop-latched" => {
                assert!(matches!(error, ApiError::GlobalStopLatched { .. }))
            }
            _ => assert!(matches!(
                error,
                ApiError::RobotDisabled {
                    robot_id: Some(2),
                    ..
                }
            )),
        }
    }
}

#[test]
fn a_partly_failed_or_unreadable_stop_is_not_taken_as_done() {
    let responses = &cases()["responses"];
    assert!(!parse_stop_all(&responses["stopAll"]).unwrap().success);
    assert!(parse_stop_all(&serde_json::json!({ "stoppedCount": 1 })).is_err());
    let session = parse_session(&responses["session"]).unwrap();
    assert_eq!(session.token, "t-2");
    assert!(!format!("{session:?}").contains("r-2"));
}
