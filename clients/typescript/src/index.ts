// =============================================================================
// HYDRA-UMC-SDK - TypeScript reference client: public entry point
// Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
// GPL-3.0-or-later - see LICENSE
// =============================================================================

export * from "./types";
export { validate, isValid, knownContracts, ContractValidationError } from "./validation";
export { loadContractManifest, verifyContractManifest } from "./manifest";
export * from "./serverApi";
export { rosterFromSettings } from "./roster";
export type { RobotRoster, RosterPlayback, RosterRobot } from "./roster";
export { trajectoryIssues, validateTrajectoryTiming, MAX_TRAJECTORY_POINTS, DEFAULT_MIN_STEP_S } from "./trajectoryCheck";
export type { TrajectoryCode, TrajectoryIssue, TrajectoryOptions } from "./trajectoryCheck";
