#!/usr/bin/env python3
"""Filter Camp Fire edge-case features to a pre-fire-safe subset.

The script keeps labels in an evaluation block, removes known leakage
features from the model feature payload, and writes a small baseline
comparison report for the 10-case edge set.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any


DEFAULT_INPUTS = (
    Path("data/test_buildings_10_features_v3.json"),
    Path("data/test_buildings_10_features_v2.json"),
)

SAFE_TOP_LEVEL = {"building_id", "address", "lat", "lon"}

SAFE_FEATURE_PATHS = {
    "terrain.aspect_degrees",
    "terrain.elevation_m",
    "terrain.note",
    "terrain.slope_degrees",
    "terrain.terrain_class",
    "vegetation.canopy_cover_pct",
    "vegetation.ember_generation",
    "vegetation.flame_length_m",
    "vegetation.fuel_model_code",
    "vegetation.fuel_model_name",
    "vegetation.ndvi",
    "vegetation.note_canopy",
    "vegetation.note_fuel",
    "vegetation.spread_rate_m_per_min",
    "defensible_space.clearance_score",
    "defensible_space.ndvi_zone0_5m",
    "defensible_space.ndvi_zone1_15m",
    "defensible_space.ndvi_zone2_30m",
    "defensible_space.ndvi_zone3_100m",
    "wind.wind_direction_deg",
    "wind.wind_speed_kmh",
    "building.code_era",
    "building.num_stories",
    "building.replacement_value",
    "building.sqft",
    "building.structure_type",
    "building.year_built",
}

EVENT_ONLY_PATHS = {
    "fire_exposure.distance_to_edge_m",
    "fire_exposure.estimated_exposure_duration_hours",
    "fire_exposure.exposure_class",
    "fire_exposure.exposure_note",
    "fire_exposure.inside_perimeter",
    "fire_exposure.nearest_perimeter_bearing_deg",
    "wildland_exposure.fuel_spread_rate_m_per_min",
    "wildland_exposure.isolated_in_wildland",
    "wildland_exposure.note",
    "wind.ember_reach_estimate_m",
    "wind.is_downwind",
    "wind.wind_alignment_score",
}

POST_FIRE_PATHS = {
    "construction_quality.foundation_class",
    "construction_quality.foundation_note",
    "construction_quality.material_class",
    "construction_quality.material_note",
    "defense_actions.action",
    "defense_actions.note",
    "dins_construction.details.deck_elevated",
    "dins_construction.details.deck_on_grade",
    "dins_construction.details.defense_actions",
    "dins_construction.details.eaves",
    "dins_construction.details.exterior_siding",
    "dins_construction.details.fence",
    "dins_construction.details.patio_carport",
    "dins_construction.details.propane_tank_distance",
    "dins_construction.details.utility_structure_distance",
    "dins_construction.details.vent_screen",
    "dins_construction.details.window_pane",
    "dins_construction.field_inspected",
    "dins_construction.note",
    "dins_construction.vulnerability_score_raw",
    "neighbor_quality.destroyed_neighbors_mean_year",
    "neighbor_quality.survived_neighbors_mean_year",
    "neighborhood.any_adjacent_destroyed",
    "neighborhood.destruction_fraction_100m",
    "neighborhood.neighbors_destroyed_within_100m",
}

UNCERTAIN_PATHS = {
    "building.construction_material",
    "building.era_survival_rate",
    "building.foundation_type",
    "building.match_distance_m",
    "building.nsi_match_distance_m",
    "building.nsi_note",
    "building.nsi_year_built",
    "building.vulnerability_score",
    "neighbor_quality.neighbors_count",
    "neighbor_quality.neighbors_mean_vulnerability",
    "neighbor_quality.neighbors_mean_year_built",
    "neighbor_quality.neighbors_pct_mobile_home",
    "neighbor_quality.neighbors_pct_post2008",
    "neighbor_quality.neighbors_pct_pre1997",
    "neighbor_quality.note",
    "neighborhood.mean_distance_5nn_m",
    "neighborhood.min_separation_m",
    "neighborhood.neighbors_within_100m",
    "neighborhood.neighbors_within_10m",
    "neighborhood.neighbors_within_30m",
    "neighborhood.position",
    "nsi_enrichment.construction_material",
    "nsi_enrichment.foundation_type",
    "nsi_enrichment.note",
    "nsi_enrichment.nsi_match_distance_m",
    "nsi_enrichment.nsi_reliable",
    "nsi_enrichment.nsi_year_built",
    "nsi_enrichment.num_stories",
    "nsi_enrichment.replacement_value",
    "nsi_enrichment.sqft",
}


def choose_default_input() -> Path:
    for path in DEFAULT_INPUTS:
        if path.exists():
            return path
    raise FileNotFoundError(
        "No edge-case feature JSON found. Expected v3 or v2 under data/."
    )


def flatten_paths(data: dict[str, Any], prefix: str = "") -> dict[str, Any]:
    flattened = {}
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            flattened.update(flatten_paths(value, path))
        else:
            flattened[path] = value
    return flattened


def set_nested(target: dict[str, Any], path: str, value: Any) -> None:
    parts = path.split(".")
    cursor = target
    for part in parts[:-1]:
        cursor = cursor.setdefault(part, {})
    cursor[parts[-1]] = value


def classify_path(path: str) -> str:
    if path in SAFE_FEATURE_PATHS:
        return "pre_fire_safe"
    if path in EVENT_ONLY_PATHS:
        return "event_operational_only"
    if path in POST_FIRE_PATHS:
        return "post_fire_leakage"
    if path in UNCERTAIN_PATHS:
        return "uncertain"
    return "uncertain"


def is_destroyed_label(damage: Any) -> bool | None:
    if damage is None:
        return None
    return "destroyed" in str(damage).lower()


def as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        result = float(value)
        if math.isnan(result):
            return default
        return result
    except (TypeError, ValueError):
        return default


def structure_risk(structure_type: Any) -> float:
    text = str(structure_type or "").lower()
    if "mobile home" in text or "motor home" in text:
        return 0.92
    if "utility" in text:
        return 0.75
    if "commercial" in text:
        return 0.45
    if "multi family" in text:
        return 0.55
    if "single family" in text:
        return 0.65
    return 0.60


def code_era_risk(code_era: Any, year_built: Any) -> float:
    era = str(code_era or "").lower()
    year = as_float(year_built, default=0.0)
    if era == "post-2008" or year >= 2008:
        return 0.45
    if era == "1997-2007" or 1997 <= year <= 2007:
        return 0.58
    if era == "pre-1997" or 0 < year < 1997:
        return 0.78
    return 0.65


def normalize(value: float, lo: float, hi: float) -> float:
    if hi <= lo:
        return 0.0
    return min(1.0, max(0.0, (value - lo) / (hi - lo)))


def score_prefire_safe(features: dict[str, Any]) -> float:
    building = features.get("building", {})
    vegetation = features.get("vegetation", {})
    terrain = features.get("terrain", {})
    defensible = features.get("defensible_space", {})

    struct = structure_risk(building.get("structure_type"))
    era = code_era_risk(building.get("code_era"), building.get("year_built"))
    canopy = normalize(as_float(vegetation.get("canopy_cover_pct")), 0.0, 100.0)
    ndvi = normalize(as_float(vegetation.get("ndvi"), 0.5), 0.0, 1.0)
    spread = normalize(as_float(vegetation.get("spread_rate_m_per_min")), 0.0, 3.0)
    slope = normalize(as_float(terrain.get("slope_degrees")), 0.0, 30.0)
    clearance = 1.0 - normalize(as_float(defensible.get("clearance_score"), 0.5), 0.0, 1.0)

    return min(
        1.0,
        max(
            0.0,
            0.25 * struct
            + 0.20 * era
            + 0.18 * canopy
            + 0.12 * ndvi
            + 0.10 * spread
            + 0.08 * slope
            + 0.07 * clearance,
        ),
    )


def score_leaky_reference(features: dict[str, Any]) -> float:
    safe_score = score_prefire_safe(features)
    fire = features.get("fire_exposure", {})
    neighborhood = features.get("neighborhood", {})
    dins = features.get("dins_construction", {})
    defense = features.get("defense_actions", {})

    distance = as_float(fire.get("distance_to_edge_m"))
    if distance < 0:
        exposure = 0.55 + 0.45 * normalize(abs(distance), 0.0, 6000.0)
    else:
        exposure = 0.5 * math.exp(-distance / 500.0)

    neighbor_damage = as_float(neighborhood.get("destruction_fraction_100m"))
    raw_vuln = normalize(as_float(dins.get("vulnerability_score_raw")), 0.0, 6.0)
    field_inspected = 1.0 if dins.get("field_inspected") is True else 0.0
    defense_action = str(defense.get("action") or "").lower()
    defense_offset = -0.08 if defense_action and defense_action != "none" else 0.0

    return min(
        1.0,
        max(
            0.0,
            0.35 * safe_score
            + 0.20 * exposure
            + 0.20 * neighbor_damage
            + 0.10 * raw_vuln
            + 0.15 * field_inspected
            + defense_offset,
        ),
    )


def auc(scores: list[float], labels: list[bool]) -> float | None:
    pairs = [(s, int(y)) for s, y in zip(scores, labels)]
    positives = sum(y for _, y in pairs)
    negatives = len(pairs) - positives
    if positives == 0 or negatives == 0:
        return None

    ranked = sorted(pairs, key=lambda item: item[0])
    rank_sum = 0.0
    i = 0
    while i < len(ranked):
        j = i
        while j + 1 < len(ranked) and ranked[j + 1][0] == ranked[i][0]:
            j += 1
        avg_rank = (i + 1 + j + 1) / 2.0
        for k in range(i, j + 1):
            if ranked[k][1] == 1:
                rank_sum += avg_rank
        i = j + 1
    return (rank_sum - positives * (positives + 1) / 2.0) / (positives * negatives)


def accuracy_at_half(scores: list[float], labels: list[bool]) -> float:
    if not labels:
        return 0.0
    correct = sum((score >= 0.5) == label for score, label in zip(scores, labels))
    return correct / len(labels)


def build_filtered_records(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    filtered_records = []
    counts = {
        "pre_fire_safe": 0,
        "event_operational_only": 0,
        "post_fire_leakage": 0,
        "uncertain": 0,
        "evaluation_only": 0,
    }

    for record in records:
        features = record.get("features", {})
        flattened = flatten_paths(features)
        kept_features: dict[str, Any] = {}
        removed: dict[str, list[str]] = {
            "event_operational_only": [],
            "post_fire_leakage": [],
            "uncertain": [],
        }

        for path, value in flattened.items():
            category = classify_path(path)
            counts[category] += 1
            if category == "pre_fire_safe":
                set_nested(kept_features, path, value)
            else:
                removed.setdefault(category, []).append(path)

        evaluation = {
            "damage": record.get("damage"),
            "is_destroyed": is_destroyed_label(record.get("damage")),
        }
        counts["evaluation_only"] += sum(value is not None for value in evaluation.values())

        filtered = {
            key: record.get(key)
            for key in SAFE_TOP_LEVEL
            if key in record
        }
        filtered["prefire_features"] = kept_features
        filtered["evaluation"] = evaluation
        filtered["removed_feature_paths"] = {
            key: sorted(paths) for key, paths in removed.items() if paths
        }
        filtered_records.append(filtered)

    return filtered_records, counts


def format_auc(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def write_report(
    path: Path,
    source: Path,
    filtered_records: list[dict[str, Any]],
    category_counts: dict[str, int],
    original_records: list[dict[str, Any]],
) -> None:
    labels = [
        rec["evaluation"]["is_destroyed"]
        for rec in filtered_records
        if rec["evaluation"]["is_destroyed"] is not None
    ]
    safe_scores = [score_prefire_safe(rec["prefire_features"]) for rec in filtered_records]
    leaky_scores = [score_leaky_reference(rec.get("features", {})) for rec in original_records]

    lines = [
        "# Pre-Fire Safe Feature Filter Report",
        "",
        f"Source: `{source}`",
        f"Records: {len(filtered_records)}",
        "",
        "## Field Classification Counts",
        "",
    ]
    for key in (
        "pre_fire_safe",
        "event_operational_only",
        "post_fire_leakage",
        "uncertain",
        "evaluation_only",
    ):
        lines.append(f"- {key}: {category_counts.get(key, 0)}")

    lines.extend(
        [
            "",
            "## Baseline Comparison on Edge Cases",
            "",
            "These scores are transparent sanity checks, not production models.",
            "",
            f"- Pre-fire-safe baseline AUC: {format_auc(auc(safe_scores, labels))}",
            f"- Pre-fire-safe baseline accuracy @ 0.5: {accuracy_at_half(safe_scores, labels):.3f}",
            f"- Leaky reference baseline AUC: {format_auc(auc(leaky_scores, labels))}",
            f"- Leaky reference baseline accuracy @ 0.5: {accuracy_at_half(leaky_scores, labels):.3f}",
            "",
            "## Per-Building Scores",
            "",
            "| building_id | label_destroyed | prefire_score | leaky_reference_score |",
            "| --- | --- | --- | --- |",
        ]
    )
    for filtered, safe_score, leaky_score in zip(filtered_records, safe_scores, leaky_scores):
        lines.append(
            "| {building_id} | {label} | {safe:.3f} | {leaky:.3f} |".format(
                building_id=filtered.get("building_id"),
                label=filtered["evaluation"]["is_destroyed"],
                safe=safe_score,
                leaky=leaky_score,
            )
        )

    lines.extend(
        [
            "",
            "## Notes",
            "",
            "- `evaluation.damage` and `evaluation.is_destroyed` are retained only for scoring.",
            "- `removed_feature_paths.post_fire_leakage` lists fields that should not be supplied to a pre-fire model or agent.",
            "- Final perimeter exposure is classified as `event_operational_only`, not pure pre-fire-safe.",
        ]
    )
    path.write_text("\n".join(lines) + "\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Filter edge-case feature JSON to pre-fire-safe features."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Input edge-case JSON. Defaults to v3 if present, otherwise v2.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("results/prefire_safe_features.json"),
        help="Filtered output JSON path.",
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=Path("results/prefire_safe_feature_report.md"),
        help="Markdown comparison report path.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    source = args.input or choose_default_input()
    records = json.loads(source.read_text())
    if not isinstance(records, list):
        raise TypeError(f"Expected a list of building records in {source}")

    filtered_records, counts = build_filtered_records(records)
    payload = {
        "source": str(source),
        "policy": "pre_fire_safe_default_excludes_event_operational_uncertain_and_post_fire",
        "records": filtered_records,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2) + "\n")
    write_report(args.report, source, filtered_records, counts, records)

    print(f"Wrote filtered features: {args.output}")
    print(f"Wrote comparison report: {args.report}")


if __name__ == "__main__":
    main()
