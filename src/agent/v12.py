"""Leak-free v12 product scoring helpers.

The v12 product intent comes from the live vault note
`AGENT_EXPERIMENT_LOG.md`, section "The Fix (v12 -- no post-fire data)".
Only the behavior is encoded here; vault files are not committed.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


STRUCTURE_VULNERABILITY = {
    "Mobile Home Triple Wide": 0.95,
    "Mobile Home Double Wide": 0.90,
    "Mobile Home Single Wide": 0.92,
    "Motor Home": 0.88,
    "Utility Misc Structure": 0.75,
    "Single Family Residence Single Story": 0.60,
    "Single Famliy Residence Single Story": 0.60,
    "Single Family Residence Multi Story": 0.50,
    "Multi Family Residence Single Story": 0.50,
    "Multi Family Residence Multi Story": 0.45,
    "Mixed Commercial/Residential": 0.50,
    "Commercial Building Single Story": 0.40,
    "Commercial Building Multi Story": 0.35,
    "Agriculture": 0.55,
    "Church": 0.40,
    "School": 0.25,
    "Hospital": 0.20,
    "Infrastructure": 0.15,
}
DEFAULT_STRUCTURE_VULNERABILITY = 0.65


@dataclass(frozen=True)
class GateResult:
    name: str
    applied: bool
    effect: str
    reason: str


def clean_float(value: Any, default: float | None = None) -> float | None:
    """Convert CSV/JSON scalar values to finite floats."""
    try:
        result = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(result):
        return default
    return result


def code_era(year_built: Any) -> str:
    year = clean_float(year_built)
    if year is None or year <= 0:
        return "unknown"
    if year < 1997:
        return "pre-1997"
    if year <= 2007:
        return "1997-2007"
    return "post-2008"


def structural_vulnerability(structure_type: str | None, year_built: Any = None) -> float:
    """Physics/engineering vulnerability proxy, not learned from labels."""
    base = STRUCTURE_VULNERABILITY.get(str(structure_type or "").strip())
    if base is None:
        lowered = str(structure_type or "").lower()
        if "mobile home" in lowered:
            base = 0.90
        elif "commercial" in lowered:
            base = 0.40
        elif "school" in lowered:
            base = 0.25
        elif "infrastructure" in lowered:
            base = 0.15
        elif "single family" in lowered or "single residence" in lowered:
            base = 0.60
        else:
            base = DEFAULT_STRUCTURE_VULNERABILITY

    era = code_era(year_built)
    if era == "1997-2007":
        base *= 0.90
    elif era == "post-2008":
        base *= 0.80
    return round(min(1.0, max(0.0, base)), 3)


def distance_exposure(distance_to_edge_m: float) -> float:
    """Distance component where 1.0 means extreme exposure."""
    if distance_to_edge_m < 0:
        depth = abs(distance_to_edge_m)
        return 0.5 + 0.5 * min(1.0, math.log1p(depth) / math.log1p(10000))
    return 0.5 * math.exp(-distance_to_edge_m / 100.0)


def compute_components(payload: dict[str, Any]) -> dict[str, float]:
    tools = payload["tool_outputs"]
    exposure = tools["exposure"]
    vegetation = tools["vegetation_fuel"]
    wind = tools["wind"]
    terrain = tools["terrain"]
    neighborhood = tools["neighborhood_structure"]
    building = payload["pre_fire_building"]

    dist = clean_float(exposure["distance_to_perimeter_m"], 0.0) or 0.0
    canopy = (clean_float(vegetation["canopy_cover_pct"], 30.0) or 30.0) / 100.0
    ember = clean_float(vegetation["ember_exposure"], 0.0) or 0.0
    wind_exposure = clean_float(wind["wind_exposure"], 0.0) or 0.0
    heat = clean_float(vegetation["normalized_heat"], 0.0) or 0.0
    terrain_wind = clean_float(terrain["wind_acceleration_factor"], 1.0) or 1.0

    exposure_component = (
        0.45 * distance_exposure(dist)
        + 0.20 * min(1.0, canopy)
        + 0.20 * min(1.0, ember)
        + 0.10 * min(1.0, wind_exposure)
        + 0.05 * min(1.0, heat * terrain_wind)
    )

    vulnerability_component = clean_float(building["structural_vulnerability"], 0.65) or 0.65

    cascade = clean_float(neighborhood["cascade_potential"], 0.0) or 0.0
    spacing = clean_float(neighborhood["building_spacing_score"], 0.0) or 0.0
    density = clean_float(neighborhood["cluster_density_per_hectare"], 0.0) or 0.0
    cascade_modifier = 0.75 + 0.25 * min(1.0, max(cascade, spacing, density / 30.0))

    return {
        "exposure": round(min(1.0, max(0.0, exposure_component)), 4),
        "vulnerability": round(min(1.0, max(0.0, vulnerability_component)), 4),
        "cascade_modifier": round(min(1.0, max(0.75, cascade_modifier)), 4),
    }


def apply_v12_gates(payload: dict[str, Any], probability: float) -> tuple[float, list[GateResult]]:
    tools = payload["tool_outputs"]
    exposure = tools["exposure"]
    vegetation = tools["vegetation_fuel"]
    neighborhood = tools["neighborhood_structure"]
    nsi = payload["pre_fire_building"].get("nsi", {})
    fuel_connectivity = tools.get("fuel_connectivity", {})

    dist = clean_float(exposure["distance_to_perimeter_m"], 0.0) or 0.0
    ndvi = clean_float(vegetation["ndvi"], 0.3)
    canopy = clean_float(vegetation["canopy_cover_pct"], 30.0)
    neighbors = int(clean_float(neighborhood["neighbors_within_100m"], 0.0) or 0)
    fuel_continuity = clean_float(fuel_connectivity.get("fuel_continuity_pct"))
    road_crossings = clean_float(fuel_connectivity.get("road_crossings"))
    is_wildland_fuel = bool(vegetation.get("is_wildland_fuel", False))
    foundation_type = str(nsi.get("foundation_type") or "").lower()
    crawlspace_known = bool(nsi.get("foundation_type_known", False))
    crawlspace = crawlspace_known and (
        "crawl" in foundation_type or foundation_type in {"c", "crawlspace"}
    )

    gated = probability
    gates: list[GateResult] = []

    gate_1 = dist > 0 and ndvi is not None and ndvi < 0.25
    if gate_1:
        gated = min(gated, 0.20)
    gates.append(
        GateResult(
            name="No Fuel, No Fire",
            applied=gate_1,
            effect="cap_probability_at_0.20",
            reason="outside perimeter + NDVI < 0.25"
            if gate_1
            else "condition not met or NDVI unavailable",
        )
    )

    gate_2_known = canopy is not None and crawlspace_known
    gate_2 = gate_2_known and dist < -3000 and canopy > 40 and crawlspace
    if gate_2:
        gated = max(gated, 0.55)
    gates.append(
        GateResult(
            name="Extreme Sustained Exposure + Crawlspace",
            applied=gate_2,
            effect="floor_probability_at_0.55",
            reason=(
                ">3km deep + canopy >40% + crawlspace"
                if gate_2
                else "condition not met or crawlspace/canopy unavailable"
            ),
        )
    )

    gate_3_known = fuel_continuity is not None and road_crossings is not None
    gate_3 = (
        gate_3_known
        and fuel_continuity >= 100.0
        and road_crossings == 0
        and neighbors == 0
        and is_wildland_fuel
    )
    if gate_3:
        gated = max(gated, 0.55)
    gates.append(
        GateResult(
            name="Continuous Wildland Fuel + Total Isolation",
            applied=gate_3,
            effect="floor_probability_at_0.55",
            reason=(
                "100% fuel continuity + 0 road crossings + 0 neighbors + wildland fuel"
                if gate_3
                else "condition not met or fuel-connectivity fields unavailable"
            ),
        )
    )

    return round(min(1.0, max(0.0, gated)), 4), gates


def deterministic_v12_prior(payload: dict[str, Any]) -> dict[str, Any]:
    """Compute a transparent v12 prior from leak-free inputs."""
    components = compute_components(payload)
    raw = (
        components["exposure"]
        * components["vulnerability"]
        * components["cascade_modifier"]
    )
    probability, gates = apply_v12_gates(payload, raw)
    return {
        "framework": "DAMAGE = EXPOSURE x VULNERABILITY x CASCADE_MODIFIER",
        "components": components,
        "raw_probability": round(raw, 4),
        "probability_after_gates": probability,
        "gates": [gate.__dict__ for gate in gates],
    }
