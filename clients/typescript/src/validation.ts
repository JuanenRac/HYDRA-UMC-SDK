// =============================================================================
// HYDRA-UMC-SDK - TypeScript reference client: real JSON Schema runtime validation
// Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
// GPL-3.0-or-later - see LICENSE
// =============================================================================

import * as fs from "node:fs";
import * as path from "node:path";
import Ajv2020, { type ErrorObject, type ValidateFunction } from "ajv/dist/2020";
import addFormats from "ajv-formats";

import type { ContractName } from "./types";

/**
 * Raised by `validate()` on the first schema violation Ajv reports, or on
 * an unknown contract name. A `ValueError`-shaped subclass, matching the
 * Python reference client's own `ContractValidationError`
 * (`clients/python/src/hydra_umc_sdk/validation.py`).
 */
export class ContractValidationError extends Error {
  readonly contract: string;
  readonly errors: ErrorObject[] | null | undefined;

  constructor(contract: string, message: string, errors?: ErrorObject[] | null) {
    super(`${contract}: ${message}`);
    this.name = "ContractValidationError";
    this.contract = contract;
    this.errors = errors;
  }
}

/**
 * Vendored schema file for each real payload contract this client
 * validates - the same names documented in docs/PYTHON_CLIENT.md's
 * REQUIRED table for the Python reference client.
 *
 * Found while adding the Operation contract: ScenarioOutcome had already
 * been published (schema vendored to schemas/, and wired into the Python
 * validator) but was never added here - `tools/verify_contract_matrix.py`
 * only ever cross-checked the Python validator against the schema files,
 * never this map, so a real drift between this client and the others
 * went uncaught. Fixed alongside adding Operation; see that script's own
 * new Go/TypeScript cross-check for how this drift class is now
 * detected automatically going forward.
 */
const CONTRACT_FILES: Record<ContractName, string> = {
  DeviceDescriptor: "device-descriptor.schema.json",
  HealthReport: "health-report.schema.json",
  SafetyState: "safety-state.schema.json",
  UpdateManifest: "update-manifest.schema.json",
  EventEnvelope: "event-envelope.schema.json",
  ServerDiscovery: "server-discovery.schema.json",
  ProjectManifest: "project-manifest.schema.json",
  ScenarioOutcome: "scenario-outcome.schema.json",
  Operation: "operation.schema.json",
  Capability: "capability.schema.json",
  Pose: "pose.schema.json",
  TwinState: "twin-state.schema.json",
  RobotState: "robot-state.schema.json",
  ConnectionEvent: "connection-event.schema.json",
  ConnectionClient: "connection-client.schema.json",
  ConfirmationProof: "confirmation-proof.schema.json",
  VisibleDetections: "visible-detections.schema.json",
  CellPositions: "cell-positions.schema.json",
  MotionRequest: "motion-request.schema.json",
  MotionProfile: "motion-profile.schema.json",
  ProductionEvent: "production-event.schema.json",
  EcosystemHealth: "ecosystem-health.schema.json",
  RobotLiveness: "robot-liveness.schema.json",
  RobotRoster: "robot-roster.schema.json",
  CommandLifecycleEvent: "command-lifecycle-event.schema.json",
  VisualTargetRequest: "visual-target-request.schema.json",
  VelocityCommand: "velocity-command.schema.json",
  FrameMeta: "frame-meta.schema.json",
  DetectionFrame: "detection-frame.schema.json",
  PoseEstimate: "pose-estimate.schema.json",
  JetsonStatus: "jetson-status.schema.json",
  MaintenanceIncident: "maintenance-incident.schema.json",
  ToolDescriptor: "tool-descriptor.schema.json",
  ToolState: "tool-state.schema.json",
  NodeSnapshot: "node-snapshot.schema.json",
  ChangeProposal: "change-proposal.schema.json",
  CanaryDeployResult: "canary-deploy-result.schema.json",
  FaultEvent: "fault-event.schema.json",
  SafetyZonesState: "safety-zones-state.schema.json",
  ToolArms: "tool-arms.schema.json",
  Kinematics: "kinematics.schema.json",
  JointPoses: "joint-poses.schema.json",
  CanIds: "can-ids.schema.json",
  VlaApproval: "vla-approval.schema.json",
  EvidenceBundle: "evidence-bundle.schema.json",
};

/**
 * This package's own vendored schema copies (schemas/*.json, shipped
 * alongside dist/ via package.json's "files"). __dirname resolves relative
 * to the *compiled* file, so this stays correct whether run from src/
 * (ts-node/native TS) or dist/ (tsc output) - both sit directly under
 * clients/typescript/, one level above schemas/.
 */
const SCHEMA_DIR = path.join(__dirname, "..", "schemas");

const ajv = new Ajv2020({ allErrors: true, strict: true });
addFormats(ajv);

const compiled = new Map<ContractName, ValidateFunction>();

function compiledValidator(contract: ContractName): ValidateFunction {
  const cached = compiled.get(contract);
  if (cached) {
    return cached;
  }
  const file = CONTRACT_FILES[contract];
  if (!file) {
    throw new ContractValidationError(contract, "unknown contract");
  }
  const schemaPath = path.join(SCHEMA_DIR, file);
  let schema: unknown;
  try {
    schema = JSON.parse(fs.readFileSync(schemaPath, "utf-8"));
  } catch (error) {
    throw new ContractValidationError(contract, `cannot load schema ${schemaPath}: ${(error as Error).message}`);
  }
  const validator = ajv.compile(schema as Record<string, unknown>);
  compiled.set(contract, validator);
  return validator;
}

/**
 * Validate `payload` against the real, published v1 JSON Schema for
 * `contract`. Throws `ContractValidationError` on the first violation Ajv
 * reports (all errors are still collected on `.errors`); returns nothing
 * on a valid payload. This enforces the full schema (via Ajv, a real
 * draft 2020-12 JSON Schema validator with `ajv-formats` enabled for
 * `format: "date-time"`), not a hand-reimplemented subset.
 */
export function validate(contract: ContractName, payload: unknown): void {
  const validator = compiledValidator(contract);
  const ok = validator(payload);
  if (!ok) {
    const message = ajv.errorsText(validator.errors, { separator: "; " });
    throw new ContractValidationError(contract, message, validator.errors);
  }
}

/** `validate()` as a boolean predicate instead of a throw/no-throw call. */
export function isValid(contract: ContractName, payload: unknown): boolean {
  try {
    validate(contract, payload);
    return true;
  } catch {
    return false;
  }
}

/** The contract names `validate()`/`isValid()` accept, sorted. */
export function knownContracts(): ContractName[] {
  return (Object.keys(CONTRACT_FILES) as ContractName[]).sort();
}
