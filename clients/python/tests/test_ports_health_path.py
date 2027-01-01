"""The port list names the health route each of these services declares in its own manifest."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def test_services_with_a_health_route_are_listed_with_it() -> None:
    text = (ROOT / "contracts" / "ports.yaml").read_text(encoding="utf-8")
    for name in ("HIL-BRIDGE", "TELEMETRY-COLLECTOR", "TWIN"):
        found = re.search(rf"- name: HYDRA-UMC-{name}\r?\n\s+port: \d+\r?\n\s+health_path: (\S+)", text)
        assert found and found.group(1) == "/health", name
