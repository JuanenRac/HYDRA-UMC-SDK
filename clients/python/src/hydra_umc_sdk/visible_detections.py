# =============================================================================
# HYDRA-UMC-SDK - Visible detections
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The `VisibleDetections` contract: what is in front of a camera now and how old that knowledge is, as `GET /detections` of a vision node answers it.

The schema is closed. The answer has no boxes and no model identity (the `DetectionFrame` has them). An empty list means nothing is known to be there, never
that the camera sees nothing, so a reader that acts on it also treats an unreachable node, a refused read or an answer that does not validate as no knowledge.
"""

from __future__ import annotations

from typing import Any

from .contract_rules import check_fields, real, require_object, text, whole
from .validation import ContractValidationError

MAX_DETECTIONS = 64
MAX_AGE_MS = 60_000


def validate_visible_detections(payload: dict[str, Any]) -> None:
    """The checks of the VisibleDetections contract."""
    require_object(payload)
    check_fields(payload, ("detections",))
    items = payload["detections"]
    if not isinstance(items, list) or len(items) > MAX_DETECTIONS:
        raise ContractValidationError(f"detections must be a list of at most {MAX_DETECTIONS}")
    for item in items:
        entry = require_object(item, "detection")
        check_fields(entry, ("label", "confidence", "age_ms"), (), "detection")
        text(entry, "label", 100)
        real(entry, "confidence", 0, 1)
        whole(entry, "age_ms", 0, MAX_AGE_MS)


def detections_are_current(payload: dict[str, Any], max_age_ms: int) -> list[dict[str, Any]]:
    """The detections of a valid answer that are not older than `max_age_ms`. A payload that does not validate is an error, never an empty list."""
    validate_visible_detections(payload)
    if type(max_age_ms) is not int or max_age_ms < 0:
        raise ContractValidationError("max_age_ms must be an integer of at least 0")
    return [dict(item) for item in payload["detections"] if item["age_ms"] <= max_age_ms]
