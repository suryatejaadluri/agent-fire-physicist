#!/usr/bin/env python3
"""Can an incumbent-class risk score be ENRICHED by our physics features?

Result-claiming, evaluation-only. This script never trains or fits anything.
It asks one question on three real events (2018 Camp, 2025 Palisades, 2025
Eaton), on the frozen eval sets:

    Take the public stand-in for an incumbent-class insurer risk score --
    USFS Wildfire Risk to Communities (WRC) Burn Probability (BP) and Risk to
    Potential Structures (RPS), already audited in
    receipts/public_model_audit/. Does adding our per-feature geospatial
    physics signals as FIXED 50/50 rank-blends (no fitting, no weights)
    measurably lift AUC over (a) the WRC score alone and (b) WRC blended with
    the distance shortcut?

Stand-in caveat (say it plainly): the incumbent scores insurers actually use
(RMS/Moody's, Verisk, ZestyAI, CoreLogic) are proprietary. There is no lawful
public per-building feed, so they are UNTESTABLE here without partner access.
WRC BP/RPS is the closest public incumbent-CLASS product: pre-event,
event-independent, in real market use for risk screening. Every claim below is
about WRC, not about any proprietary score. The design-partner version of this
experiment swaps the partner's own score into the `incumbent` column and reruns
this same method on their book -- nothing else changes.

Method (mirrors scripts/analyze_feature_attribution.py, which this imports):
  * rank-blend: 0.5 * average_rank(incumbent) + 0.5 * average_rank(signal),
    the same fixed 50/50 average-rank blend, imported from the attribution
    script so the two methodologies cannot drift apart.
  * physics families are FORECAST-MODE VALID only: every family column comes
    from the PR #29 forecast kernel (`score_forecast_exposure`, perimeter=None)
    and none is derived from any perimeter or ignition geometry
    (temporal-validity / H7 discipline). Perimeter-derived engine columns
    (wind_exposure, ember_exposure, distance_score, fire_zone,
    origin_distance_m, intensity_score) are excluded from families.
  * the distance blend (b) uses distance-to-FINAL-perimeter, a hindcast
    shortcut. It is reported as a reference ceiling, labeled hindcast, never as
    a forecast-valid product configuration. Edge-zone slicing (-1000..+500 m)
    also uses the final perimeter -- for evaluation slicing only, never as an
    input to any score.
  * paired bootstrap over buildings (shared resample indices per fire x zone,
    fixed seed) gives percentile CIs for every AUC and every delta.

Leakage: DINS damage fields enter only as evaluation labels after scoring.
LA fires carry no repo-encoded ignition point, so the forecast composite
(intensity_score) is reported for Camp only; the family features are proven
ignition-invariant by tests/test_wrc_enrichment.py, so a placeholder ignition
is used on LA solely to satisfy the forecast API, and every
ignition/geometry-dependent column is dropped from LA frames on arrival.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
# The WRC audit module lives in a sibling experiment dir (hyphenated, so not a
# package); its shared helpers are harvest candidates for src/ (ADR-001 d10).
sys.path.insert(0, str(PROJECT_ROOT / "experiments" / "model-validation-receipts"))

from scripts.acquire.la_fires import FIRES, LA_MANIFEST, LA_ROOT  # noqa: E402
from scripts.analyze_feature_attribution import average_rank  # noqa: E402
from audit_public_wildfire_models import (  # noqa: E402
    DEFAULT_MANIFEST as WRC_ACQUISITION_MANIFEST,
    WRC_EDITION,
    WRC_LICENSE,
    WRC_SERVICES,
    load_acquisition_hashes,
    sample_raster_at_points,
    verify_raster_hashes,
    wrc_raster_path,
)
from scripts.validate_la_fires import (  # noqa: E402
    data_hashes,
    load_points,
    raster_paths as la_raster_paths,
    rel,
)
from scripts.validate_reconstruction import (  # noqa: E402
    _get_raster_paths,
    compute_auc,
    distance_baseline,
    load_data,
    run_reconstruction,
)
from src.config import CAMP_FIRE  # noqa: E402
from src.engine.reconstructor import reconstruct_fire_exposure  # noqa: E402
from src.spatial.analysis import load_fire_perimeter  # noqa: E402

DEFAULT_RECEIPT = PROJECT_ROOT / "receipts" / "runs" / "wrc_enrichment" / "receipt.json"
DEFAULT_SUMMARY = PROJECT_ROOT / "receipts" / "runs" / "wrc_enrichment" / "RUN_SUMMARY.md"

BOOTSTRAP_DRAWS = 1000
BOOTSTRAP_SEED = 20260706
EDGE_MIN_M = -1000.0
EDGE_MAX_M = 500.0

# Forecast-mode-valid physics families. Every column is emitted by the PR #29
# forecast kernel with perimeter=None and is ignition-invariant (local
# structure/vegetation/terrain only). Perimeter- or ignition-geometry-derived
# columns are banned below and tested in tests/test_wrc_enrichment.py.
PHYSICS_FAMILIES: dict[str, tuple[str, ...]] = {
    "spacing_cascade": (
        "n_within_10m",
        "n_within_30m",
        "building_spacing_score",
        "cascade_potential",
    ),
    "ndvi_canopy": (
        "canopy_cover_pct",
        "ndvi",
        "vegetation_dryness",
    ),
    "terrain_wind": (
        "terrain_wind_multiplier",
        "effective_wind_speed",
    ),
}

# Engine columns that encode perimeter or ignition geometry. They may never be
# used as an enrichment family member (temporal-validity / H7 discipline). The
# forecast composite (intensity_score) is the one deliberate exception, and it
# is reported Camp-only, labeled, because Camp is the only fire with a
# repo-encoded true ignition point.
GEOMETRY_DERIVED_COLUMNS: frozenset[str] = frozenset(
    {
        "distance_to_edge_m",
        "distance_score",
        "origin_distance_m",
        "wind_cone_exposure",
        "fire_zone",
        "ember_exposure",
        "wind_exposure",
        "intensity_score",
    }
)

INCUMBENT_PRODUCTS = ("wrc_bp", "wrc_rps")

STAND_IN_CAVEAT = (
    "The scores insurers actually use (RMS/Moody's wildfire HD, Verisk "
    "FireLine, ZestyAI Z-FIRE, CoreLogic) are proprietary: no lawful public "
    "per-building feed exists, so they are untestable here without partner "
    "access. USFS WRC BP/RPS is the public stand-in for the incumbent CLASS "
    "(pre-event, event-independent, in market use for wildfire risk "
    "screening; see receipts/public_model_audit/). Every number in this "
    "receipt is a claim about enriching WRC, not about enriching any "
    "proprietary score. Proprietary models already ingest richer structure "
    "attributes than WRC, so lift over WRC is an upper-bound-shaped signal, "
    "not a guarantee of equal lift over RMS/Verisk/ZestyAI."
)

DESIGN_PARTNER_VERSION = (
    "The design-partner version of this experiment: the partner exports "
    "their production per-location score for the same lon/lat points (their "
    "book or these public DINS sets), we substitute that column for WRC in "
    "this exact script -- same frozen eval sets, same fixed 50/50 rank-blend, "
    "same paired bootstrap -- and the receipt answers whether OUR physics "
    "features lift THEIR score. No fitting means there is nothing to tune on "
    "their labels; the method is symmetric and auditable end to end."
)


def git_commit() -> str | None:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=PROJECT_ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else None


# ---------------------------------------------------------------------------
# Scoring math (deterministic, no fitting)
# ---------------------------------------------------------------------------


def fast_auc(scores: np.ndarray, labels: np.ndarray) -> float:
    """Tie-aware Mann-Whitney AUC. Must agree with compute_auc (tested)."""
    from scipy.stats import rankdata

    scores = np.asarray(scores, dtype=float)
    labels = np.asarray(labels, dtype=float)
    n_pos = int(labels.sum())
    n_neg = int(len(labels) - n_pos)
    if n_pos == 0 or n_neg == 0:
        raise ValueError("fast_auc needs both classes present")
    ranks = rankdata(scores)
    pos_rank_sum = float(ranks[labels == 1].sum())
    return (pos_rank_sum - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def rank_blend(incumbent: np.ndarray, signal: np.ndarray) -> np.ndarray:
    """Fixed 50/50 average-rank blend; same math as the attribution script."""
    return 0.5 * average_rank(incumbent) + 0.5 * average_rank(signal)


def family_signal(frame: pd.DataFrame, columns: tuple[str, ...]) -> np.ndarray:
    """Equal-weight mean of member average-ranks. Deterministic, no weights."""
    ranked = np.vstack(
        [
            average_rank(pd.to_numeric(frame[column], errors="coerce").to_numpy(dtype=float))
            for column in columns
        ]
    )
    with np.errstate(invalid="ignore"):
        return np.nanmean(ranked, axis=0)


# ---------------------------------------------------------------------------
# Frame builders -- frozen eval sets + forecast-mode physics features
# ---------------------------------------------------------------------------


def _attach_forecast_features(
    frame: pd.DataFrame,
    forecast_df: pd.DataFrame,
    *,
    keep_composite: bool,
) -> pd.DataFrame:
    for family_columns in PHYSICS_FAMILIES.values():
        for column in family_columns:
            frame[column] = pd.to_numeric(forecast_df[column], errors="coerce").to_numpy(
                dtype=float
            )
    if keep_composite:
        frame["forecast_composite"] = pd.to_numeric(
            forecast_df["intensity_score"], errors="coerce"
        ).to_numpy(dtype=float)
    return frame


def build_camp_frame() -> tuple[pd.DataFrame, dict[str, Any]]:
    parcels_gdf, gt_df, fire_perimeter = load_data()
    rasters = _get_raster_paths(download=False)
    hindcast_df = run_reconstruction(parcels_gdf, fire_perimeter, rasters)
    forecast_df = reconstruct_fire_exposure(
        parcels_gdf=parcels_gdf,
        fire_perimeter=None,
        wind_dir_deg=CAMP_FIRE["wind_direction_deg"],
        wind_speed_kmh=CAMP_FIRE["wind_speed_kmh"],
        dem_path=rasters["dem"],
        fuel_path=rasters["fuel"],
        canopy_path=rasters["canopy"],
        ndvi_path=rasters["ndvi"],
        mode="forecast",
        ignition_point=tuple(CAMP_FIRE["origin"]),
    )
    frame = pd.DataFrame(
        {
            "lon": gt_df["lon"].to_numpy(dtype=float),
            "lat": gt_df["lat"].to_numpy(dtype=float),
            "is_destroyed": gt_df["is_destroyed"].to_numpy(dtype=float),
            "distance_to_edge_m": hindcast_df["distance_to_edge_m"].to_numpy(dtype=float),
            "distance_only": np.asarray(distance_baseline(hindcast_df), dtype=float),
        }
    )
    frame = _attach_forecast_features(frame, forecast_df, keep_composite=True)
    provenance = {
        "eval_set": "frozen Camp DINS working set (scripts.validate_reconstruction.load_data)",
        "wind": "Camp event wind (src.config.CAMP_FIRE)",
        "ignition_point": list(CAMP_FIRE["origin"]),
        "ignition_note": (
            "Repo-encoded Camp origin (near Pulga). Forecast composite is valid "
            "and reported for this fire."
        ),
        "rasters": {key: str(path) if path else None for key, path in rasters.items()},
    }
    return frame, provenance


def build_la_frame(fire_key: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    fire = FIRES[fire_key]
    points_path = LA_ROOT / fire_key / f"{fire_key}_dins_points.csv"
    perimeter_path = LA_ROOT / fire_key / f"{fire_key}_frap_perimeter.geojson"
    parcels, labels, point_exclusions = load_points(points_path, fire_key)
    perimeter = load_fire_perimeter(
        perimeter_path, expected_bounds=fire.bbox, expected_name=f"{fire.name} Fire"
    )
    rasters, raster_exclusions = la_raster_paths(LA_ROOT, fire_key)
    hindcast_df = reconstruct_fire_exposure(
        parcels_gdf=parcels,
        fire_perimeter=perimeter,
        wind_dir_deg=CAMP_FIRE["wind_direction_deg"],
        wind_speed_kmh=CAMP_FIRE["wind_speed_kmh"],
        dem_path=rasters["dem"],
        fuel_path=rasters["fuel"],
        canopy_path=rasters["canopy"],
        ndvi_path=rasters["ndvi"],
        mode="reconstruction",
    )
    # No repo-encoded ignition point exists for the LA fires. The bbox centroid
    # below is a PLACEHOLDER passed only to satisfy the forecast API; the family
    # columns consumed from this run are ignition-invariant (tested), and every
    # geometry-dependent column is dropped immediately after this call.
    min_lon, min_lat, max_lon, max_lat = fire.bbox
    placeholder_ignition = ((min_lon + max_lon) / 2.0, (min_lat + max_lat) / 2.0)
    forecast_df = reconstruct_fire_exposure(
        parcels_gdf=parcels,
        fire_perimeter=None,
        wind_dir_deg=CAMP_FIRE["wind_direction_deg"],
        wind_speed_kmh=CAMP_FIRE["wind_speed_kmh"],
        dem_path=rasters["dem"],
        fuel_path=rasters["fuel"],
        canopy_path=rasters["canopy"],
        ndvi_path=rasters["ndvi"],
        mode="forecast",
        ignition_point=placeholder_ignition,
    )
    forecast_df = forecast_df.drop(
        columns=[col for col in forecast_df.columns if col in GEOMETRY_DERIVED_COLUMNS]
    )
    frame = pd.DataFrame(
        {
            "lon": parcels["lon"].to_numpy(dtype=float),
            "lat": parcels["lat"].to_numpy(dtype=float),
            "is_destroyed": np.asarray(labels, dtype=float),
            "distance_to_edge_m": hindcast_df["distance_to_edge_m"].to_numpy(dtype=float),
            "distance_only": np.asarray(distance_baseline(hindcast_df), dtype=float),
        }
    )
    frame = _attach_forecast_features(frame, forecast_df, keep_composite=False)
    input_paths = [points_path, perimeter_path, *[p for p in rasters.values() if p]]
    provenance = {
        "eval_set": f"frozen LA 2025 {fire.name} DINS set (scripts.validate_la_fires.load_points)",
        "wind": "blind Camp wind (matches the frozen LA validation condition)",
        "ignition_point": None,
        "ignition_note": (
            "No repo-encoded ignition point for this fire; forecast composite is "
            "NOT reported. Placeholder bbox-centroid ignition used only to run "
            "the forecast API; family columns are ignition-invariant (tested) "
            "and geometry-derived columns were dropped."
        ),
        "rasters": {key: rel(path) if path else None for key, path in rasters.items()},
        "exclusions": {
            "point_records": point_exclusions,
            "raster_inputs": raster_exclusions,
        },
        "data_hashes": data_hashes(input_paths, LA_MANIFEST),
    }
    return frame, provenance


FRAME_BUILDERS = {
    "camp": build_camp_frame,
    "palisades": lambda: build_la_frame("palisades"),
    "eaton": lambda: build_la_frame("eaton"),
}
ALL_FIRES = ["camp", "palisades", "eaton"]


# ---------------------------------------------------------------------------
# Scorer table + bootstrap
# ---------------------------------------------------------------------------


def build_scorers(frame: pd.DataFrame, *, has_composite: bool) -> dict[str, dict[str, Any]]:
    """Return scorer name -> {scores, kind, base, signal} for one fire."""
    scorers: dict[str, dict[str, Any]] = {}
    distance = frame["distance_only"].to_numpy(dtype=float)
    scorers["distance_only"] = {
        "scores": distance,
        "kind": "context_hindcast",
        "note": "distance to FINAL perimeter -- hindcast shortcut, context only",
    }
    family_scores = {
        name: family_signal(frame, columns) for name, columns in PHYSICS_FAMILIES.items()
    }
    all_physics = np.nanmean(np.vstack(list(family_scores.values())), axis=0)
    for product in INCUMBENT_PRODUCTS:
        incumbent = frame[product].to_numpy(dtype=float)
        scorers[product] = {"scores": incumbent, "kind": "incumbent_alone"}
        scorers[f"{product}+distance"] = {
            "scores": rank_blend(incumbent, distance),
            "kind": "blend_hindcast_reference",
            "base": product,
            "note": "blend with the hindcast distance shortcut; reference ceiling, not forecast-valid",
        }
        for family_name, signal in family_scores.items():
            scorers[f"{product}+{family_name}"] = {
                "scores": rank_blend(incumbent, signal),
                "kind": "blend_forecast_valid",
                "base": product,
                "family_columns": list(PHYSICS_FAMILIES[family_name]),
            }
        scorers[f"{product}+all_physics"] = {
            "scores": rank_blend(incumbent, all_physics),
            "kind": "blend_forecast_valid",
            "base": product,
            "family_columns": sorted(
                {col for cols in PHYSICS_FAMILIES.values() for col in cols}
            ),
        }
        if has_composite:
            composite = frame["forecast_composite"].to_numpy(dtype=float)
            scorers[f"{product}+forecast_composite"] = {
                "scores": rank_blend(incumbent, composite),
                "kind": "blend_forecast_valid",
                "base": product,
                "note": "forecast-lane engine composite (ignition + event wind), Camp only",
            }
    if has_composite:
        scorers["forecast_composite"] = {
            "scores": frame["forecast_composite"].to_numpy(dtype=float),
            "kind": "context_forecast",
            "note": "forecast-lane engine composite alone, Camp only",
        }
    return scorers


def bootstrap_zone(
    labels: np.ndarray,
    scorer_values: dict[str, np.ndarray],
    *,
    draws: int,
    seed: int,
) -> dict[str, np.ndarray]:
    """Paired bootstrap: one resample per draw, shared across all scorers."""
    rng = np.random.default_rng(seed)
    n = len(labels)
    names = list(scorer_values)
    out = {name: np.full(draws, np.nan) for name in names}
    for b in range(draws):
        idx = rng.integers(0, n, size=n)
        drawn_labels = labels[idx]
        if drawn_labels.sum() == 0 or drawn_labels.sum() == len(drawn_labels):
            continue
        for name in names:
            out[name][b] = fast_auc(scorer_values[name][idx], drawn_labels)
    return out


def percentile_ci(samples: np.ndarray) -> list[float] | None:
    valid = samples[~np.isnan(samples)]
    if len(valid) == 0:
        return None
    return [float(np.percentile(valid, 2.5)), float(np.percentile(valid, 97.5))]


def evaluate_fire(fire_key: str, *, draws: int, seed: int) -> dict[str, Any]:
    frame, provenance = FRAME_BUILDERS[fire_key]()
    has_composite = "forecast_composite" in frame.columns

    lon = frame["lon"].to_numpy(dtype=float)
    lat = frame["lat"].to_numpy(dtype=float)
    for product in INCUMBENT_PRODUCTS:
        raster = wrc_raster_path(fire_key, product.removeprefix("wrc_"))
        if not raster.exists():
            raise FileNotFoundError(
                f"WRC raster missing: {raster}. Run "
                f"`experiments/model-validation-receipts/audit_public_wildfire_models.py "
                f"acquire --fire {fire_key}` first."
            )
        frame[product] = sample_raster_at_points(raster, lon, lat)

    # Common valid sample: every consumed column defined, so all AUCs share rows.
    required = [
        "is_destroyed",
        "distance_to_edge_m",
        "distance_only",
        *INCUMBENT_PRODUCTS,
        *[col for cols in PHYSICS_FAMILIES.values() for col in cols],
    ]
    if has_composite:
        required.append("forecast_composite")
    valid = frame[required].notna().all(axis=1)
    common = frame.loc[valid].reset_index(drop=True)

    scorers = build_scorers(common, has_composite=has_composite)
    labels = common["is_destroyed"].to_numpy(dtype=float)
    edge_mask = (common["distance_to_edge_m"] >= EDGE_MIN_M) & (
        common["distance_to_edge_m"] <= EDGE_MAX_M
    )

    zones = {
        "overall": np.ones(len(common), dtype=bool),
        "edge": edge_mask.to_numpy(),
    }
    zone_results: dict[str, Any] = {}
    for zone_name, mask in zones.items():
        zone_labels = labels[mask]
        values = {name: spec["scores"][mask] for name, spec in scorers.items()}
        boots = bootstrap_zone(zone_labels, values, draws=draws, seed=seed)
        rows: dict[str, Any] = {}
        for name, spec in scorers.items():
            point = compute_auc(values[name], zone_labels)
            rows[name] = {
                "auc": point,
                "auc_ci95": percentile_ci(boots[name]),
                "kind": spec["kind"],
            }
            for extra in ("note", "family_columns"):
                if extra in spec:
                    rows[name][extra] = spec[extra]
            base = spec.get("base")
            if base is not None:
                rows[name]["base"] = base
                base_point = compute_auc(values[base], zone_labels)
                ref_name = f"{base}+distance"
                ref_point = compute_auc(values[ref_name], zone_labels)
                rows[name]["delta_vs_incumbent_alone"] = {
                    "delta": None if point is None or base_point is None else point - base_point,
                    "ci95": percentile_ci(boots[name] - boots[base]),
                }
                if name != ref_name:
                    rows[name]["delta_vs_incumbent_plus_distance"] = {
                        "delta": None
                        if point is None or ref_point is None
                        else point - ref_point,
                        "ci95": percentile_ci(boots[name] - boots[ref_name]),
                    }
        zone_results[zone_name] = {
            "n": int(mask.sum()),
            "n_destroyed": int(zone_labels.sum()),
            "scorers": rows,
        }

    # Per-feature appendix (point estimates only): blend(incumbent, feature).
    per_feature: dict[str, Any] = {}
    for product in INCUMBENT_PRODUCTS:
        incumbent = common[product].to_numpy(dtype=float)
        base_overall = compute_auc(incumbent, labels)
        base_edge = compute_auc(incumbent[zones["edge"]], labels[zones["edge"]])
        rows_list = []
        for family_name, columns in PHYSICS_FAMILIES.items():
            for column in columns:
                feature = pd.to_numeric(common[column], errors="coerce").to_numpy(dtype=float)
                blend = rank_blend(incumbent, feature)
                overall_auc = compute_auc(blend, labels)
                edge_auc = compute_auc(blend[zones["edge"]], labels[zones["edge"]])
                rows_list.append(
                    {
                        "family": family_name,
                        "column": column,
                        "incremental_auc_overall": None
                        if overall_auc is None or base_overall is None
                        else overall_auc - base_overall,
                        "incremental_auc_edge": None
                        if edge_auc is None or base_edge is None
                        else edge_auc - base_edge,
                    }
                )
        per_feature[product] = rows_list

    return {
        "fire": fire_key,
        "n_total_eval_points": int(len(frame)),
        "n_common_sample": int(len(common)),
        "n_destroyed_common": int(labels.sum()),
        "off_raster_wrc_bp": int(frame["wrc_bp"].isna().sum()),
        "off_raster_wrc_rps": int(frame["wrc_rps"].isna().sum()),
        "provenance": provenance,
        "zones": zone_results,
        "per_feature_appendix": per_feature,
    }


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------


def _fmt(value: Any) -> str:
    return "N/A" if value is None else f"{value:.4f}"


def _fmt_signed(value: Any) -> str:
    return "N/A" if value is None else f"{value:+.4f}"


def _fmt_ci(ci: list[float] | None, signed: bool = False) -> str:
    if ci is None:
        return "N/A"
    f = _fmt_signed if signed else _fmt
    return f"[{f(ci[0])}, {f(ci[1])}]"


def render_summary(receipt: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Enrichment Over an Incumbent-Class Score — USFS WRC + Physics Rank-Blends\n")
    lines.append(f"Engine commit: `{receipt['engine_commit']}`  ")
    lines.append(f"WRC edition: {WRC_EDITION}\n")
    lines.append(
        "Question: can an incumbent-class risk score be measurably enriched by "
        "our forecast-valid physics features, with fixed 50/50 rank-blends and "
        "no fitting?\n"
    )
    lines.append("## Stand-in caveat (read first)\n")
    lines.append(receipt["stand_in_caveat"] + "\n")
    for fire in receipt["fires"]:
        lines.append(f"## {fire['fire']}\n")
        lines.append(
            f"n common sample = {fire['n_common_sample']} "
            f"(destroyed = {fire['n_destroyed_common']}); "
            f"edge zone n = {fire['zones']['edge']['n']} "
            f"(destroyed = {fire['zones']['edge']['n_destroyed']}).\n"
        )
        for zone_name in ("overall", "edge"):
            zone = fire["zones"][zone_name]
            lines.append(f"### {zone_name} AUC\n")
            lines.append(
                "| Scorer | AUC | 95% CI | Δ vs incumbent alone | Δ CI | "
                "Δ vs incumbent+distance | Δ CI |"
            )
            lines.append("|---|---:|---|---:|---|---:|---|")
            for name, row in zone["scorers"].items():
                d_a = row.get("delta_vs_incumbent_alone")
                d_b = row.get("delta_vs_incumbent_plus_distance")
                lines.append(
                    "| {name} | {auc} | {ci} | {da} | {daci} | {db} | {dbci} |".format(
                        name=name,
                        auc=_fmt(row["auc"]),
                        ci=_fmt_ci(row["auc_ci95"]),
                        da="" if d_a is None else _fmt_signed(d_a["delta"]),
                        daci="" if d_a is None else _fmt_ci(d_a["ci95"], signed=True),
                        db="" if d_b is None else _fmt_signed(d_b["delta"]),
                        dbci="" if d_b is None else _fmt_ci(d_b["ci95"], signed=True),
                    )
                )
            lines.append("")
        lines.append(f"Ignition note: {fire['provenance']['ignition_note']}\n")
    lines.append("## Method\n")
    lines.append(
        "Fixed 50/50 average-rank blends (imported from "
        "`scripts/analyze_feature_attribution.py`), no fitting, no learned "
        "weights. Physics families are forecast-mode valid (PR #29 kernel, "
        "perimeter=None): spacing/cascade, NDVI/canopy, terrain/wind. The "
        "`+distance` blend uses distance-to-FINAL-perimeter and is a labeled "
        "hindcast reference ceiling, never a product configuration. Edge zone "
        "= -1000..+500 m from the final perimeter, evaluation slicing only. "
        f"Paired bootstrap: {receipt['bootstrap']['draws']} draws, seed "
        f"{receipt['bootstrap']['seed']}, shared resample indices per fire and "
        "zone, percentile 95% CIs on AUCs and deltas.\n"
    )
    lines.append("## What this does and does not establish\n")
    lines.append(receipt["scope_of_claim"] + "\n")
    lines.append("## Design-partner version\n")
    lines.append(receipt["design_partner_version"] + "\n")
    lines.append("## Honest read\n")
    lines.append(receipt["interpretation"])
    lines.append("")
    return "\n".join(lines)


def build_interpretation(receipt: dict[str, Any]) -> str:
    parts: list[str] = []
    for fire in receipt["fires"]:
        for product in INCUMBENT_PRODUCTS:
            zone = fire["zones"]["overall"]["scorers"]
            base = zone[product]["auc"]
            best_name, best_row = None, None
            for name, row in zone.items():
                if row["kind"] != "blend_forecast_valid" or row.get("base") != product:
                    continue
                if best_row is None or (row["auc"] or 0) > (best_row["auc"] or 0):
                    best_name, best_row = name, row
            if best_row is None:
                continue
            delta = best_row["delta_vs_incumbent_alone"]
            ci = delta["ci95"]
            significant = ci is not None and (ci[0] > 0 or ci[1] < 0)
            parts.append(
                f"{fire['fire']}/{product}: incumbent alone {_fmt(base)}; best "
                f"forecast-valid blend {best_name} at {_fmt(best_row['auc'])} "
                f"(delta {_fmt_signed(delta['delta'])}, 95% CI "
                f"{_fmt_ci(ci, signed=True)}; "
                f"{'CI excludes zero' if significant else 'CI includes zero'})."
            )
    parts.append(
        "Every delta above is a fixed rank-blend with no fitting, so a positive "
        "CI-excluding-zero delta means the physics signal carries destroyed-vs-"
        "survived ranking information the incumbent-class score does not, on "
        "that fire regime -- and a null or negative delta is reported exactly "
        "as measured."
    )
    return "\n\n".join(parts)


def run(fires: list[str], receipt_path: Path, summary_path: Path, *, draws: int, seed: int) -> int:
    recorded = load_acquisition_hashes(WRC_ACQUISITION_MANIFEST)
    hash_report = verify_raster_hashes(fires, recorded)
    fire_results = [evaluate_fire(fire_key, draws=draws, seed=seed) for fire_key in fires]

    receipt: dict[str, Any] = {
        "study": (
            "Enrichment over an incumbent-class score -- USFS WRC BP/RPS + "
            "forecast-valid physics rank-blends"
        ),
        "question": (
            "Can the risk scores insurers already use be measurably enriched by "
            "per-feature geospatial physics signals? (public stand-in: USFS WRC)"
        ),
        "evaluation_only": True,
        "no_fit": True,
        "stand_in_caveat": STAND_IN_CAVEAT,
        "design_partner_version": DESIGN_PARTNER_VERSION,
        "scope_of_claim": (
            "ESTABLISHES: whether fixed, unfitted physics rank-blends lift AUC "
            "over the public incumbent-class WRC score (and over WRC+distance) "
            "on three real fire regimes, with bootstrap uncertainty. DOES NOT "
            "ESTABLISH: anything about RMS/Verisk/ZestyAI/CoreLogic scores "
            "(proprietary, untestable without partner access); optimal blend "
            "weights (none were fit); or live-fire operational performance "
            "(distance blend and edge slicing use the final perimeter, labeled "
            "hindcast/evaluation-only)."
        ),
        "temporal_validity": (
            "Physics families come from the PR #29 forecast kernel "
            "(perimeter=None) and contain no perimeter- or ignition-geometry-"
            "derived column (H7). The +distance blend and the edge-zone slice "
            "use the final perimeter and are labeled hindcast reference / "
            "evaluation slicing."
        ),
        "leakage_statement": (
            "DINS damage / post-fire fields enter only as evaluation labels "
            "after scoring. WRC rasters are sampled at building lon/lat, never "
            "fit. No feature is derived from any post-fire field."
        ),
        "physics_families": {name: list(cols) for name, cols in PHYSICS_FAMILIES.items()},
        "geometry_derived_columns_banned_from_families": sorted(GEOMETRY_DERIVED_COLUMNS),
        "wrc_products": WRC_SERVICES,
        "wrc_edition": WRC_EDITION,
        "wrc_license": WRC_LICENSE,
        "bootstrap": {
            "draws": draws,
            "seed": seed,
            "design": (
                "paired: one resample of buildings per draw, shared across all "
                "scorers within a fire and zone; percentile 95% CIs; edge zone "
                "resampled as its own population"
            ),
        },
        "rank_blend": {
            "incumbent_weight": 0.5,
            "signal_weight": 0.5,
            "rank_method": "scripts.analyze_feature_attribution.average_rank",
            "family_aggregation": "unweighted mean of member feature average-ranks",
            "fitting": "none",
        },
        "engine_commit": git_commit(),
        "command": " ".join(sys.argv),
        "environment": {
            "python": sys.version,
            "executable": sys.executable,
            "platform": platform.platform(),
            "cwd": os.getcwd(),
        },
        "wrc_acquisition_manifest": rel(WRC_ACQUISITION_MANIFEST),
        "wrc_data_hashes": hash_report["data_hashes"],
        "wrc_hash_mismatches_vs_manifest": hash_report["hash_mismatches_vs_manifest"],
        "fires": fire_results,
    }
    receipt["interpretation"] = build_interpretation(receipt)

    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True), encoding="utf-8")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(render_summary(receipt), encoding="utf-8")
    print(render_summary(receipt))
    print(f"\nReceipt written: {receipt_path}")
    print(f"Summary written: {summary_path}")
    if hash_report["hash_mismatches_vs_manifest"]:
        print("WARNING: WRC raster hashes drifted from the acquisition manifest.")
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fire", action="append", choices=[*ALL_FIRES, "all"])
    parser.add_argument("--receipt", type=Path, default=DEFAULT_RECEIPT)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    parser.add_argument("--draws", type=int, default=BOOTSTRAP_DRAWS)
    parser.add_argument("--seed", type=int, default=BOOTSTRAP_SEED)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    fires = list(ALL_FIRES) if not args.fire or "all" in args.fire else args.fire
    return run(fires, args.receipt, args.summary, draws=args.draws, seed=args.seed)


if __name__ == "__main__":
    raise SystemExit(main())
