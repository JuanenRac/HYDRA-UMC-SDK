// =============================================================================
// HYDRA-UMC-SDK - Rust client of the claim, jog arming and safety-limit routes
// Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
// GPL-3.0-or-later - see LICENSE
// =============================================================================

//! Typed access to the routes of HYDRA-UMC-SERVER that decide who controls a
//! robot and how far a jog may go: `claim`, `release`, `jog-arm`,
//! `GET /api/claims`, `GET /api/safety-limits` and
//! `PUT /api/admin/safety-limits`, plus the optional `controllerId` of
//! `command`. The second block of the contract is here too: `GET /api/robot/:id`
//! with its revision, `If-Match` on `command`/`claim`/`release` (and the `412` it
//! can answer), the atomic `table` command, `GET /api/audit` and the `claims`
//! message of the WebSocket.
//!
//! This module builds requests and reads answers; it opens no connection, so
//! any HTTP stack (reqwest, ureq, hyper, ...) can carry them. Everything is
//! additive: a request without a controller id is the v1 request, unknown
//! response fields are ignored and an unknown error code stays a plain
//! [`ApiError::Other`]. The server decides; nothing here checks a limit, a
//! claim or an arming on its own.

use serde::{Deserialize, Serialize};
use serde_json::{Map, Value, json};
use std::fmt;

/// The header that names the controller of a request.
pub const CONTROLLER_ID_HEADER: &str = "X-Controller-Id";

pub const CODE_OTHER_ACCOUNT: &str = "other-account";
pub const CODE_OTHER_CONTROLLER: &str = "other-controller";
pub const CODE_CONTROLLER_ID_REQUIRED: &str = "controller-id-required";
pub const CODE_INVALID_CONTROLLER_ID: &str = "invalid-controller-id";
pub const CODE_JOG_NOT_ARMED: &str = "jog-not-armed";
pub const CODE_REVISION_MISMATCH: &str = "revision-mismatch";
pub const CODE_TABLE_INVALID: &str = "table-invalid";
pub const CODE_TABLE_OUT_OF_LIMIT: &str = "table-out-of-limit";
pub const CODE_TABLE_MISSING: &str = "table-missing";
pub const CODE_STALE_SEQUENCE: &str = "stale-sequence";
pub const CODE_GLOBAL_STOP_LATCHED: &str = "global-stop-latched";
pub const CODE_ROBOT_DISABLED: &str = "robot-disabled";

/// 1 to 64 characters of letters, digits and `. _ : -`.
pub fn is_valid_controller_id(value: &str) -> bool {
    (1..=64).contains(&value.len())
        && value
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'.' | b'_' | b':' | b'-'))
}

/// A request the client refuses to build; nothing was sent.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ServerRequestError(pub String);

impl fmt::Display for ServerRequestError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

impl std::error::Error for ServerRequestError {}

/// An answer of the server that this client cannot read. The request WAS sent and may have been carried out: do not
/// repeat a command because of this error without looking at the robot first.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ServerResponseError(pub String);

impl fmt::Display for ServerResponseError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

impl std::error::Error for ServerResponseError {}

/// A claim on a robot.
#[derive(Debug, Clone, PartialEq, Deserialize, Serialize)]
pub struct Reservation {
    #[serde(rename = "ownerId", default)]
    pub owner_id: Value,
    #[serde(rename = "ownerUsername", default)]
    pub owner_username: String,
    #[serde(rename = "claimedAt", default)]
    pub claimed_at: f64,
    #[serde(rename = "expiresAt", default)]
    pub expires_at: f64,
    #[serde(rename = "controllerId", default)]
    pub controller_id: Option<String>,
}

/// The answer of `claim` and `release` (no reservation after a release).
#[derive(Debug, Clone, PartialEq, Deserialize)]
pub struct ClaimResult {
    #[serde(default)]
    pub reservation: Option<Reservation>,
    #[serde(rename = "reservationHistory", default)]
    pub history: Vec<Value>,
    /// The new revision of the robot, when the server sent one.
    #[serde(default)]
    pub revision: Option<String>,
}

/// The answer of `jog-arm`.
#[derive(Debug, Clone, PartialEq, Deserialize)]
pub struct JogArmResult {
    pub armed: bool,
    #[serde(rename = "expiresAt", default)]
    pub expires_at: Option<f64>,
    #[serde(rename = "ttlMs", default)]
    pub ttl_ms: Option<f64>,
}

/// One line of `GET /api/claims`. `cell_id` is the cell of the settings tree,
/// not a client; `controller_id` is `None` for a claim made without one.
#[derive(Debug, Clone, PartialEq, Deserialize)]
pub struct ClaimEntry {
    #[serde(rename = "robotId")]
    pub robot_id: i64,
    #[serde(rename = "robotName", default)]
    pub robot_name: Option<String>,
    #[serde(rename = "cellId", default)]
    pub cell_id: Value,
    #[serde(rename = "ownerId", default)]
    pub owner_id: Value,
    #[serde(rename = "ownerUsername", default)]
    pub owner_username: String,
    #[serde(rename = "controllerId", default)]
    pub controller_id: Option<String>,
    #[serde(rename = "claimedAt", default)]
    pub claimed_at: f64,
    #[serde(rename = "expiresAt", default)]
    pub expires_at: f64,
    /// When the arming of the jog of this robot ends, `None` when it is not armed.
    #[serde(rename = "jogArmedUntil", default)]
    pub jog_armed_until: Option<f64>,
}

/// The part of the safety limits that applies to one robot.
#[derive(Debug, Clone, PartialEq, Deserialize)]
pub struct RobotSafety {
    pub id: i64,
    #[serde(default)]
    pub model: Option<String>,
    #[serde(default)]
    pub jog: Value,
    #[serde(default)]
    pub temperature: Value,
    #[serde(rename = "jogArmedUntil", default)]
    pub jog_armed_until: Option<f64>,
}

/// The answer of `GET` and `PUT` of the safety limits; the sections stay as
/// the server sent them because the server owns their shape.
#[derive(Debug, Clone, PartialEq, Deserialize)]
pub struct SafetyLimitsView {
    #[serde(default)]
    pub limits: Value,
    #[serde(default)]
    pub defaults: Value,
    #[serde(rename = "hardLimits", default)]
    pub hard_limits: Value,
    #[serde(default)]
    pub robot: Option<RobotSafety>,
}

/// A request ready to send. `body` is `None` for a request without one.
#[derive(Debug, Clone, PartialEq)]
pub struct ServerRequest {
    pub method: &'static str,
    pub path: String,
    pub body: Option<Value>,
    /// Extra headers of the request (`If-Match`); empty when there are none.
    pub headers: Vec<(String, String)>,
}

fn check_robot(robot_id: i64) -> Result<(), ServerRequestError> {
    if robot_id < 0 {
        return Err(ServerRequestError("robotId must be 0 or more".into()));
    }
    Ok(())
}

fn controller(value: Option<&str>) -> Result<Option<&str>, ServerRequestError> {
    match value {
        Some(id) if !is_valid_controller_id(id) => Err(ServerRequestError(
            "controllerId must be 1 to 64 characters: letters, digits, . _ : -".into(),
        )),
        other => Ok(other),
    }
}

/// A finite number as JSON: a whole number is written without a fraction (`60000`, not `60000.0`).
fn finite(value: f64, name: &str) -> Result<Value, ServerRequestError> {
    if value.is_finite() {
        if value.fract() == 0.0 && value.abs() < 1e15 {
            Ok(json!(value as i64))
        } else {
            Ok(json!(value))
        }
    } else {
        Err(ServerRequestError(format!("{name} must be a number")))
    }
}

/// The optional fields of `claim`.
#[derive(Debug, Clone, Default)]
pub struct ClaimOptions<'a> {
    pub ttl_ms: Option<f64>,
    pub force: Option<bool>,
    pub reason: Option<&'a str>,
    pub controller_id: Option<&'a str>,
    /// The revision of the robot as `GET /api/robot/{id}` gave it (or `*`); `None`: unconditional.
    pub if_match: Option<&'a str>,
}

/// The `If-Match` header for a revision (quoted or not) or for `*`; none for `None`.
fn if_match_headers(value: Option<&str>) -> Result<Vec<(String, String)>, ServerRequestError> {
    match value {
        None => Ok(Vec::new()),
        Some(text) => {
            let trimmed = text.trim();
            if trimmed.is_empty() || text.contains(['\r', '\n']) {
                return Err(ServerRequestError(
                    "ifMatch must be a revision string".into(),
                ));
            }
            let header = if trimmed == "*" || trimmed.starts_with('"') || trimmed.starts_with("W/")
            {
                trimmed.to_string()
            } else {
                format!("\"{trimmed}\"")
            };
            Ok(vec![("If-Match".to_string(), header)])
        }
    }
}

/// Builds `POST /api/robot/{id}/claim`.
pub fn claim_request(
    robot_id: i64,
    options: &ClaimOptions,
) -> Result<ServerRequest, ServerRequestError> {
    check_robot(robot_id)?;
    let mut body = Map::new();
    if let Some(ttl) = options.ttl_ms {
        body.insert("ttlMs".into(), finite(ttl, "ttlMs")?);
    }
    if let Some(force) = options.force {
        body.insert("force".into(), json!(force));
    }
    if let Some(reason) = options.reason {
        body.insert("reason".into(), json!(reason));
    }
    if let Some(id) = controller(options.controller_id)? {
        body.insert("controllerId".into(), json!(id));
    }
    Ok(ServerRequest {
        method: "POST",
        path: format!("/api/robot/{robot_id}/claim"),
        body: Some(Value::Object(body)),
        headers: if_match_headers(options.if_match)?,
    })
}

/// Builds `POST /api/robot/{id}/release`.
pub fn release_request(
    robot_id: i64,
    reason: Option<&str>,
    controller_id: Option<&str>,
) -> Result<ServerRequest, ServerRequestError> {
    release_request_if_match(robot_id, reason, controller_id, None)
}

/// Builds `POST /api/robot/{id}/release` with an `If-Match` revision.
pub fn release_request_if_match(
    robot_id: i64,
    reason: Option<&str>,
    controller_id: Option<&str>,
    if_match: Option<&str>,
) -> Result<ServerRequest, ServerRequestError> {
    check_robot(robot_id)?;
    let mut body = Map::new();
    if let Some(reason) = reason {
        body.insert("reason".into(), json!(reason));
    }
    if let Some(id) = controller(controller_id)? {
        body.insert("controllerId".into(), json!(id));
    }
    Ok(ServerRequest {
        method: "POST",
        path: format!("/api/robot/{robot_id}/release"),
        body: Some(Value::Object(body)),
        headers: if_match_headers(if_match)?,
    })
}

/// Builds `POST /api/robot/{id}/jog-arm`.
pub fn jog_arm_request(
    robot_id: i64,
    armed: bool,
    ttl_ms: Option<f64>,
    controller_id: Option<&str>,
) -> Result<ServerRequest, ServerRequestError> {
    check_robot(robot_id)?;
    let mut body = Map::new();
    body.insert("armed".into(), json!(armed));
    if let Some(ttl) = ttl_ms {
        body.insert("ttlMs".into(), finite(ttl, "ttlMs")?);
    }
    if let Some(id) = controller(controller_id)? {
        body.insert("controllerId".into(), json!(id));
    }
    Ok(ServerRequest {
        method: "POST",
        path: format!("/api/robot/{robot_id}/jog-arm"),
        body: Some(Value::Object(body)),
        headers: Vec::new(),
    })
}

/// Builds `GET /api/claims`.
pub fn list_claims_request() -> ServerRequest {
    ServerRequest {
        method: "GET",
        path: "/api/claims".into(),
        body: None,
        headers: Vec::new(),
    }
}

/// Builds `GET /api/safety-limits`, with `?robotId=` when a robot is given.
pub fn safety_limits_request(robot_id: Option<i64>) -> ServerRequest {
    let path = match robot_id {
        Some(id) => format!("/api/safety-limits?robotId={id}"),
        None => "/api/safety-limits".into(),
    };
    ServerRequest {
        method: "GET",
        path,
        body: None,
        headers: Vec::new(),
    }
}

/// Builds `PUT /api/admin/safety-limits`; `patch` must be a JSON object.
pub fn update_safety_limits_request(patch: &Value) -> Result<ServerRequest, ServerRequestError> {
    if !patch.is_object() {
        return Err(ServerRequestError("patch must be an object".into()));
    }
    Ok(ServerRequest {
        method: "PUT",
        path: "/api/admin/safety-limits".into(),
        body: Some(patch.clone()),
        headers: Vec::new(),
    })
}

/// Builds `POST /api/robot/{id}/command` with the optional controller id.
pub fn command_request(
    robot_id: i64,
    command: &str,
    params: Option<&Value>,
    controller_id: Option<&str>,
) -> Result<ServerRequest, ServerRequestError> {
    command_request_if_match(robot_id, command, params, controller_id, None)
}

/// Builds `POST /api/robot/{id}/command` with the optional controller id and an `If-Match` revision.
pub fn command_request_if_match(
    robot_id: i64,
    command: &str,
    params: Option<&Value>,
    controller_id: Option<&str>,
    if_match: Option<&str>,
) -> Result<ServerRequest, ServerRequestError> {
    check_robot(robot_id)?;
    if command.is_empty() {
        return Err(ServerRequestError(
            "command must be a non-empty string".into(),
        ));
    }
    let mut body = Map::new();
    body.insert("command".into(), json!(command));
    if let Some(params) = params {
        body.insert("params".into(), params.clone());
    }
    if let Some(id) = controller(controller_id)? {
        body.insert("controllerId".into(), json!(id));
    }
    Ok(ServerRequest {
        method: "POST",
        path: format!("/api/robot/{robot_id}/command"),
        body: Some(Value::Object(body)),
        headers: if_match_headers(if_match)?,
    })
}

/// The optional fields of the `table` command.
#[derive(Debug, Clone, Default)]
pub struct TableOptions<'a> {
    pub rz: Option<f64>,
    /// `"absolute"` (the default) or `"relative"`.
    pub mode: Option<&'a str>,
    pub controller_id: Option<&'a str>,
    pub if_match: Option<&'a str>,
}

/// Builds one move of the XY table in one request. The server checks it as a whole against the
/// limits of the robot's model and applies all of it or none.
pub fn table_command_request(
    robot_id: i64,
    x: f64,
    y: f64,
    options: &TableOptions,
) -> Result<ServerRequest, ServerRequestError> {
    let mode = options.mode.unwrap_or("absolute");
    if mode != "absolute" && mode != "relative" {
        return Err(ServerRequestError(
            "mode must be \"absolute\" or \"relative\"".into(),
        ));
    }
    let mut params = Map::new();
    params.insert("x".into(), finite(x, "x")?);
    params.insert("y".into(), finite(y, "y")?);
    params.insert("mode".into(), json!(mode));
    if let Some(rz) = options.rz {
        params.insert("rz".into(), finite(rz, "rz")?);
    }
    command_request_if_match(
        robot_id,
        "table",
        Some(&Value::Object(params)),
        options.controller_id,
        options.if_match,
    )
}

/// Builds `GET /api/robot/{id}`.
pub fn get_robot_request(robot_id: i64) -> ServerRequest {
    ServerRequest {
        method: "GET",
        path: format!("/api/robot/{robot_id}"),
        body: None,
        headers: Vec::new(),
    }
}

/// The filters of `GET /api/audit`; `None` and `false` are not sent.
#[derive(Debug, Clone, Default)]
pub struct AuditQuery<'a> {
    pub limit: Option<i64>,
    pub after_seq: Option<i64>,
    pub kind: Option<&'a str>,
    pub robot_id: Option<i64>,
    pub verify: bool,
}

/// Builds `GET /api/audit` (administrators).
pub fn audit_request(query: &AuditQuery) -> Result<ServerRequest, ServerRequestError> {
    let mut parts: Vec<String> = Vec::new();
    if let Some(limit) = query.limit {
        parts.push(format!("limit={limit}"));
    }
    if let Some(after) = query.after_seq {
        parts.push(format!("afterSeq={after}"));
    }
    if let Some(kind) = query.kind {
        let valid = (1..=40).contains(&kind.len())
            && kind
                .bytes()
                .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'.' | b'_' | b'-'));
        if !valid {
            return Err(ServerRequestError("type must be a short plain name".into()));
        }
        parts.push(format!("type={kind}"));
    }
    if let Some(robot) = query.robot_id {
        parts.push(format!("robotId={robot}"));
    }
    if query.verify {
        parts.push("verify=1".into());
    }
    let path = if parts.is_empty() {
        "/api/audit".to_string()
    } else {
        format!("/api/audit?{}", parts.join("&"))
    };
    Ok(ServerRequest {
        method: "GET",
        path,
        body: None,
        headers: Vec::new(),
    })
}

/// `GET /api/robot/{id}`: the robot as the server holds it, its revision (the `ETag`) and its cell.
#[derive(Debug, Clone, PartialEq, Deserialize)]
pub struct RobotView {
    pub robot: Value,
    pub revision: String,
    #[serde(rename = "cellId", default)]
    pub cell_id: Value,
}

/// The position a table move ended in.
#[derive(Debug, Clone, PartialEq, Deserialize)]
pub struct TableApplied {
    #[serde(rename = "robotId")]
    pub robot_id: i64,
    pub x: f64,
    pub y: f64,
    #[serde(default)]
    pub rz: Option<f64>,
}

/// The answer of `command`: `revision` is the robot's new one, `applied` is set after a table move.
#[derive(Debug, Clone, PartialEq, Deserialize)]
pub struct CommandResult {
    #[serde(default)]
    pub success: bool,
    #[serde(rename = "affectedCount", default)]
    pub affected_count: Option<i64>,
    #[serde(default)]
    pub revision: Option<String>,
    #[serde(default)]
    pub applied: Option<TableApplied>,
    #[serde(default)]
    pub warnings: Vec<Value>,
}

impl CommandResult {
    /// True only when the server accepted the command and had no warning about it. `success` alone is not enough: a jog beyond a limit is
    /// answered `success: true` with a warning that says it was not applied.
    pub fn applied_in_full(&self) -> bool {
        self.success && self.warnings.is_empty()
    }
}

/// One line of the audit record.
#[derive(Debug, Clone, PartialEq, Deserialize)]
pub struct AuditEntry {
    pub seq: i64,
    #[serde(default)]
    pub ts: String,
    #[serde(rename = "type", default)]
    pub kind: String,
    #[serde(default)]
    pub outcome: String,
    #[serde(default)]
    pub prev: String,
    #[serde(default)]
    pub hash: String,
    #[serde(default)]
    pub username: Option<String>,
    #[serde(rename = "controllerId", default)]
    pub controller_id: Option<String>,
    #[serde(default)]
    pub ip: Option<String>,
    #[serde(rename = "robotId", default)]
    pub robot_id: Option<i64>,
    #[serde(default)]
    pub detail: Value,
}

/// `GET /api/audit`.
#[derive(Debug, Clone, PartialEq, Deserialize)]
pub struct AuditView {
    #[serde(default)]
    pub enabled: bool,
    #[serde(rename = "lockedOff", default)]
    pub locked_off: bool,
    #[serde(default)]
    pub entries: Vec<AuditEntry>,
    #[serde(default)]
    pub verification: Option<Value>,
}

fn decode<T: for<'de> Deserialize<'de>>(
    body: &Value,
    what: &str,
) -> Result<T, ServerResponseError> {
    if !body.is_object() {
        return Err(ServerResponseError(format!("{what} must be a JSON object")));
    }
    serde_json::from_value(body.clone())
        .map_err(|error| ServerResponseError(format!("{what}: {error}")))
}

/// Reads the answer of `claim` and `release`.
pub fn parse_claim_result(body: &Value) -> Result<ClaimResult, ServerResponseError> {
    decode(body, "claim answer")
}

/// Reads the answer of `jog-arm`; it must carry a boolean `armed`.
pub fn parse_jog_arm_result(body: &Value) -> Result<JogArmResult, ServerResponseError> {
    decode(body, "jog-arm answer")
}

/// Reads `GET /api/claims`.
pub fn parse_claims(body: &Value) -> Result<Vec<ClaimEntry>, ServerResponseError> {
    let claims = body
        .get("claims")
        .filter(|value| value.is_array())
        .ok_or_else(|| ServerResponseError("claims answer has no 'claims' list".into()))?;
    serde_json::from_value(claims.clone())
        .map_err(|error| ServerResponseError(format!("claim: {error}")))
}

/// Reads `GET /api/robot/{id}`; the answer must carry a revision.
pub fn parse_robot(body: &Value) -> Result<RobotView, ServerResponseError> {
    let view: RobotView = decode(body, "robot answer")?;
    if view.revision.is_empty() || !view.robot.is_object() {
        return Err(ServerResponseError(
            "robot answer has no 'revision' or no robot object".into(),
        ));
    }
    Ok(view)
}

/// Reads the answer of `command`.
pub fn parse_command_result(body: &Value) -> Result<CommandResult, ServerResponseError> {
    decode(body, "command answer")
}

/// Reads `GET /api/audit`.
pub fn parse_audit(body: &Value) -> Result<AuditView, ServerResponseError> {
    decode(body, "audit answer")
}

/// Reads the `claims` message of the WebSocket (sent to the clients that opened `/ws` with
/// `?remoteApiVersion=2`): the same list as `GET /api/claims`. `Ok(None)` for any other message.
pub fn parse_claims_event(message: &Value) -> Result<Option<Vec<ClaimEntry>>, ServerResponseError> {
    if message.get("type").and_then(Value::as_str) != Some("claims") {
        return Ok(None);
    }
    parse_claims(message).map(Some)
}

/// Reads `GET` and `PUT` of the safety limits.
pub fn parse_safety_limits(body: &Value) -> Result<SafetyLimitsView, ServerResponseError> {
    decode(body, "safety-limits answer")
}

/// An error answer of the server, told apart by its stable `code`.
#[derive(Debug, Clone, PartialEq)]
pub enum ApiError {
    /// Claimed by someone else: `code` is `other-account` or `other-controller`
    /// (`None` on a server that predates the codes).
    ClaimConflict {
        status: u16,
        message: String,
        code: Option<String>,
        reservation: Option<Reservation>,
    },
    /// The claim has a controller (409) or the server demands one to claim
    /// (400): send a `controllerId`.
    ControllerIdRequired {
        status: u16,
        message: String,
        reservation: Option<Reservation>,
    },
    /// The server refused the shape of the `controllerId` (400).
    InvalidControllerId { status: u16, message: String },
    /// A jog was refused because the robot is not armed (403).
    JogNotArmed { status: u16, message: String },
    /// `If-Match` did not agree with the robot (412): it changed since it was read. `revision`
    /// is the current one; read the robot again and retry.
    RevisionMismatch {
        status: u16,
        message: String,
        code: Option<String>,
        revision: Option<String>,
    },
    /// A table move was refused as a whole and nothing changed (400): `table-invalid`,
    /// `table-out-of-limit` or `table-missing`.
    TableMove {
        status: u16,
        message: String,
        code: Option<String>,
    },
    /// A motion command older than one already received (409): it was not applied; do not send it again.
    StaleSequence {
        status: u16,
        message: String,
        last_seq: Option<i64>,
    },
    /// The global stop is on (423): nothing moves until an administrator releases it.
    GlobalStopLatched { status: u16, message: String },
    /// The robot is in safe mode (423): only `stop`, `disable` and `enable` work on it.
    RobotDisabled {
        status: u16,
        message: String,
        robot_id: Option<i64>,
    },
    /// Any other error; an unknown `code` is kept.
    Other {
        status: u16,
        message: String,
        code: Option<String>,
    },
}

impl ApiError {
    pub fn status(&self) -> u16 {
        match self {
            ApiError::ClaimConflict { status, .. }
            | ApiError::ControllerIdRequired { status, .. }
            | ApiError::InvalidControllerId { status, .. }
            | ApiError::JogNotArmed { status, .. }
            | ApiError::RevisionMismatch { status, .. }
            | ApiError::TableMove { status, .. }
            | ApiError::StaleSequence { status, .. }
            | ApiError::GlobalStopLatched { status, .. }
            | ApiError::RobotDisabled { status, .. }
            | ApiError::Other { status, .. } => *status,
        }
    }

    pub fn code(&self) -> Option<&str> {
        match self {
            ApiError::ClaimConflict { code, .. }
            | ApiError::Other { code, .. }
            | ApiError::RevisionMismatch { code, .. }
            | ApiError::TableMove { code, .. } => code.as_deref(),
            ApiError::ControllerIdRequired { .. } => Some(CODE_CONTROLLER_ID_REQUIRED),
            ApiError::InvalidControllerId { .. } => Some(CODE_INVALID_CONTROLLER_ID),
            ApiError::JogNotArmed { .. } => Some(CODE_JOG_NOT_ARMED),
            ApiError::StaleSequence { .. } => Some(CODE_STALE_SEQUENCE),
            ApiError::GlobalStopLatched { .. } => Some(CODE_GLOBAL_STOP_LATCHED),
            ApiError::RobotDisabled { .. } => Some(CODE_ROBOT_DISABLED),
        }
    }

    pub fn message(&self) -> &str {
        match self {
            ApiError::ClaimConflict { message, .. }
            | ApiError::ControllerIdRequired { message, .. }
            | ApiError::InvalidControllerId { message, .. }
            | ApiError::JogNotArmed { message, .. }
            | ApiError::RevisionMismatch { message, .. }
            | ApiError::TableMove { message, .. }
            | ApiError::StaleSequence { message, .. }
            | ApiError::GlobalStopLatched { message, .. }
            | ApiError::RobotDisabled { message, .. }
            | ApiError::Other { message, .. } => message,
        }
    }

    /// The claim that blocks the caller, when the answer carried one.
    pub fn reservation(&self) -> Option<&Reservation> {
        match self {
            ApiError::ClaimConflict { reservation, .. }
            | ApiError::ControllerIdRequired { reservation, .. } => reservation.as_ref(),
            _ => None,
        }
    }
}

impl fmt::Display for ApiError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self.code() {
            Some(code) => write!(f, "{} {}: {}", self.status(), code, self.message()),
            None => write!(f, "{} {}", self.status(), self.message()),
        }
    }
}

impl std::error::Error for ApiError {}

/// Turns an error answer into the most specific typed error. `body` is the
/// decoded JSON, or `None` when the answer was not JSON.
pub fn parse_api_error(status: u16, body: Option<&Value>) -> ApiError {
    let message = body
        .and_then(|b| b.get("error"))
        .and_then(Value::as_str)
        .map(str::to_owned)
        .unwrap_or_else(|| format!("HTTP {status}"));
    let code = body
        .and_then(|b| b.get("code"))
        .and_then(Value::as_str)
        .map(str::to_owned);
    let reservation = body
        .and_then(|b| b.get("reservation"))
        .filter(|value| value.is_object())
        .and_then(|value| serde_json::from_value::<Reservation>(value.clone()).ok());
    match code.as_deref() {
        Some(CODE_CONTROLLER_ID_REQUIRED) => ApiError::ControllerIdRequired {
            status,
            message,
            reservation,
        },
        Some(CODE_OTHER_ACCOUNT) | Some(CODE_OTHER_CONTROLLER) => ApiError::ClaimConflict {
            status,
            message,
            code,
            reservation,
        },
        Some(CODE_INVALID_CONTROLLER_ID) => ApiError::InvalidControllerId { status, message },
        Some(CODE_JOG_NOT_ARMED) => ApiError::JogNotArmed { status, message },
        Some(CODE_STALE_SEQUENCE) => ApiError::StaleSequence {
            status,
            message,
            last_seq: body.and_then(|b| b.get("lastSeq")).and_then(Value::as_i64),
        },
        Some(CODE_GLOBAL_STOP_LATCHED) => ApiError::GlobalStopLatched { status, message },
        Some(CODE_ROBOT_DISABLED) => ApiError::RobotDisabled {
            status,
            message,
            robot_id: body.and_then(|b| b.get("robotId")).and_then(Value::as_i64),
        },
        _ if code.as_deref() == Some(CODE_REVISION_MISMATCH) || status == 412 => {
            ApiError::RevisionMismatch {
                status,
                message,
                code,
                revision: body
                    .and_then(|b| b.get("revision"))
                    .and_then(Value::as_str)
                    .map(str::to_owned),
            }
        }
        Some(CODE_TABLE_INVALID) | Some(CODE_TABLE_OUT_OF_LIMIT) | Some(CODE_TABLE_MISSING) => {
            ApiError::TableMove {
                status,
                message,
                code,
            }
        }
        _ if status == 409 && reservation.is_some() => ApiError::ClaimConflict {
            status,
            message,
            code,
            reservation,
        },
        _ => ApiError::Other {
            status,
            message,
            code,
        },
    }
}

// ---- Global stop, sign-in and command sequence ----

/// The answer of `POST /api/stop-all`. `success` is false when any robot could not be stopped.
#[derive(Debug, Clone, PartialEq, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct StopAllResult {
    pub success: bool,
    pub stopped_count: u64,
    pub failed_count: u64,
    #[serde(default)]
    pub persisted: bool,
    #[serde(default)]
    pub announced: Option<bool>,
    #[serde(default)]
    pub robots: Vec<Value>,
}

/// The answer of `login` and `refresh`. The server changes the refresh token on each use.
/// Its `Debug` text never shows the tokens.
#[derive(Clone, PartialEq, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Session {
    pub token: String,
    #[serde(default)]
    pub refresh_token: Option<String>,
    #[serde(default)]
    pub role: Option<String>,
}

impl fmt::Debug for Session {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "Session {{ role: {:?} }}", self.role)
    }
}

fn post(path: &str, body: Option<Value>) -> ServerRequest {
    ServerRequest {
        method: "POST",
        path: path.into(),
        body,
        headers: Vec::new(),
    }
}

fn filled<'a>(value: &'a str, name: &str) -> Result<&'a str, ServerRequestError> {
    if value.is_empty() {
        return Err(ServerRequestError(format!(
            "{name} must be a non-empty string"
        )));
    }
    Ok(value)
}

/// Builds `POST /api/stop-all`: stops every robot of the server.
pub fn stop_all_request() -> ServerRequest {
    post("/api/stop-all", None)
}

/// Builds `POST /api/stop-all/release` (administrators).
pub fn stop_all_release_request() -> ServerRequest {
    post("/api/stop-all/release", None)
}

/// Builds `POST /api/login`.
pub fn login_request(
    username: &str,
    password: &str,
    totp: Option<&str>,
) -> Result<ServerRequest, ServerRequestError> {
    let mut body = Map::new();
    body.insert("username".into(), json!(filled(username, "username")?));
    body.insert("password".into(), json!(filled(password, "password")?));
    if let Some(totp) = totp {
        body.insert("totp".into(), json!(filled(totp, "totp")?));
    }
    Ok(post("/api/login", Some(Value::Object(body))))
}

/// Builds `POST /api/refresh`.
pub fn refresh_request(refresh_token: &str) -> Result<ServerRequest, ServerRequestError> {
    let token = filled(refresh_token, "refresh_token")?;
    Ok(post("/api/refresh", Some(json!({ "refreshToken": token }))))
}

/// `command_request_if_match` with the number of a motion command (from 1 up), so the server
/// refuses one that arrives after a newer one.
pub fn command_request_sequenced(
    robot_id: i64,
    command: &str,
    params: Option<&Value>,
    controller_id: Option<&str>,
    if_match: Option<&str>,
    seq: i64,
) -> Result<ServerRequest, ServerRequestError> {
    if seq < 1 {
        return Err(ServerRequestError(
            "seq must be a whole number from 1 up".into(),
        ));
    }
    let mut request = command_request_if_match(robot_id, command, params, controller_id, if_match)?;
    if let Some(Value::Object(body)) = request.body.as_mut() {
        body.insert("seq".into(), json!(seq));
    }
    Ok(request)
}

/// Reads the answer of the global stop; without `success` and the counts it is not a confirmed stop.
pub fn parse_stop_all(body: &Value) -> Result<StopAllResult, ServerResponseError> {
    decode(body, "stop-all answer")
}

/// Reads the answer of `login` and `refresh`.
pub fn parse_session(body: &Value) -> Result<Session, ServerResponseError> {
    let session: Session = decode(body, "sign-in answer")?;
    if session.token.is_empty() {
        return Err(ServerResponseError("sign-in answer has no 'token'".into()));
    }
    Ok(session)
}
