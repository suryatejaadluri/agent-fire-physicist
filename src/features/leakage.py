"""Leakage guard for per-building payloads: forbidden post-fire fields.

The registry and checker are shared by payload assembly, the agent harnesses,
and the sealed-replay sealer so no lane can drift to its own definition of
"leak-free".
"""

from __future__ import annotations

from typing import Any


FORBIDDEN_FIELD_PATTERNS = (
    "damage",
    "damage_score",
    "is_destroyed",
    "destroyed",
    "destruction",
    "inspect",
    "dins",
    "defense_actions",
    "roof",
    "eaves",
    "vent_screen",
    "siding",
    "window",
    "deck",
    "fence",
    "secondary_fire",
    "vulnerability_score",
    "neighbors_destroyed",
    "any_adjacent_destroyed",
    "actual",
    "ground_truth",
    "label",
)

SAFE_INPUT_COLUMNS = {
    "objectid",
    "scenario_num",
    "scenario",
    "scenario_why",
    "lat",
    "lon",
    "year_built",
    "structure_type",
    "site_address",
    "address",
    "street_number",
    "street_name",
    "street_type",
    "street_suffix",
    "city",
    "state",
    "zip_code",
}


def find_forbidden_payload_keys(payload: Any, path: str = "") -> list[str]:
    """Return forbidden key paths found in a nested payload."""
    offenders: list[str] = []
    if isinstance(payload, dict):
        for key, value in payload.items():
            lowered = str(key).lower()
            if any(pattern in lowered for pattern in FORBIDDEN_FIELD_PATTERNS):
                offenders.append(f"{path}.{key}" if path else str(key))
            offenders.extend(find_forbidden_payload_keys(value, f"{path}.{key}" if path else str(key)))
    elif isinstance(payload, list):
        for idx, value in enumerate(payload):
            offenders.extend(find_forbidden_payload_keys(value, f"{path}[{idx}]"))
    return offenders
