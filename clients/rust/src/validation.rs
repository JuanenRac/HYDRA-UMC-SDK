// =============================================================================
// HYDRA-UMC-SDK - Rust reference client: real JSON Schema runtime validation
// Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
// GPL-3.0-or-later - see LICENSE
// =============================================================================

//! Real JSON Schema Draft 2020-12 runtime validation for the HYDRA-UMC-SDK
//! v1 contracts, backed by the [`jsonschema`] crate compiling this crate's
//! own vendored copy of each real `*.schema.json` (embedded at compile
//! time via `include_str!`, so a built binary needs no access to the
//! monorepo's `contracts/` directory at runtime - the same guarantee
//! `clients/go/validation.go`'s `//go:embed` and
//! `clients/typescript/src/validation.ts`'s vendored `schemas/` give their
//! own languages). `tests/schema_drift.rs` proves these embedded copies
//! stay byte-identical to `contracts/json-schema/v1/`.

use std::collections::HashMap;
use std::sync::OnceLock;

use serde_json::Value;
use sha2::{Digest, Sha256};

use crate::types::ContractManifest;

/// Raised on the first schema violation the underlying validator reports,
/// or on an unknown contract name. A real `std::error::Error` impl,
/// matching the Python client's `ContractValidationError` (a `ValueError`
/// subclass) and Go/TypeScript's own error types in spirit.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ContractValidationError {
    pub contract: String,
    pub message: String,
}

impl std::fmt::Display for ContractValidationError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{}: {}", self.contract, self.message)
    }
}

impl std::error::Error for ContractValidationError {}

/// Contract name -> vendored schema file name - the same names
/// documented in `docs/PYTHON_CLIENT.md`'s REQUIRED table for the Python
/// reference client, and the same mapping
/// `clients/go/validation.go`'s `contractFiles` and
/// `clients/typescript/src/validation.ts`'s `CONTRACT_FILES` use.
///
/// Real drift found while adding the Capability contract: this map
/// (unlike `SCHEMA_FILES` below, which embeds the raw bytes of every
/// vendored schema file) was still missing `ScenarioOutcome` and
/// `Operation` - both schemas had been embedded and vendored correctly,
/// but `validate("Operation", ...)`/`validate("ScenarioOutcome", ...)`
/// returned "unknown contract" for every real payload, silently, because
/// `tools/verify_contract_matrix.py`'s cross-client coverage check only
/// ever compared the Go and TypeScript clients against the published
/// schemas - it never looked at Rust at all. Both fixed here; see that
/// script's own new Rust coverage check for how this drift class is now
/// caught automatically going forward.
const CONTRACT_FILES: &[(&str, &str)] = &[
    ("DeviceDescriptor", "device-descriptor.schema.json"),
    ("EventEnvelope", "event-envelope.schema.json"),
    ("HealthReport", "health-report.schema.json"),
    ("ProjectManifest", "project-manifest.schema.json"),
    ("SafetyState", "safety-state.schema.json"),
    ("ServerDiscovery", "server-discovery.schema.json"),
    ("UpdateManifest", "update-manifest.schema.json"),
    ("ScenarioOutcome", "scenario-outcome.schema.json"),
    ("Operation", "operation.schema.json"),
    ("Capability", "capability.schema.json"),
    ("Pose", "pose.schema.json"),
    ("TwinState", "twin-state.schema.json"),
    ("RobotState", "robot-state.schema.json"),
    ("ConnectionEvent", "connection-event.schema.json"),
    ("ConnectionClient", "connection-client.schema.json"),
    ("ConfirmationProof", "confirmation-proof.schema.json"),
    ("VisibleDetections", "visible-detections.schema.json"),
    ("CellPositions", "cell-positions.schema.json"),
    ("MotionRequest", "motion-request.schema.json"),
    ("MotionProfile", "motion-profile.schema.json"),
    ("ProductionEvent", "production-event.schema.json"),
    ("EcosystemHealth", "ecosystem-health.schema.json"),
    ("RobotLiveness", "robot-liveness.schema.json"),
    ("RobotRoster", "robot-roster.schema.json"),
    (
        "CommandLifecycleEvent",
        "command-lifecycle-event.schema.json",
    ),
    ("VisualTargetRequest", "visual-target-request.schema.json"),
    ("VelocityCommand", "velocity-command.schema.json"),
    ("FrameMeta", "frame-meta.schema.json"),
    ("DetectionFrame", "detection-frame.schema.json"),
    ("PoseEstimate", "pose-estimate.schema.json"),
    ("JetsonStatus", "jetson-status.schema.json"),
    ("MaintenanceIncident", "maintenance-incident.schema.json"),
    ("ToolDescriptor", "tool-descriptor.schema.json"),
    ("ToolState", "tool-state.schema.json"),
    ("NodeSnapshot", "node-snapshot.schema.json"),
    ("ChangeProposal", "change-proposal.schema.json"),
    ("CanaryDeployResult", "canary-deploy-result.schema.json"),
    ("FaultEvent", "fault-event.schema.json"),
    ("SafetyZonesState", "safety-zones-state.schema.json"),
    ("ToolArms", "tool-arms.schema.json"),
    ("Kinematics", "kinematics.schema.json"),
    ("JointPoses", "joint-poses.schema.json"),
    ("CanIds", "can-ids.schema.json"),
    ("VlaApproval", "vla-approval.schema.json"),
    ("EvidenceBundle", "evidence-bundle.schema.json"),
];

/// Vendored schema file name -> raw JSON text, embedded at compile time.
/// `include_str!` is this crate's equivalent of Go's `//go:embed`: the
/// resulting binary carries these bytes and needs no filesystem access to
/// `contracts/json-schema/v1/` at runtime.
const SCHEMA_FILES: &[(&str, &str)] = &[
    (
        "device-descriptor.schema.json",
        include_str!("../schemas/device-descriptor.schema.json"),
    ),
    (
        "event-envelope.schema.json",
        include_str!("../schemas/event-envelope.schema.json"),
    ),
    (
        "health-report.schema.json",
        include_str!("../schemas/health-report.schema.json"),
    ),
    (
        "project-manifest.schema.json",
        include_str!("../schemas/project-manifest.schema.json"),
    ),
    (
        "safety-state.schema.json",
        include_str!("../schemas/safety-state.schema.json"),
    ),
    (
        "server-discovery.schema.json",
        include_str!("../schemas/server-discovery.schema.json"),
    ),
    (
        "update-manifest.schema.json",
        include_str!("../schemas/update-manifest.schema.json"),
    ),
    (
        "scenario-outcome.schema.json",
        include_str!("../schemas/scenario-outcome.schema.json"),
    ),
    (
        "operation.schema.json",
        include_str!("../schemas/operation.schema.json"),
    ),
    (
        "capability.schema.json",
        include_str!("../schemas/capability.schema.json"),
    ),
    (
        "pose.schema.json",
        include_str!("../schemas/pose.schema.json"),
    ),
    (
        "twin-state.schema.json",
        include_str!("../schemas/twin-state.schema.json"),
    ),
    (
        "robot-state.schema.json",
        include_str!("../schemas/robot-state.schema.json"),
    ),
    (
        "connection-event.schema.json",
        include_str!("../schemas/connection-event.schema.json"),
    ),
    (
        "connection-client.schema.json",
        include_str!("../schemas/connection-client.schema.json"),
    ),
    (
        "confirmation-proof.schema.json",
        include_str!("../schemas/confirmation-proof.schema.json"),
    ),
    (
        "cell-positions.schema.json",
        include_str!("../schemas/cell-positions.schema.json"),
    ),
    (
        "visible-detections.schema.json",
        include_str!("../schemas/visible-detections.schema.json"),
    ),
    (
        "motion-request.schema.json",
        include_str!("../schemas/motion-request.schema.json"),
    ),
    (
        "motion-profile.schema.json",
        include_str!("../schemas/motion-profile.schema.json"),
    ),
    (
        "production-event.schema.json",
        include_str!("../schemas/production-event.schema.json"),
    ),
    (
        "ecosystem-health.schema.json",
        include_str!("../schemas/ecosystem-health.schema.json"),
    ),
    (
        "robot-liveness.schema.json",
        include_str!("../schemas/robot-liveness.schema.json"),
    ),
    (
        "robot-roster.schema.json",
        include_str!("../schemas/robot-roster.schema.json"),
    ),
    (
        "command-lifecycle-event.schema.json",
        include_str!("../schemas/command-lifecycle-event.schema.json"),
    ),
    (
        "visual-target-request.schema.json",
        include_str!("../schemas/visual-target-request.schema.json"),
    ),
    (
        "velocity-command.schema.json",
        include_str!("../schemas/velocity-command.schema.json"),
    ),
    (
        "frame-meta.schema.json",
        include_str!("../schemas/frame-meta.schema.json"),
    ),
    (
        "detection-frame.schema.json",
        include_str!("../schemas/detection-frame.schema.json"),
    ),
    (
        "pose-estimate.schema.json",
        include_str!("../schemas/pose-estimate.schema.json"),
    ),
    (
        "jetson-status.schema.json",
        include_str!("../schemas/jetson-status.schema.json"),
    ),
    (
        "maintenance-incident.schema.json",
        include_str!("../schemas/maintenance-incident.schema.json"),
    ),
    (
        "tool-descriptor.schema.json",
        include_str!("../schemas/tool-descriptor.schema.json"),
    ),
    (
        "tool-state.schema.json",
        include_str!("../schemas/tool-state.schema.json"),
    ),
    (
        "node-snapshot.schema.json",
        include_str!("../schemas/node-snapshot.schema.json"),
    ),
    (
        "change-proposal.schema.json",
        include_str!("../schemas/change-proposal.schema.json"),
    ),
    (
        "canary-deploy-result.schema.json",
        include_str!("../schemas/canary-deploy-result.schema.json"),
    ),
    (
        "fault-event.schema.json",
        include_str!("../schemas/fault-event.schema.json"),
    ),
    (
        "safety-zones-state.schema.json",
        include_str!("../schemas/safety-zones-state.schema.json"),
    ),
    (
        "tool-arms.schema.json",
        include_str!("../schemas/tool-arms.schema.json"),
    ),
    (
        "kinematics.schema.json",
        include_str!("../schemas/kinematics.schema.json"),
    ),
    (
        "joint-poses.schema.json",
        include_str!("../schemas/joint-poses.schema.json"),
    ),
    (
        "can-ids.schema.json",
        include_str!("../schemas/can-ids.schema.json"),
    ),
    (
        "vla-approval.schema.json",
        include_str!("../schemas/vla-approval.schema.json"),
    ),
    (
        "evidence-bundle.schema.json",
        include_str!("../schemas/evidence-bundle.schema.json"),
    ),
];

/// This crate's embedded copy of `manifest.json` - the generated
/// integrity manifest listing every published v1 schema file and its
/// sha256 digest (see `contracts/generate_manifest.py`).
const MANIFEST_JSON: &str = include_str!("../schemas/manifest.json");

fn schema_text_for_file(file: &str) -> Option<&'static str> {
    SCHEMA_FILES
        .iter()
        .find(|(name, _)| *name == file)
        .map(|(_, text)| *text)
}

fn compiled_schemas() -> &'static HashMap<&'static str, jsonschema::Validator> {
    static SCHEMAS: OnceLock<HashMap<&'static str, jsonschema::Validator>> = OnceLock::new();
    SCHEMAS.get_or_init(|| {
        CONTRACT_FILES
            .iter()
            .map(|(contract, file)| {
                let raw = schema_text_for_file(file)
                    .unwrap_or_else(|| panic!("no embedded schema text for {contract} ({file})"));
                let schema: Value = serde_json::from_str(raw).unwrap_or_else(|error| {
                    panic!("embedded schema for {contract} is not valid JSON: {error}")
                });
                // should_validate_formats(true) makes `format: "date-time"`
                // (used by every timestamp_utc field) a real, enforced
                // check - format validation is draft-dependent and NOT
                // enabled by default in this crate, matching Go's
                // `AssertFormat = true` and TypeScript's `ajv-formats`.
                let validator = jsonschema::draft202012::options()
                    .should_validate_formats(true)
                    .build(&schema)
                    .unwrap_or_else(|error| {
                        panic!("embedded schema for {contract} does not compile: {error}")
                    });
                (*contract, validator)
            })
            .collect()
    })
}

/// Validate `payload` against the real, published v1 JSON Schema for
/// `contract`. Returns `Ok(())` for a valid payload, or the first schema
/// violation the underlying validator reports (or an unknown contract
/// name) as `Err(ContractValidationError)`. This enforces the real
/// Draft 2020-12 schema directly (compiled from this crate's vendored
/// copy), not a hand-reimplemented subset.
pub fn validate(contract: &str, payload: &Value) -> Result<(), ContractValidationError> {
    let schemas = compiled_schemas();
    let validator = schemas
        .get(contract)
        .ok_or_else(|| ContractValidationError {
            contract: contract.to_string(),
            message: "unknown contract".to_string(),
        })?;
    validator
        .validate(payload)
        .map_err(|error| ContractValidationError {
            contract: contract.to_string(),
            message: error.to_string(),
        })
}

/// `validate()` for a raw JSON document instead of an already-decoded
/// [`Value`].
pub fn validate_json(contract: &str, data: &str) -> Result<(), ContractValidationError> {
    let payload: Value = serde_json::from_str(data).map_err(|error| ContractValidationError {
        contract: contract.to_string(),
        message: format!("invalid JSON: {error}"),
    })?;
    validate(contract, &payload)
}

/// The contract names `validate()`/`validate_json()` accept, sorted.
pub fn known_contracts() -> Vec<&'static str> {
    let mut names: Vec<&'static str> = CONTRACT_FILES
        .iter()
        .map(|(contract, _)| *contract)
        .collect();
    names.sort_unstable();
    names
}

/// Decodes this crate's embedded `manifest.json`. It is data, not itself a
/// JSON Schema, so it has no `validate()` entry point of its own;
/// [`verify_contract_manifest`] checks it directly instead.
pub fn load_contract_manifest() -> Result<ContractManifest, ContractValidationError> {
    // The published manifest.json carries no byte order mark today, but an
    // editor on some platforms adds one (U+FEFF) when the file is saved.
    // serde_json does not skip it, so it is stripped here - the same handling
    // Go's utf8BOM trim and TypeScript's stripBom() give their own languages.
    let text = MANIFEST_JSON
        .strip_prefix('\u{FEFF}')
        .unwrap_or(MANIFEST_JSON);
    serde_json::from_str(text).map_err(|error| ContractValidationError {
        contract: "ContractManifest".to_string(),
        message: format!("cannot decode embedded manifest.json: {error}"),
    })
}

/// Recomputes the sha256 digest of every schema file this crate embeds
/// and compares it against `manifest.json`'s own claim for that file,
/// returning an error naming the first file whose embedded bytes do not
/// match - a real integrity check, not just a structural one, mirroring
/// Go's `VerifyContractManifest()` and TypeScript's
/// `verifyContractManifest()`.
pub fn verify_contract_manifest() -> Result<(), ContractValidationError> {
    let manifest = load_contract_manifest()?;
    for entry in &manifest.contracts {
        let raw = schema_text_for_file(&entry.file).ok_or_else(|| ContractValidationError {
            contract: "ContractManifest".to_string(),
            message: format!("manifest.json names {} but it is not embedded", entry.file),
        })?;
        let mut hasher = Sha256::new();
        hasher.update(raw.as_bytes());
        let actual = hasher
            .finalize()
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect::<String>();
        if actual != entry.sha256 {
            return Err(ContractValidationError {
                contract: "ContractManifest".to_string(),
                message: format!(
                    "{}: manifest.json sha256 {} does not match embedded file's actual sha256 {actual}",
                    entry.file, entry.sha256
                ),
            });
        }
    }
    Ok(())
}
