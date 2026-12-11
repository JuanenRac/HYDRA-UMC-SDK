// Generated from the HYDRA-UMC JSON Schemas by tools/generate_types.py. Do not edit.
package hydra.umc.contracts

data class CanIds(
    val schema_version: String,
    val note: String? = null,
    val estop_id: Long,
    val slot_base: Long,
    val slot_window: Long,
    val slots: Long,
    val messages: List<CanIdsMessages>,
    val estop_frame: CanIdsEstopFrame? = null,
    val tool_head: CanIdsToolHead? = null
)

data class CanIdsMessages(
    val name: String,
    val offset: Long,
    val emitter: String
)

data class CanIdsEstopFrame(
    val dlc: Double,
    val bytes: Double,
    val kinds: Map<String, Long>,
    val trip_reasons: Map<String, Long>,
    val sources: Map<String, Long>
)

data class CanIdsToolHead(
    val source: String,
    val protocol_version: Long,
    val bit_rate_bps: Long,
    val bus: String,
    val messages: List<CanIdsToolHeadMessages>,
    val legacy_bit_rate_bps: Long? = null
)

data class CanIdsToolHeadMessages(
    val id: Long,
    val name: String,
    val direction: String
)

data class CanaryDeployResult(
    val schema_version: String? = null,
    val deployId: String,
    val proposalId: String,
    val projectName: String,
    val startedAt: String,
    val finishedAt: String,
    val promoted: Boolean,
    val stageReached: String,
    val buildOutput: String,
    val detail: String,
    val backupPath: String? = null,
    val patchPath: String? = null
)

data class Capability(
    val schema_version: String,
    val target: CapabilityTarget,
    val kind: String,
    val declared: Boolean,
    val last_checked_at_utc: String? = null,
    val checked_configuration: String? = null,
    val max_age_seconds: Double? = null,
    val last_check_outcome: String? = null,
    val last_check_reason: String? = null
)

data class CapabilityTarget(
    val kind: String,
    val id: String
)

data class CellPositions(
    val schema_version: String,
    val evidence: String,
    val observedAt: String? = null,
    val calibration_version: String? = null,
    val objects: List<CellPositionsObjects>? = null,
    val error: String? = null
)

data class CellPositionsObjects(
    val id: String,
    val position: CellPositionsObjectsPosition,
    val radiusM: Double
)

data class CellPositionsObjectsPosition(
    val x: Double,
    val y: Double,
    val z: Double
)

data class ChangeProposal(
    val schema_version: String? = null,
    val proposalId: String,
    val incidentId: String,
    val correlationId: String,
    val createdAt: String,
    val projectName: String,
    val description: String,
    val diff: String,
    val rationale: String,
    val status: String,
    val decidedBy: String? = null,
    val decidedAt: String? = null,
    val decisionReason: String? = null,
    val approvedContentDigest: String? = null,
    val allowProtectedPaths: Boolean? = null,
    val approvalExpiresAt: String? = null,
    val approvedBaseCommit: String? = null,
    val approvalSignature: String? = null,
    val generatedBy: String? = null
)

data class CommandLifecycleEvent(
    val schema_version: String,
    val operation_id: String,
    val robot_id: String,
    val command: String,
    val state: String,
    val at_utc: String,
    val sequence: Long,
    val reason: String? = null
)

data class ConfirmationProof(
    val schema_version: String,
    val kind: String,
    val action_id: String,
    val subject_id: String,
    val operator: String,
    val approved_at_ms: Long,
    val expires_at_ms: Long,
    val approval_id: String? = null,
    val signature: String
)

data class ConnectionClient(
    val schema_version: String,
    val id: String,
    val kind: String,
    val user: String? = null,
    val app_version: String? = null,
    val origin: String? = null,
    val two_factor: Boolean? = null,
    val first_seen_utc: String,
    val last_seen_utc: String,
    val last_failure_utc: String? = null,
    val active_sessions: Long,
    val logins_ok: Long,
    val logins_failed: Long,
    val ip: String? = null,
    val agent: String? = null
)

data class ConnectionEvent(
    val schema_version: String,
    val id: Long,
    val at_utc: String,
    val action: String,
    val client_kind: String,
    val client_id: String,
    val user: String? = null,
    val origin: String? = null,
    val two_factor: Boolean? = null,
    val app_version: String? = null,
    val ip: String? = null,
    val agent: String? = null
)

data class DetectionFrame(
    val schema_version: String,
    val frame_id: String,
    val capture_ts_utc: String,
    val box_unit: String,
    val detections: List<DetectionFrameDetections>,
    val session_id: String? = null,
    val model: DetectionFrameModel? = null
)

data class DetectionFrameDetections(
    val class_id: Long,
    val label: String,
    val score: Double,
    val box: DetectionFrameDetectionsBox
)

data class DetectionFrameDetectionsBox(
    val x_min: Double,
    val y_min: Double,
    val x_max: Double,
    val y_max: Double
)

data class DetectionFrameModel(
    val model_name: String,
    val model_version: String,
    val model_sha256: String,
    val hailo_arch: String,
    val pipeline_version: String
)

data class DeviceDescriptor(
    val schema_version: String,
    val node_id: String,
    val profile: String,
    val hostname: String,
    val machine: String,
    val operating_system: String,
    val kernel: String,
    val interfaces: List<String>
)

data class EcosystemHealth(
    val schema_version: String,
    val generated_at_utc: String,
    val available: Boolean,
    val summary: EcosystemHealthSummary,
    val services: List<EcosystemHealthServices>,
    val certificate: Any? = null,
    val warnings: List<EcosystemHealthWarnings>
)

data class EcosystemHealthSummary(
    val total: Long,
    val ok: Long,
    val degraded: Long,
    val down: Long,
    val unknown: Long,
    val drift: Long
)

data class EcosystemHealthServices(
    val name: String,
    val family: Any? = null,
    val role: Any? = null,
    val state: String,
    val reason: String,
    val version_expected: Any? = null,
    val version_reported: Any? = null,
    val drift: Boolean,
    val last_seen_utc: Any? = null,
    val latency_ms: Any? = null,
    val port: Any? = null,
    val health_path: Any? = null,
    val systemd_unit: Any? = null,
    val active_state: Any? = null
)

data class EcosystemHealthWarnings(
    val code: String,
    val service: String? = null
)

data class EventEnvelope(
    val schema_version: String,
    val event_id: String,
    val type: String,
    val source: String,
    val timestamp_utc: String,
    val sequence: Long,
    val correlation_id: String? = null
)

data class EvidenceBundle(
    val componentVersions: Map<String, Any?>,
    val relevantManifests: List<String>,
    val redactedLogExcerpts: List<String>,
    val reproductionSteps: List<String>,
    val failedTests: List<String>,
    val impact: String,
    val actionsAttempted: List<String>,
    val checksum: String,
    val date: String,
    val localValidationResult: String
)

data class FaultEvent(
    val schema: String,
    val source: String,
    val code: String,
    val state: String,
    val severity: String? = null,
    val robot_id: String? = null,
    val text: String? = null
)

data class FrameMeta(
    val schema_version: String,
    val frame_id: String,
    val capture_ts_utc: String,
    val width: Long,
    val height: Long,
    val pixel_format: String,
    val session_id: String? = null,
    val source_id: String? = null,
    val stride: Long? = null,
    val sequence: Long? = null
)

data class HealthReport(
    val schema_version: String,
    val state: String,
    val timestamp_utc: String,
    val checks: Map<String, Any?>
)

data class JetsonStatus(
    val schema_version: String,
    val zone_level: String,
    val cpu_pct: Long,
    val temperature_c: Double,
    val camera_picture: Boolean,
    val uptime_s: Long
)

data class JointPoses(
    val schema_version: String,
    val frame: String,
    val checked: Boolean? = null,
    val note: String? = null,
    val poses: List<JointPosesPoses>
)

data class JointPosesPoses(
    val joint: String,
    val position: JointPosesPosesPosition,
    val quaternion: JointPosesPosesQuaternion
)

data class JointPosesPosesPosition(
    val x: Double,
    val y: Double,
    val z: Double
)

data class JointPosesPosesQuaternion(
    val w: Double,
    val x: Double,
    val y: Double,
    val z: Double
)

data class Kinematics(
    val schema_version: String,
    val note: String? = null,
    val models: Map<String, Any?>
)

data class MaintenanceIncident(
    val schema_version: String? = null,
    val incidentId: String,
    val sourceNode: String,
    val detectedAt: String,
    val severity: String,
    val component: String,
    val symptom: String,
    val evidenceRefs: List<String>,
    val redactionLevel: String,
    val requestedBy: String? = null,
    val correlationId: String
)

data class MotionProfile(
    val schema_version: String,
    val slow: MotionProfileSlow,
    val medium: MotionProfileMedium,
    val fast: MotionProfileFast,
    val maxPreset: String? = null,
    val defaultPreset: String? = null,
    val allowedTypes: List<String>? = null,
    val enabled: Boolean? = null
)

data class MotionProfileSlow(
    val tcp_speed_limit_mm_s: Double,
    val speed_pct: Double,
    val accel_pct: Double,
    val end_tolerance: MotionProfileSlowEndTolerance,
    val end_settle_ms: Long,
    val stop_ramp_ms: Long,
    val stop_min_speed_mm_s: Double,
    val deadline_ms: Long
)

data class MotionProfileSlowEndTolerance(
    val pos_mm: Double,
    val rot_deg: Double
)

data class MotionProfileMedium(
    val tcp_speed_limit_mm_s: Double,
    val speed_pct: Double,
    val accel_pct: Double,
    val end_tolerance: MotionProfileMediumEndTolerance,
    val end_settle_ms: Long,
    val stop_ramp_ms: Long,
    val stop_min_speed_mm_s: Double,
    val deadline_ms: Long
)

data class MotionProfileMediumEndTolerance(
    val pos_mm: Double,
    val rot_deg: Double
)

data class MotionProfileFast(
    val tcp_speed_limit_mm_s: Double,
    val speed_pct: Double,
    val accel_pct: Double,
    val end_tolerance: MotionProfileFastEndTolerance,
    val end_settle_ms: Long,
    val stop_ramp_ms: Long,
    val stop_min_speed_mm_s: Double,
    val deadline_ms: Long
)

data class MotionProfileFastEndTolerance(
    val pos_mm: Double,
    val rot_deg: Double
)

data class MotionRequest(
    val schema_version: String,
    val motion_type: String,
    val target: MotionRequestTarget,
    val preset: String? = null,
    val speed_pct: Double? = null,
    val accel_pct: Double? = null,
    val end_tolerance: MotionRequestEndTolerance? = null,
    val end_settle_ms: Long? = null,
    val stop_ramp_ms: Long? = null,
    val stop_min_speed_mm_s: Double? = null,
    val tcp_speed_limit_mm_s: Double? = null,
    val max_plans: Long? = null,
    val max_attempts: Long? = null,
    val deadline_ms: Long? = null,
    val valid_for_ms: Long? = null,
    val request_id: String? = null,
    val seq: Long? = null,
    val dry_run: Boolean? = null
)

data class MotionRequestTarget(
    val joints: MotionRequestTargetJoints? = null,
    val pose: MotionRequestTargetPose? = null,
    val via: MotionRequestTargetVia? = null,
    val axis: String? = null,
    val amount: Double? = null,
    val absolute: Boolean? = null
)

data class MotionRequestTargetJoints(
    val j1: Double,
    val j2: Double,
    val j3: Double,
    val j4: Double,
    val j5: Double,
    val j6: Double
)

data class MotionRequestTargetPose(
    val x: Double,
    val y: Double,
    val z: Double,
    val a: Double,
    val b: Double,
    val c: Double,
    val frame: String
)

data class MotionRequestTargetVia(
    val x: Double,
    val y: Double,
    val z: Double,
    val a: Double,
    val b: Double,
    val c: Double,
    val frame: String
)

data class MotionRequestEndTolerance(
    val pos_mm: Double,
    val rot_deg: Double
)

data class NodeSnapshot(
    val schema_version: String? = null,
    val sourceNode: String,
    val collectedAt: String,
    val correlationId: String,
    val projects: List<NodeSnapshotProjects>,
    val manifestIssues: List<NodeSnapshotManifestIssues>,
    val systemdAvailable: Boolean? = null,
    val systemdUnavailableReason: String? = null,
    val serviceHealth: List<NodeSnapshotServiceHealth>,
    val httpHealth: List<NodeSnapshotHttpHealth>,
    val incidents: List<NodeSnapshotIncidents>,
    val hostHealth: NodeSnapshotHostHealth? = null
)

data class NodeSnapshotProjects(
    val name: String,
    val version: String,
    val maturity: String,
    val manifestPath: String
)

data class NodeSnapshotManifestIssues(
    val path: String,
    val reason: String
)

data class NodeSnapshotServiceHealth(
    val unitName: String,
    val active: Boolean,
    val detail: String
)

data class NodeSnapshotHttpHealth(
    val url: String,
    val reachable: Boolean,
    val statusCode: Long? = null,
    val detail: String
)

data class NodeSnapshotIncidents(
    val schema_version: String? = null,
    val incidentId: String,
    val sourceNode: String,
    val detectedAt: String,
    val severity: String,
    val component: String,
    val symptom: String,
    val evidenceRefs: List<String>,
    val redactionLevel: String,
    val requestedBy: String? = null,
    val correlationId: String
)

data class NodeSnapshotHostHealth(
    val disks: List<NodeSnapshotHostHealthDisks>,
    val thermal: NodeSnapshotHostHealthThermal,
    val backups: NodeSnapshotHostHealthBackups? = null
)

data class NodeSnapshotHostHealthDisks(
    val path: String,
    val freeBytes: Long? = null,
    val totalBytes: Long? = null,
    val freePercent: Double? = null,
    val error: String? = null
)

data class NodeSnapshotHostHealthThermal(
    val celsius: Double? = null,
    val throttledRaw: Long? = null,
    val throttledNow: List<String>,
    val throttledPast: List<String>,
    val vcgencmdAvailable: Boolean
)

data class NodeSnapshotHostHealthBackups(
    val directory: String,
    val count: Long? = null,
    val newestAgeDays: Double? = null,
    val error: String? = null
)

data class Operation(
    val schema_version: String,
    val operation_id: String,
    val correlation_id: String,
    val kind: String,
    val target: OperationTarget,
    val status: String,
    val status_reason: String? = null,
    val requested_at_utc: String,
    val updated_at_utc: String,
    val params: Map<String, Any?>,
    val error: OperationError? = null,
    val result: OperationResult? = null
)

data class OperationTarget(
    val kind: String,
    val id: String
)

data class OperationError(
    val code: String,
    val message: String
)

data class OperationResult(
    val run_id: String,
    val revision: String? = null,
    val origin: String,
    val observers_enabled: Boolean,
    val accepted_at_utc: String? = null,
    val executed_at_utc: String? = null,
    val observed_at_utc: String? = null,
    val outcome: String,
    val outcome_reason: String? = null
)

data class PoseEstimate(
    val schema_version: String,
    val frame_id: String,
    val session_id: String? = null,
    val capture_ts_utc: String,
    val estimates: List<PoseEstimateEstimates>
)

data class PoseEstimateEstimates(
    val detection_index: Long,
    val position: PoseEstimateEstimatesPosition,
    val orientation: PoseEstimateEstimatesOrientation,
    val confidence: Double
)

data class PoseEstimateEstimatesPosition(
    val x: Double,
    val y: Double,
    val z: Double
)

data class PoseEstimateEstimatesOrientation(
    val w: Double,
    val x: Double,
    val y: Double,
    val z: Double
)

data class Pose(
    val schema_version: String,
    val frame: String,
    val position: PosePosition,
    val orientation: PoseOrientation,
    val euler: PoseEuler? = null
)

data class PosePosition(
    val x: Double,
    val y: Double,
    val z: Double
)

data class PoseOrientation(
    val w: Double,
    val x: Double,
    val y: Double,
    val z: Double
)

data class PoseEuler(
    val roll: Double,
    val pitch: Double,
    val yaw: Double
)

data class ProductionEvent(
    val schema_version: String,
    val source_id: String,
    val at_utc: String,
    val good: Boolean,
    val cycle_time_s: Double,
    val job_id: String? = null,
    val reject_reason: String? = null
)

data class ProjectManifest(
    val schema_version: String,
    val ecosystem: String,
    val name: String,
    val version: String,
    val role: String,
    val stack: String,
    val technologies: List<String>,
    val deployment_target: String,
    val maturity: String,
    val evidence: String? = null,
    val hardware_bound: Boolean? = null,
    val depends_on: List<String>? = null,
    val deployment_target_note: String? = null,
    val service: ProjectManifestService? = null,
    val family: String,
    val parent: String? = null,
    val native_version: ProjectManifestNativeVersion,
    val build: String,
    val notes: String
)

data class ProjectManifestService(
    val port: Long? = null,
    val health_path: String? = null,
    val systemd_unit: String? = null,
    val grpc_port: Long? = null,
    val grpc_service: String? = null
)

data class ProjectManifestNativeVersion(
    val file: String,
    val pattern: Any? = null
)

data class RobotLiveness(
    val schema_version: String,
    val stale_after_s: Long,
    val robots: List<RobotLivenessRobots>
)

data class RobotLivenessRobots(
    val controller_id: String,
    val robot_id: Long,
    val state: String,
    val last_update_utc: String? = null,
    val age_s: Long? = null,
    val source: String? = null
)

data class RobotRoster(
    val schema_version: String,
    val robots: List<RobotRosterRobots>
)

data class RobotRosterRobots(
    val controller_id: String,
    val robot_id: Long,
    val online: Boolean,
    val playback: String
)

data class RobotState(
    val schema_version: String,
    val robot_id: String,
    val state: String,
    val source: String? = null,
    val updated_at_utc: String,
    val mission_id: String? = null,
    val battery_percent: Double? = null,
    val pose: RobotStatePose? = null
)

data class RobotStatePose(
    val schema_version: String,
    val frame: String,
    val position: RobotStatePosePosition,
    val orientation: RobotStatePoseOrientation
)

data class RobotStatePosePosition(
    val x: Double,
    val y: Double,
    val z: Double
)

data class RobotStatePoseOrientation(
    val w: Double,
    val x: Double,
    val y: Double,
    val z: Double
)

data class SafetyState(
    val schema_version: String,
    val state: String,
    val source: String,
    val timestamp_utc: String
)

data class SafetyZonesState(
    val sdkSafetyState: SafetyZonesStateSdkSafetyState,
    val sdkSafetyStateSignature: SafetyZonesStateSdkSafetyStateSignature? = null,
    val reason: String? = null,
    val armorInhibitOnly: Boolean? = null,
    val configSha256: String? = null,
    val separation: Map<String, Any?>? = null,
    val breaches: List<SafetyZonesStateBreaches>? = null,
    val breachCount: Long? = null,
    val estopRequestCount: Long? = null
)

data class SafetyZonesStateSdkSafetyState(
    val schema_version: String,
    val state: String,
    val source: String,
    val timestamp_utc: String
)

data class SafetyZonesStateSdkSafetyStateSignature(
    val alg: String,
    val key_id: String,
    val counter: Long,
    val sig: String
)

data class SafetyZonesStateBreaches(
    val zone_id: String,
    val level: String,
    val object_id: String
)

data class ScenarioOutcome(
    val schema_version: String,
    val scenario_id: String,
    val run_id: String,
    val base_fingerprint: String,
    val phase: String,
    val repro_case: String,
    val observed: ScenarioOutcomeObserved,
    val timestamp_utc: String,
    val fingerprint_kind: String? = null
)

data class ScenarioOutcomeObserved(
    val outcome: String,
    val exit_code: Long? = null,
    val evidence: String? = null
)

data class ServerDiscovery(
    val schema_version: String,
    val product: String,
    val remoteApiVersion: Long,
    val appVersion: String,
    val hostname: String,
    val controllerCount: Long,
    val robotCount: Long,
    val uptimeSeconds: Long
)

data class ToolArms(
    val schema_version: String,
    val ttlSeconds: Double,
    val arms: List<ToolArmsArms>,
    val armedCount: Long,
    val staleCount: Long
)

data class ToolArmsArms(
    val robot: String,
    val toolId: Long,
    val armed: Boolean,
    val by: String,
    val seq: Long,
    val ageSeconds: Double,
    val stale: Boolean
)

data class ToolDescriptor(
    val schema_version: String,
    val tool_id: Long,
    val name: String,
    val title: String,
    val kind: String,
    val category: String? = null,
    val hero_metric: ToolDescriptorHeroMetric? = null,
    val limits: ToolDescriptorLimits? = null,
    val watchdog_ms: Long? = null,
    val features: List<String>? = null,
    val expansion_board: String? = null,
    val min_firmware_version: String? = null
)

data class ToolDescriptorHeroMetric(
    val label: String,
    val unit: String
)

data class ToolDescriptorLimits(
    val default: Double,
    val min: Double,
    val max: Double
)

data class ToolState(
    val schema_version: String,
    val tool_id: Long,
    val state: String,
    val source: String,
    val timestamp_utc: String,
    val firmware_version: String? = null,
    val can: ToolStateCan? = null,
    val temperature_c: Double? = null,
    val setpoint_c: Double? = null,
    val mcu_temp_c: Double? = null,
    val vdda_mv: Long? = null,
    val critical_error: Boolean? = null,
    val thermal_fault: String? = null
)

data class ToolStateCan(
    val state: String,
    val tec: Long? = null,
    val rec: Long? = null,
    val bus_off_count: Long? = null
)

data class TwinState(
    val schema_version: String,
    val source: String,
    val robot_id: String? = null,
    val frame: String,
    val timestamp_utc: String,
    val sequence: Long? = null,
    val joint_states: List<TwinStateJointStates>,
    val poses: List<TwinStatePoses>? = null
)

data class TwinStateJointStates(
    val name: String,
    val position: Double,
    val velocity: Double? = null,
    val effort: Double? = null
)

data class TwinStatePoses(
    val name: String,
    val pose: TwinStatePosesPose
)

data class TwinStatePosesPose(
    val schema_version: String,
    val frame: String,
    val position: TwinStatePosesPosePosition,
    val orientation: TwinStatePosesPoseOrientation
)

data class TwinStatePosesPosePosition(
    val x: Double,
    val y: Double,
    val z: Double
)

data class TwinStatePosesPoseOrientation(
    val w: Double,
    val x: Double,
    val y: Double,
    val z: Double
)

data class UpdateManifest(
    val schema_version: String,
    val project: String,
    val version: String,
    val artifact_url: String,
    val sha256: String,
    val signature: String? = null,
    val signature_alg: String? = null,
    val key_id: String? = null,
    val min_bootloader: String? = null,
    val target: String? = null
)

data class VelocityCommand(
    val schema_version: String,
    val vx: Double,
    val vy: Double,
    val vz: Double,
    val wroll: Double,
    val wpitch: Double,
    val wyaw: Double,
    val hold: Boolean,
    val issued_at_ms: Long,
    val valid_for_ms: Double,
    val seq: Long,
    val frame_id: String? = null,
    val gate: String? = null
)

data class VisibleDetections(
    val detections: List<VisibleDetectionsDetections>
)

data class VisibleDetectionsDetections(
    val label: String,
    val confidence: Double,
    val age_ms: Long
)

data class VisualTargetRequest(
    val schema_version: String,
    val frame_id: String,
    val current: VisualTargetRequestCurrent,
    val target: VisualTargetRequestTarget,
    val confidence: Double,
    val safety_state: String,
    val data_age_ms: Double? = null,
    val captured_at_utc: String? = null,
    val calibration_version: String? = null,
    val calibration_age_days: Double? = null
)

data class VisualTargetRequestCurrent(
    val x: Double,
    val y: Double,
    val z: Double,
    val roll: Double,
    val pitch: Double,
    val yaw: Double
)

data class VisualTargetRequestTarget(
    val x: Double,
    val y: Double,
    val z: Double,
    val roll: Double,
    val pitch: Double,
    val yaw: Double
)

data class VlaApproval(
    val approved: Boolean,
    val fingerprint: String,
    val robot_id: String,
    val operator: String,
    val approved_at_ms: Long,
    val expires_at_ms: Long,
    val signature: String
)
