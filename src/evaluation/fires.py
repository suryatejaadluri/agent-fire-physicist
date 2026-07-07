"""Per-event evaluation registry.

Moved verbatim from scripts/acquire/la_fires.py (FireSpec/FIRES, LA data
roots, post-fire leakage tokens) and the model-validation-receipts audit
(ORIENTATION_PROBES) so experiments can share them without importing each
other (ADR-001 decision 4). The acquisition script re-exports these names,
so its public surface is unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

LA_ROOT = REPO_ROOT / "data" / "external" / "la2025"
LA_MANIFEST = REPO_ROOT / "data" / "MANIFEST-la2025.sha256"


@dataclass(frozen=True)
class FireSpec:
    key: str
    name: str
    dins_url: str
    frap_name: str
    fallback_layer: int
    bbox: tuple[float, float, float, float]


FIRES: dict[str, FireSpec] = {
    "palisades": FireSpec(
        key="palisades",
        name="Palisades",
        dins_url=(
            "https://services1.arcgis.com/jUJYIo9tSA7EHvfZ/arcgis/rest/services/"
            "DINS_2025_Palisades_Public_View/FeatureServer/0"
        ),
        frap_name="PALISADES",
        fallback_layer=1,
        bbox=(-118.75, 33.98, -118.40, 34.13),
    ),
    "eaton": FireSpec(
        key="eaton",
        name="Eaton",
        dins_url=(
            "https://services1.arcgis.com/jUJYIo9tSA7EHvfZ/arcgis/rest/services/"
            "DINS_2025_Eaton_Public_View/FeatureServer/0"
        ),
        frap_name="EATON",
        fallback_layer=0,
        bbox=(-118.23, 34.11, -117.98, 34.25),
    ),
}

POST_FIRE_FIELD_TOKENS = (
    "damage",
    "destroy",
    "inspect",
    "condition",
    "construction",
    "roof",
    "deck",
    "siding",
    "window",
    "contain",
    "severity",
    "burn",
)

# Orientation probes: one dense developed core vs one adjacent wildland point per
# fire. A wildland-hazard raster (e.g. WRC BP/RPS) must rate wildland strictly
# higher than the developed core (higher served value = higher modeled wildland
# burn probability). This is the guard that turns "AUC below 0.5" from a possible
# value-inversion bug into the real finding: the product rates the burned urban
# cores LOW, so its landscape burn probability is inversely related to which
# homes actually burned.
ORIENTATION_PROBES: dict[str, dict[str, tuple[float, float]]] = {
    "camp": {"urban_paradise_core": (-121.6062, 39.7596), "wildland_forest": (-121.45, 39.83)},
    "palisades": {"urban_residential": (-118.531, 34.045), "wildland_chaparral": (-118.61, 34.085)},
    "eaton": {"urban_altadena": (-118.131, 34.190), "wildland_angeles_nf": (-118.09, 34.235)},
}
