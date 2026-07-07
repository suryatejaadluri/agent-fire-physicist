"""Thin backward-compatible caller for the extracted feature layer.

Per-building feature assembly moved to ``src/features/`` (ADR-001 decision 7a);
this module keeps every historical import path working. New code should import
from ``src.features`` directly.
"""

from __future__ import annotations

from src.features.assembly import (
    RasterBundle,
    WILDLAND_FUEL_CODES,
    _address,
    _finite,
    _load_geometry_context,
    _load_nsi_index,
    _neighborhood,
    _nsi_for_point,
    _read_building_csv,
    _round,
    _terrain,
    _vegetation,
    build_payloads,
    load_rasters,
    payload_fingerprint,
)
from src.features.leakage import (
    FORBIDDEN_FIELD_PATTERNS,
    SAFE_INPUT_COLUMNS,
    find_forbidden_payload_keys,
)

__all__ = [
    "FORBIDDEN_FIELD_PATTERNS",
    "RasterBundle",
    "SAFE_INPUT_COLUMNS",
    "WILDLAND_FUEL_CODES",
    "_address",
    "_finite",
    "_load_geometry_context",
    "_load_nsi_index",
    "_neighborhood",
    "_nsi_for_point",
    "_read_building_csv",
    "_round",
    "_terrain",
    "_vegetation",
    "build_payloads",
    "find_forbidden_payload_keys",
    "load_rasters",
    "payload_fingerprint",
]
