# =============================================================================
# HYDRA-UMC-SDK - Cell positions
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The `CellPositions` contract: where the people a camera sees are, in meters, in the frame of the safety zones. The observer of the safety zones reads it.

The answer says what it sees (`observedAt`, `calibration_version`, `objects`) or why it cannot see (`error`), never both. An unreachable feed, an old
`observedAt`, an answer that does not validate and an `error` are no knowledge, never an empty cell. `evidence` is `simulator` or `camera`; simulator data
must never release a real cell. This is not a certified safety function and replaces no physical stop.
"""

from __future__ import annotations

from typing import Any

from .contract_rules import check_fields, identifier, one_of, real, require_object, text
from .validation import ContractValidationError, _require_date_time

EVIDENCE: tuple[str, ...] = ("simulator", "camera")
MAX_OBJECTS = 512


def validate_cell_positions(payload: dict[str, Any]) -> None:
    """The checks of the CellPositions contract."""
    require_object(payload)
    check_fields(payload, ("schema_version", "evidence"), ("observedAt", "calibration_version", "objects", "error"))
    one_of(payload, "evidence", EVIDENCE)
    if "calibration_version" in payload:
        identifier(payload, "calibration_version")
    if "error" in payload:
        text(payload, "error", 200)
        if "observedAt" in payload or "objects" in payload:
            raise ContractValidationError("an answer with an error carries no observedAt and no objects")
        return
    for name in ("observedAt", "calibration_version", "objects"):
        if name not in payload:
            raise ContractValidationError(f"missing required field: {name}")
    _require_date_time(payload, "observedAt")
    items = payload["objects"]
    if not isinstance(items, list) or len(items) > MAX_OBJECTS:
        raise ContractValidationError(f"objects must be a list of at most {MAX_OBJECTS}")
    for item in items:
        entry = require_object(item, "object")
        check_fields(entry, ("id", "position", "radiusM"), (), "object")
        identifier(entry, "id")
        position = require_object(entry["position"], "position")
        check_fields(position, ("x", "y", "z"), (), "position")
        for axis in ("x", "y", "z"):
            real(position, axis, -1000, 1000)
        real(entry, "radiusM", 0, 10)
