"""Per-building feature assembly and leakage guard (spine, ADR-001 decision 7a)."""

from src.features.assembly import (
    RasterBundle,
    WILDLAND_FUEL_CODES,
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
    "build_payloads",
    "find_forbidden_payload_keys",
    "load_rasters",
    "payload_fingerprint",
]
