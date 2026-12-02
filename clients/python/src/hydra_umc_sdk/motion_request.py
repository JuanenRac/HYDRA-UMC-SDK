# =============================================================================
# HYDRA-UMC-SDK - Motion request, version 2.0 (off by default)
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The `MotionRequest` and `MotionProfile` contracts: a declarative request to move a robot, and the presets it is clipped to.

Evidence: simulator. Nothing here has run on a real robot, and the numbers of `DEFAULT_PRESETS` are a starting point, not a measured value: the owner sets the
real ones for each machine in the `motion` section of the safety file of the server.

The rules, in the order they matter:

* The whole request is refused when any value is not understood (an unknown version, type or preset, a field that is not in the contract, a number out of its
  range, a value of the wrong type). Nothing is ignored, nothing is repaired, and no zero or null means "no limit".
* A request can only tighten what the machine allows. `effective_motion` takes the stricter of the request and the preset for every field and says what it
  changed; the server is the one place that clips, a client that clips differently loosens nothing.
* The emergency stop (`stop`, `stop-all`) is a version 1 command and never goes through this contract. `stop_ramp` is a controlled stop, not a safety stop.
* Everything is off until the machine turns it on: `enabled` of the profile is false when absent, and `effective_motion` refuses while it is.
"""

from __future__ import annotations

import copy
from typing import Any

from .contract_rules import IDENTIFIER, one_of, real, require_object, whole
from .validation import ContractValidationError

MOTION_TYPES = ("joint", "linear", "circular", "jog", "home", "stop_ramp")
PRESET_NAMES = ("slow", "medium", "fast")
JOINT_NAMES = ("j1", "j2", "j3", "j4", "j5", "j6")
POSE_FIELDS = ("x", "y", "z", "a", "b", "c", "frame")
AXES = ("x", "y", "z", "a", "b", "c")
DEFAULT_ALLOWED_TYPES = ("joint", "jog", "home", "stop_ramp")
DEFAULT_VALID_FOR_MS = 5000

# The hard ceilings: no file and no request can go above them.
HARD_TCP_SPEED_MM_S = 250
HARD_MAX_PLANS = 5
HARD_MAX_ATTEMPTS = 3

DEFAULT_PRESETS: dict[str, dict[str, Any]] = {
    "slow": {"tcp_speed_limit_mm_s": 50, "speed_pct": 30, "accel_pct": 30, "end_tolerance": {"pos_mm": 0.5, "rot_deg": 0.5}, "end_settle_ms": 300, "stop_ramp_ms": 400, "stop_min_speed_mm_s": 2, "deadline_ms": 120000},
    "medium": {"tcp_speed_limit_mm_s": 150, "speed_pct": 60, "accel_pct": 60, "end_tolerance": {"pos_mm": 1.0, "rot_deg": 1.0}, "end_settle_ms": 200, "stop_ramp_ms": 300, "stop_min_speed_mm_s": 5, "deadline_ms": 60000},
    "fast": {"tcp_speed_limit_mm_s": 250, "speed_pct": 100, "accel_pct": 100, "end_tolerance": {"pos_mm": 2.0, "rot_deg": 2.0}, "end_settle_ms": 100, "stop_ramp_ms": 250, "stop_min_speed_mm_s": 10, "deadline_ms": 30000},
}

_REQUEST_FIELDS = (
    "schema_version", "motion_type", "target", "preset", "speed_pct", "accel_pct", "end_tolerance", "end_settle_ms", "stop_ramp_ms", "stop_min_speed_mm_s",
    "tcp_speed_limit_mm_s", "max_plans", "max_attempts", "deadline_ms", "valid_for_ms", "request_id", "seq", "dry_run",
)
_PRESET_FIELDS = ("tcp_speed_limit_mm_s", "speed_pct", "accel_pct", "end_tolerance", "end_settle_ms", "stop_ramp_ms", "stop_min_speed_mm_s", "deadline_ms")
_TARGET_FIELDS = ("joints", "pose", "via", "axis", "amount", "absolute")
# For each motion type: the target fields it needs and the ones it may also carry.
_TARGET_RULES: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "joint": (("joints",), ()),
    "linear": (("pose",), ()),
    "circular": (("via", "pose"), ()),
    "jog": (("axis", "amount"), ("absolute",)),
    "home": ((), ()),
    "stop_ramp": ((), ()),
}


class MotionRefused(ContractValidationError):
    """The request is well formed but the machine does not take it (the switch is off, or the type is not allowed)."""


def _only(payload: dict[str, Any], allowed: tuple[str, ...], label: str) -> None:
    unknown = sorted(set(payload) - set(allowed))
    if unknown:
        raise ContractValidationError(f"{label}: unsupported field(s): {', '.join(unknown)}")


def _missing(payload: dict[str, Any], needed: tuple[str, ...], label: str) -> None:
    for name in needed:
        if name not in payload:
            raise ContractValidationError(f"{label}: missing required field: {name}")


def _version(payload: dict[str, Any]) -> None:
    value = payload["schema_version"]
    if not (isinstance(value, str) and value == "2.0"):
        raise ContractValidationError("schema_version must be '2.0'")


def _pose(value: Any, label: str) -> None:
    pose = require_object(value, label)
    _missing(pose, POSE_FIELDS, label)
    _only(pose, POSE_FIELDS, label)
    for name in POSE_FIELDS[:-1]:
        real(pose, name)
    frame = pose["frame"]
    if not (isinstance(frame, str) and IDENTIFIER.fullmatch(frame)):
        raise ContractValidationError(f"{label}.frame must be 1 to 64 letters, digits, dots, colons, dashes or underscores")


def _tolerance(value: Any, label: str) -> None:
    tolerance = require_object(value, label)
    _missing(tolerance, ("pos_mm", "rot_deg"), label)
    _only(tolerance, ("pos_mm", "rot_deg"), label)
    real(tolerance, "pos_mm", 0.01, 5.0)
    real(tolerance, "rot_deg", 0.01, 5.0)


def _target(request: dict[str, Any]) -> None:
    target = require_object(request["target"], "target")
    _only(target, _TARGET_FIELDS, "target")
    needed, optional = _TARGET_RULES[request["motion_type"]]
    _missing(target, needed, "target")
    _only(target, needed + optional, f"target of a {request['motion_type']} move")
    if "joints" in target:
        joints = require_object(target["joints"], "target.joints")
        _missing(joints, JOINT_NAMES, "target.joints")
        _only(joints, JOINT_NAMES, "target.joints")
        for name in JOINT_NAMES:
            real(joints, name)
    if "pose" in target:
        _pose(target["pose"], "target.pose")
    if "via" in target:
        _pose(target["via"], "target.via")
    if "axis" in target:
        one_of(target, "axis", AXES)
    if "amount" in target:
        real(target, "amount")
    if "absolute" in target and type(target["absolute"]) is not bool:
        raise ContractValidationError("target.absolute must be true or false")


def validate_motion_request(payload: dict[str, Any]) -> None:
    """The checks of the MotionRequest contract (version 2.0). Any value that is not understood refuses the whole request."""
    require_object(payload)
    _missing(payload, ("schema_version", "motion_type", "target"), "payload")
    _only(payload, _REQUEST_FIELDS, "payload")
    _version(payload)
    one_of(payload, "motion_type", MOTION_TYPES)
    _target(payload)
    if "preset" in payload:
        one_of(payload, "preset", (*PRESET_NAMES, "custom"))
    for name in ("speed_pct", "accel_pct"):
        if name in payload:
            real(payload, name, 1, 100)
    if "end_tolerance" in payload:
        _tolerance(payload["end_tolerance"], "end_tolerance")
    if "end_settle_ms" in payload:
        whole(payload, "end_settle_ms", 0, 5000)
    if "stop_ramp_ms" in payload:
        whole(payload, "stop_ramp_ms", 20, 2000)
    if "stop_min_speed_mm_s" in payload:
        real(payload, "stop_min_speed_mm_s", 0.5, 50)
    if "tcp_speed_limit_mm_s" in payload:
        real(payload, "tcp_speed_limit_mm_s", 1, HARD_TCP_SPEED_MM_S)
    if "max_plans" in payload:
        whole(payload, "max_plans", 1, HARD_MAX_PLANS)
    if "max_attempts" in payload:
        whole(payload, "max_attempts", 1, HARD_MAX_ATTEMPTS)
    if "deadline_ms" in payload:
        whole(payload, "deadline_ms", 100, 600000)
    if "valid_for_ms" in payload:
        whole(payload, "valid_for_ms", 100, 60000)
    if "request_id" in payload and not (isinstance(payload["request_id"], str) and IDENTIFIER.fullmatch(payload["request_id"])):
        raise ContractValidationError("request_id must be 1 to 64 letters, digits, dots, colons, dashes or underscores")
    if "seq" in payload:
        whole(payload, "seq", 1)
    if "dry_run" in payload and type(payload["dry_run"]) is not bool:
        raise ContractValidationError("dry_run must be true or false")


def _preset(value: Any, label: str) -> None:
    preset = require_object(value, label)
    _missing(preset, _PRESET_FIELDS, label)
    _only(preset, _PRESET_FIELDS, label)
    real(preset, "tcp_speed_limit_mm_s", 1, HARD_TCP_SPEED_MM_S)
    real(preset, "speed_pct", 1, 100)
    real(preset, "accel_pct", 1, 100)
    _tolerance(preset["end_tolerance"], f"{label}.end_tolerance")
    whole(preset, "end_settle_ms", 0, 5000)
    whole(preset, "stop_ramp_ms", 20, 2000)
    real(preset, "stop_min_speed_mm_s", 0.5, 50)
    whole(preset, "deadline_ms", 100, 600000)


def validate_motion_profile(payload: dict[str, Any]) -> None:
    """The checks of the MotionProfile contract (version 2.0): three complete presets, every number a ceiling within the hard ceilings."""
    require_object(payload)
    _missing(payload, ("schema_version", "slow", "medium", "fast"), "payload")
    _only(payload, ("schema_version", *PRESET_NAMES, "maxPreset", "defaultPreset", "allowedTypes", "enabled"), "payload")
    _version(payload)
    for name in PRESET_NAMES:
        _preset(payload[name], name)
    for name in ("maxPreset", "defaultPreset"):
        if name in payload:
            one_of(payload, name, PRESET_NAMES)
    if "allowedTypes" in payload:
        types = payload["allowedTypes"]
        if not isinstance(types, list):
            raise ContractValidationError("allowedTypes must be a list")
        if not all(isinstance(item, str) and item in MOTION_TYPES for item in types):
            raise ContractValidationError(f"allowedTypes must only hold {', '.join(MOTION_TYPES)}")
        if len(set(types)) != len(types):
            raise ContractValidationError("allowedTypes must not repeat a type")
    if "enabled" in payload and type(payload["enabled"]) is not bool:
        raise ContractValidationError("enabled must be true or false")


def motion_profile_issues(profile: dict[str, Any]) -> list[str]:
    """What the schema cannot say about a valid profile: the presets must not get stricter as they get faster, and the default may not be above the highest."""
    validate_motion_profile(profile)
    issues: list[str] = []
    for lower, upper in (("slow", "medium"), ("medium", "fast")):
        a, b = profile[lower], profile[upper]
        for name in ("tcp_speed_limit_mm_s", "speed_pct", "accel_pct", "stop_min_speed_mm_s"):
            if a[name] > b[name]:
                issues.append(f"{lower}.{name} is above {upper}.{name}")
        for name in ("pos_mm", "rot_deg"):
            if a["end_tolerance"][name] > b["end_tolerance"][name]:
                issues.append(f"{lower}.end_tolerance.{name} is looser than {upper}'s")
    ranks = {name: index for index, name in enumerate(PRESET_NAMES)}
    if ranks[profile.get("defaultPreset", "slow")] > ranks[profile.get("maxPreset", "slow")]:
        issues.append("defaultPreset is above maxPreset")
    return issues


def _clip(clipped: list[dict[str, Any]], field: str, requested: Any, applied: Any, reason: str) -> Any:
    if requested != applied:
        clipped.append({"field": field, "requested": requested, "applied": applied, "reason": reason})
    return applied


def effective_motion(request: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    """The request as the machine will take it: `{"effective": ..., "clipped": [...]}`.

    Every field takes the stricter of the request and the preset (a lower speed, a tighter tolerance, a longer settle, a ramp that is not shorter than the
    minimum, a shorter deadline). A field the request does not carry takes the value of the preset, never "no limit". `clipped` lists every value the request
    asked for and did not get. Raises `ContractValidationError` for a request or a profile that does not validate and `MotionRefused` while the profile is not
    enabled or when the type is not allowed.
    """
    validate_motion_request(request)
    validate_motion_profile(profile)
    if profile.get("enabled", False) is not True:
        raise MotionRefused("motion requests of version 2.0 are off")
    allowed = profile.get("allowedTypes", list(DEFAULT_ALLOWED_TYPES))
    if request["motion_type"] not in allowed:
        raise MotionRefused(f"motion type {request['motion_type']} is not allowed on this machine")
    ranks = {name: index for index, name in enumerate(PRESET_NAMES)}
    highest = profile.get("maxPreset", "slow")
    asked = request.get("preset", profile.get("defaultPreset", "slow"))
    clipped: list[dict[str, Any]] = []
    base = highest if asked == "custom" else asked
    if ranks[base] > ranks[highest]:
        base = highest
        _clip(clipped, "preset", asked, base, "above the highest preset the machine allows")
    limit = profile[base]

    def lower(name: str, reason: str = "above the ceiling of the preset") -> Any:
        wanted = request.get(name, limit[name])
        return _clip(clipped, name, request.get(name), min(wanted, limit[name]), reason) if name in request else limit[name]

    def higher(name: str, reason: str) -> Any:
        wanted = request.get(name, limit[name])
        return _clip(clipped, name, request.get(name), max(wanted, limit[name]), reason) if name in request else limit[name]

    tolerance = dict(limit["end_tolerance"])
    if "end_tolerance" in request:
        for name in ("pos_mm", "rot_deg"):
            tolerance[name] = _clip(clipped, f"end_tolerance.{name}", request["end_tolerance"][name], min(request["end_tolerance"][name], limit["end_tolerance"][name]), "looser than the preset")
    effective: dict[str, Any] = {
        "schema_version": "2.0",
        "motion_type": request["motion_type"],
        "target": copy.deepcopy(request["target"]),
        "preset": asked if asked == "custom" else base,
        "limits_of": base,
        "speed_pct": lower("speed_pct"),
        "accel_pct": lower("accel_pct"),
        "end_tolerance": tolerance,
        "end_settle_ms": higher("end_settle_ms", "shorter than the preset"),
        "stop_ramp_ms": higher("stop_ramp_ms", "shorter than the minimum of the machine"),
        "stop_min_speed_mm_s": lower("stop_min_speed_mm_s", "above the threshold of the preset"),
        "tcp_speed_limit_mm_s": lower("tcp_speed_limit_mm_s"),
        "max_plans": request.get("max_plans", 1),
        "max_attempts": request.get("max_attempts", 1),
        "deadline_ms": lower("deadline_ms", "longer than the preset allows"),
        "valid_for_ms": request.get("valid_for_ms", DEFAULT_VALID_FOR_MS),
        "dry_run": request.get("dry_run", False),
    }
    for name in ("request_id", "seq"):
        if name in request:
            effective[name] = request[name]
    return {"effective": effective, "clipped": clipped}


def motion_request_is_current(valid_for_ms: int, issued_at_ms: int, now_ms: int) -> bool:
    """True while a request may still be acted on. A request from the future, an age that is not a number and a validity that is not a whole number of
    milliseconds are never current; the clock is the one of the server, so a clock that cannot be trusted cannot make a request live longer."""
    for value in (valid_for_ms, issued_at_ms, now_ms):
        if type(value) is not int or value < 0:
            return False
    age = now_ms - issued_at_ms
    return 0 <= age <= valid_for_ms
