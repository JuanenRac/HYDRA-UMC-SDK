# =============================================================================
# HYDRA-UMC-SDK - Contract of the short detections answer of the vision node
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The `DetectionsBoard` contract: what the vision node answers on `GET /detections` (off as shipped).

`{"detections": [{"label", "confidence", "age_ms"}]}`, strongest first, from the newest frame, each detection with the age of the knowledge in milliseconds. The
node leaves out what is older than its own limit, so an empty list means that nothing is in front of the camera or that what the node knows is too old.

A consumer that decides whether a target is visible must treat a missing, malformed or old answer as NOT visible. `detections_are_current` and `find_detection`
do that: they answer from a validated board and never assume.
"""

from __future__ import annotations

from typing import Any

from .contract_rules import check_fields, real, require_object, text, whole
from .validation import ContractValidationError

MAX_LISTED_DETECTIONS = 64
_ITEM_FIELDS: tuple[str, ...] = ("label", "confidence", "age_ms")


def validate_detections_board(payload: dict[str, Any]) -> None:
    """The checks of the DetectionsBoard contract: a closed object with a list of at most 64 closed items."""
    require_object(payload)
    check_fields(payload, ("detections",), ())
    items = payload["detections"]
    if not isinstance(items, list) or len(items) > MAX_LISTED_DETECTIONS:
        raise ContractValidationError(f"detections must be an array of at most {MAX_LISTED_DETECTIONS} detections")
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ContractValidationError(f"detections[{index}] must be an object")
        label = f"detections[{index}]"
        check_fields(item, _ITEM_FIELDS, (), label=label)
        text(item, "label", 64)
        real(item, "confidence", 0, 1)
        whole(item, "age_ms", 0)


def detections_are_current(board: Any, max_age_ms: int) -> bool:
    """True only for a valid board whose every detection is no older than `max_age_ms`. Anything else (not a board, a malformed one) is False."""
    if type(max_age_ms) is not int or max_age_ms < 0:
        raise ContractValidationError("max_age_ms must be an integer from 0")
    try:
        validate_detections_board(board)
    except ContractValidationError:
        return False
    return all(item["age_ms"] <= max_age_ms for item in board["detections"])


def find_detection(board: Any, label: str, min_confidence: float, max_age_ms: int) -> dict[str, Any] | None:
    """The strongest detection with this `label`, at least `min_confidence` sure and no older than `max_age_ms`, or None (also for an invalid board)."""
    if not detections_are_current(board, max_age_ms):
        return None
    best: dict[str, Any] | None = None
    for item in board["detections"]:
        if item["label"] == label and item["confidence"] >= min_confidence and (best is None or item["confidence"] > best["confidence"]):
            best = item
    return best
