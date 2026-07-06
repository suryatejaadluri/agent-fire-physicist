"""
Vegetation Ablation Study for Camp Fire 2018 Reconstruction.

Runs the reconstruction engine against ground truth with 4 vegetation
configurations to quantify the contribution of each vegetation layer.

R3 clean-rebuild note:
    This script is ported to reproduce the March/R0 physics receipt exactly
    against manifest-locked local rasters. The March-era downloader helpers
    referenced by the archived script were never committed and are lost, so
    `_get_raster_paths(download=False)` is the default. Acquisition now lives
    in `scripts/acquire/`; this validator does not download data during the
    benchmark gate.

Usage:
    python scripts/validate_reconstruction.py --config A    # No vegetation
    python scripts/validate_reconstruction.py --config B    # LANDFIRE only
    python scripts/validate_reconstruction.py --config C    # LANDFIRE + canopy
    python scripts/validate_reconstruction.py --config D    # Full vegetation
    python scripts/validate_reconstruction.py --ablation    # Run all 4 + baselines
"""

import argparse
import json
import math
import os
import platform
import subprocess
import sys
import logging
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point

# Project imports
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config import (
    CAMP_FIRE,
    PROCESSED_DIR,
    RESULTS_DIR,
    PROJECT_ROOT,
    VEGETATION_PATHS,
    FUEL_LOADS_KG_M2,
    HEAT_OF_COMBUSTION,
    HEAT_THRESHOLDS,
)
from src.validation.ground_truth import load_ground_truth
from src.validation.metrics import evaluate_model, precision_at_k
from src.spatial.analysis import load_fire_perimeter
from src.engine.reconstructor import reconstruct_fire_exposure
from src.engine.intensity import (
    adjust_ember_for_canopy,
    reconstruction_intensity_score,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration matrix
# ---------------------------------------------------------------------------

CONFIGS = {
    "A": "No vegetation (baseline — fuel model 9 everywhere)",
    "B": "LANDFIRE fuel models only",
    "C": "LANDFIRE + canopy cover",
    "D": "Full vegetation (fuel + canopy + NDVI)",
}


def _resolve_raster_path(rel_path: str) -> Path:
    """Resolve a relative raster path against project root."""
    p = Path(rel_path)
    if not p.is_absolute():
        p = PROJECT_ROOT / p
    return p if p.exists() else None


def _ensure_rasters_downloaded():
    """Download any missing rasters before running reconstruction."""
    raise RuntimeError(
        "March-era raster downloader helpers were never committed and are lost. "
        "Use scripts/acquire/ to prepare derived candidates; the benchmark gate "
        "uses manifest-locked local rasters with download=False."
    )


def _get_raster_paths(download=False):
    """Return dict of available raster paths, optionally downloading missing ones."""
    if download:
        _ensure_rasters_downloaded()

    dem_path = PROJECT_ROOT / "data" / "external" / "dem" / "paradise_dem_3dep.tif"
    fuel_path = _resolve_raster_path(VEGETATION_PATHS["fbfm40"])
    canopy_path = _resolve_raster_path(VEGETATION_PATHS["canopy_cover"])
    ndvi_path = _resolve_raster_path(VEGETATION_PATHS["ndvi"])

    paths = {
        "dem": dem_path if dem_path.exists() else None,
        "fuel": fuel_path,
        "canopy": canopy_path,
        "ndvi": ndvi_path,
    }

    available = [k for k, v in paths.items() if v is not None]
    missing = [k for k, v in paths.items() if v is None]
    print(f"Rasters available: {available}")
    if missing:
        print(f"Rasters missing (will use fallbacks): {missing}")

    return paths


# ---------------------------------------------------------------------------
# Score recomputation for ablation configs
# ---------------------------------------------------------------------------

def recompute_intensity_score(row, config: str) -> float:
    """
    Recompute intensity_score for a single row under the given config.

    Config A: force fuel_model=9, default canopy=30, default ndvi=0.3
    Config B: keep real fuel_model, default canopy=30, default ndvi=0.3
    Config C: keep real fuel_model + canopy, default ndvi=0.3
    Config D: keep everything as-is (no override)
    """
    # Start from the full reconstruction row and override as needed
    fuel_model = row["fuel_model"]
    canopy_pct = row["canopy_cover_pct"]
    spread_rate = row["spread_rate_m_min"]
    dist_to_edge = row["distance_to_edge_m"]
    wind_exp = row["wind_exposure"]
    n_10m = row.get("n_within_10m", 0)
    if pd.isna(n_10m):
        n_10m = 0
    n_30m = row.get("n_within_30m", 0)
    if pd.isna(n_30m):
        n_30m = 0
    bss = row.get("building_spacing_score", 0.0)
    if pd.isna(bss):
        bss = 0.0

    # Apply config overrides
    if config == "A":
        fuel_model = 9
        canopy_pct = 30.0
        # Recompute spread rate with default fuel model 9
        from src.engine.physics import rothermel_rate_of_spread
        effective_wind = row["effective_wind_speed"]
        slope_deg = 0.0  # We don't have slope stored, use terrain_wind_multiplier
        spread_rate = rothermel_rate_of_spread(9, effective_wind, slope_deg)
    elif config in ("B", "C", "D"):
        # Use raw_fuel_model (before WUI adjustment) for ablation
        # to test the real vegetation signal
        raw_fm = row.get("raw_fuel_model", fuel_model)
        if not pd.isna(raw_fm):
            fuel_model = int(raw_fm)
        # Apply same WUI non-burnable adjustment as reconstructor
        NON_BURNABLE = {91, 92, 93, 98, 99}
        if fuel_model in NON_BURNABLE:
            fuel_model = 9
        if config == "B":
            canopy_pct = 30.0
        # Config D: no canopy/ndvi overrides

    # Recompute fireline intensity
    H = HEAT_OF_COMBUSTION
    w = FUEL_LOADS_KG_M2.get(int(fuel_model), 0.16)
    R = spread_rate / 60.0
    fireline_int = H * w * R

    # Flame length
    flame_len = 0.0775 * (fireline_int ** 0.46) if fireline_int > 0 else 0.0

    # Heat flux
    heat_dist = max(abs(dist_to_edge), 1.0) if dist_to_edge > 0 else 10.0
    from src.engine.physics import stefan_boltzmann_heat_flux
    heat_flux = stefan_boltzmann_heat_flux(1000.0, heat_dist, flame_len if flame_len > 0 else 10.0)

    # Ember exposure (unchanged from original)
    ember_exp = row["ember_exposure"]

    # Normalizations
    if fireline_int > 0:
        norm_fireline = min(1.0, math.log1p(fireline_int) / math.log1p(10000))
    else:
        norm_fireline = 0.0

    norm_heat = min(1.0, heat_flux / HEAT_THRESHOLDS["structural_failure"])

    # Vegetation-adjusted ember
    ember_adjusted = adjust_ember_for_canopy(ember_exp, canopy_pct)

    # Canopy vulnerability score
    canopy_score = canopy_pct / 100.0

    # Cascade potential
    if n_30m == 0:
        cascade_pot = 0.0
    else:
        ignitable_fraction = n_10m / max(n_30m, 1)
        cascade_pot = ignitable_fraction * 0.6 + bss * 0.4
        cascade_pot = min(1.0, max(0.0, cascade_pot))

    # Distance score (same logic as reconstructor)
    if dist_to_edge < 0:
        depth = abs(dist_to_edge)
        distance_score = 0.5 + 0.5 * min(1.0, math.log1p(depth) / math.log1p(10000))
    else:
        distance_score = 0.5 * math.exp(-dist_to_edge / 100.0)

    # Intensity score (matches reconstructor formula)
    return reconstruction_intensity_score(
        distance_to_edge_m=dist_to_edge,
        distance_score=distance_score,
        canopy_score=canopy_score,
        cascade_potential=cascade_pot,
        norm_fireline=norm_fireline,
        norm_heat=norm_heat,
        ember_adjusted=ember_adjusted,
        wind_exposure=wind_exp,
    )


# ---------------------------------------------------------------------------
# Metrics computation
# ---------------------------------------------------------------------------

def compute_auc(scores, labels):
    """Compute AUC-ROC. Returns None if sklearn unavailable."""
    try:
        from sklearn.metrics import roc_auc_score
        return float(roc_auc_score(labels, scores))
    except ImportError:
        logger.warning("sklearn not installed -- skipping AUC computation")
        return None
    except ValueError as e:
        logger.warning(f"AUC computation failed: {e}")
        return None


def compute_metrics(scores, labels, name="Model"):
    """Compute full metrics suite for a score array."""
    scores = np.asarray(scores, dtype=float)
    labels = np.asarray(labels, dtype=float)

    # Filter NaN
    mask = ~(np.isnan(scores) | np.isnan(labels))
    scores = scores[mask]
    labels = labels[mask]

    if len(scores) == 0:
        return {"name": name, "auc": None, "spearman": None, "p10": None}

    auc = compute_auc(scores, labels)

    eval_result = evaluate_model(scores, labels, model_name=name)
    spearman = eval_result["spearman_corr"]

    pak = precision_at_k(scores, labels, k_percentages=[10])
    p10 = pak[10]["precision"] if 10 in pak else None

    return {
        "name": name,
        "auc": auc,
        "spearman": spearman,
        "p_value": eval_result["p_value"],
        "p10": p10,
        "eval_detail": eval_result,
    }


def compute_edge_metrics(df, score_col, label_col="is_destroyed"):
    """Compute metrics for edge zone parcels (-1000m to +500m from perimeter)."""
    edge = df[
        (df["distance_to_edge_m"] >= -1000) & (df["distance_to_edge_m"] <= 500)
    ]
    if len(edge) == 0:
        return {"auc": None, "spearman": None, "p10": None, "n": 0}

    scores = edge[score_col].values
    labels = edge[label_col].values.astype(float)

    mask = ~(np.isnan(scores) | np.isnan(labels))
    scores = scores[mask]
    labels = labels[mask]

    if len(scores) == 0 or labels.sum() == 0 or labels.sum() == len(labels):
        return {"auc": None, "spearman": None, "p10": None, "n": len(scores)}

    auc = compute_auc(scores, labels)

    from scipy import stats
    corr_result = stats.spearmanr(scores, labels)
    spearman = float(np.ravel(corr_result.statistic)[0])

    pak = precision_at_k(scores, labels, k_percentages=[10])
    p10 = pak[10]["precision"] if 10 in pak else None

    return {"auc": auc, "spearman": spearman, "p10": p10, "n": len(scores)}


def git_commit() -> str | None:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=PROJECT_ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    if result.returncode != 0:
        return None
    return result.stdout.strip()


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def load_data():
    """Load ground truth and fire perimeter, return (parcels_gdf, labels, fire_perimeter)."""
    gt_path = PROJECT_ROOT / "data" / "raw" / "camp_fire_full_with_addresses.csv"
    perimeter_path = PROCESSED_DIR / "camp_fire_final.geojson"

    if not gt_path.exists():
        print(f"ERROR: Ground truth file not found: {gt_path}")
        sys.exit(1)
    if not perimeter_path.exists():
        print(f"ERROR: Fire perimeter not found: {perimeter_path}")
        sys.exit(1)

    print("Loading ground truth...")
    gt_df = load_ground_truth(gt_path)

    print("Loading fire perimeter...")
    fire_perimeter = load_fire_perimeter(perimeter_path)

    # Convert GT to GeoDataFrame
    geometry = [Point(lon, lat) for lon, lat in zip(gt_df["lon"], gt_df["lat"])]
    parcels_gdf = gpd.GeoDataFrame(gt_df, geometry=geometry, crs="EPSG:4326")

    print(f"Parcels GeoDataFrame: {len(parcels_gdf)} rows")
    return parcels_gdf, gt_df, fire_perimeter


def run_reconstruction(parcels_gdf, fire_perimeter, raster_paths):
    """Run full reconstruction (Config D) and return result DataFrame."""
    print("\nRunning full reconstruction (Config D — all vegetation layers)...")
    result_df = reconstruct_fire_exposure(
        parcels_gdf=parcels_gdf,
        fire_perimeter=fire_perimeter,
        wind_dir_deg=CAMP_FIRE["wind_direction_deg"],
        wind_speed_kmh=CAMP_FIRE["wind_speed_kmh"],
        dem_path=raster_paths["dem"],
        fuel_path=raster_paths["fuel"],
        canopy_path=raster_paths["canopy"],
        ndvi_path=raster_paths["ndvi"],
        mode="reconstruction",
    )
    return result_df


def run_config(result_df, config: str):
    """Apply ablation config and return modified scores."""
    if config == "D":
        return result_df["intensity_score"].values

    print(f"Recomputing scores for Config {config}: {CONFIGS[config]}...")
    scores = result_df.apply(lambda row: recompute_intensity_score(row, config), axis=1)
    return scores.values


def distance_baseline(result_df):
    """Distance-only baseline: closer to edge = higher risk."""
    # Invert distance: parcels inside (negative distance) get highest score
    # Normalize to [0, 1]
    dist = result_df["distance_to_edge_m"].values
    # Inside perimeter: negative distance -> high risk
    # Further outside -> lower risk
    max_dist = np.abs(dist).max()
    if max_dist == 0:
        return np.zeros(len(dist))
    scores = 1.0 - (dist / max_dist + 1.0) / 2.0
    return np.clip(scores, 0, 1)


# ---------------------------------------------------------------------------
# Report formatting
# ---------------------------------------------------------------------------

def format_val(v, fmt=".3f"):
    """Format a value, handling None."""
    if v is None:
        return "  N/A"
    return f"{v:{fmt}}"


def print_report(all_results, edge_results):
    """Print the ablation study report table."""
    print("\n")
    print("VEGETATION ABLATION STUDY -- Camp Fire 2018")
    print("=" * 75)
    print(f"{'':30s}  {'ALL PARCELS':>20s}     {'EDGE ZONE (-1km to +500m)':>30s}")
    print(f"{'Config':30s}  {'AUC':>6s}  {'Spearman':>8s}   {'AUC':>6s}  {'Spearman':>8s}  {'P@10%':>6s}")
    print("-" * 75)

    config_order = ["A", "B", "C", "D"]
    config_labels = {
        "A": "A: No vegetation",
        "B": "B: + LANDFIRE fuel",
        "C": "C: + canopy cover",
        "D": "D: + NDVI moisture",
    }

    for c in config_order:
        r = all_results.get(c, {})
        e = edge_results.get(c, {})
        label = config_labels.get(c, c)
        auc = format_val(r.get("auc"))
        sp = format_val(r.get("spearman"), "+.3f")
        e_auc = format_val(e.get("auc"))
        e_sp = format_val(e.get("spearman"), "+.3f")
        e_p10 = format_val(e.get("p10", None), ".1%") if e.get("p10") is not None else "  N/A"
        print(f"{label:30s}  {auc:>6s}  {sp:>8s}   {e_auc:>6s}  {e_sp:>8s}  {e_p10:>6s}")

    print("-" * 75)

    # Baseline
    r = all_results.get("distance", {})
    e = edge_results.get("distance", {})
    auc = format_val(r.get("auc"))
    sp = format_val(r.get("spearman"), "+.3f")
    e_auc = format_val(e.get("auc"))
    e_sp = format_val(e.get("spearman"), "+.3f")
    e_p10 = format_val(e.get("p10", None), ".1%") if e.get("p10") is not None else "  N/A"
    print(f"{'Distance-only baseline':30s}  {auc:>6s}  {sp:>8s}   {e_auc:>6s}  {e_sp:>8s}  {e_p10:>6s}")

    print("=" * 75)


def run_single_config(config: str, json_output: Path | None = None):
    """Run a single ablation config and report metrics."""
    parcels_gdf, gt_df, fire_perimeter = load_data()
    raster_paths = _get_raster_paths()

    result_df = run_reconstruction(parcels_gdf, fire_perimeter, raster_paths)
    labels = gt_df["is_destroyed"].values.astype(float)

    scores = run_config(result_df, config)

    # Merge for edge metrics
    merged = result_df.copy()
    merged["config_score"] = scores
    merged["is_destroyed"] = labels

    metrics = compute_metrics(scores, labels, name=f"Config {config}")
    edge = compute_edge_metrics(merged, "config_score")

    distance_scores = distance_baseline(result_df)
    merged["score_distance"] = distance_scores
    distance_metrics = compute_metrics(distance_scores, labels, name="Distance-only baseline")
    distance_edge = compute_edge_metrics(merged, "score_distance")

    print(f"\n--- Config {config}: {CONFIGS[config]} ---")
    print(f"AUC:      {format_val(metrics['auc'])}")
    print(f"Spearman: {format_val(metrics['spearman'], '+.3f')}")
    print(f"Edge AUC: {format_val(edge['auc'])} (n={edge['n']})")
    print(f"Distance baseline AUC: {format_val(distance_metrics['auc'])}")
    print(f"Distance baseline edge AUC: {format_val(distance_edge['auc'])} (n={distance_edge['n']})")

    report = {
        "study": "Camp Fire 2018 reconstruction single-config validation",
        "condition": (
            "HINDCAST: final public fire perimeter is supplied as an input. "
            "Perimeter-blind ablation is a separate Camp Fire experiment."
        ),
        "config": config,
        "description": CONFIGS[config],
        "engine_commit": git_commit(),
        "command": " ".join(sys.argv),
        "environment": {
            "python": sys.version,
            "executable": sys.executable,
            "platform": platform.platform(),
            "cwd": os.getcwd(),
        },
        "n_parcels": int(len(labels)),
        "n_destroyed": int(labels.sum()),
        "destruction_rate": float(labels.mean()),
        "rasters_available": {k: str(v) if v else None for k, v in raster_paths.items()},
        "all_parcels": {
            "auc": metrics["auc"],
            "spearman": metrics["spearman"],
            "p10": metrics["p10"],
        },
        "edge_zone": edge,
        "baselines": {
            "distance_only": {
                "description": "Same-sample perimeter-distance shortcut; evaluation-only baseline.",
                "all_parcels": {
                    "auc": distance_metrics["auc"],
                    "spearman": distance_metrics["spearman"],
                    "p10": distance_metrics["p10"],
                },
                "edge_zone": distance_edge,
            }
        },
    }
    if json_output is not None:
        json_output.parent.mkdir(parents=True, exist_ok=True)
        json_output.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
        print(f"JSON report saved to: {json_output}")
    return report


def run_ablation():
    """Run full ablation study across all configs + baselines."""
    parcels_gdf, gt_df, fire_perimeter = load_data()
    raster_paths = _get_raster_paths()

    result_df = run_reconstruction(parcels_gdf, fire_perimeter, raster_paths)
    labels = gt_df["is_destroyed"].values.astype(float)

    # Merge labels into result_df for edge filtering
    merged = result_df.copy()
    merged["is_destroyed"] = labels

    all_results = {}
    edge_results = {}

    # Run each config
    for config in ["A", "B", "C", "D"]:
        scores = run_config(result_df, config)
        merged[f"score_{config}"] = scores

        m = compute_metrics(scores, labels, name=f"Config {config}: {CONFIGS[config]}")
        all_results[config] = {"auc": m["auc"], "spearman": m["spearman"]}

        e = compute_edge_metrics(merged, f"score_{config}")
        edge_results[config] = e

    # Distance-only baseline
    print("\nComputing distance-only baseline...")
    dist_scores = distance_baseline(result_df)
    merged["score_distance"] = dist_scores

    m = compute_metrics(dist_scores, labels, name="Distance-only baseline")
    all_results["distance"] = {"auc": m["auc"], "spearman": m["spearman"]}

    e = compute_edge_metrics(merged, "score_distance")
    edge_results["distance"] = e

    # Print report
    print_report(all_results, edge_results)

    # Save JSON report
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    report_path = RESULTS_DIR / "ablation_report.json"

    report = {
        "study": "Vegetation Ablation Study -- Camp Fire 2018",
        "n_parcels": len(labels),
        "n_destroyed": int(labels.sum()),
        "destruction_rate": float(labels.mean()),
        "rasters_available": {k: str(v) if v else None for k, v in raster_paths.items()},
        "configs": {},
        "baselines": {},
    }

    for config in ["A", "B", "C", "D"]:
        report["configs"][config] = {
            "description": CONFIGS[config],
            "all_parcels": all_results[config],
            "edge_zone": edge_results[config],
        }

    report["baselines"]["distance_only"] = {
        "all_parcels": all_results["distance"],
        "edge_zone": edge_results["distance"],
    }
    report["baselines"]["ml_ceiling"] = {
        "note": "Reference from prior work: AUC ~0.95 (uses outcome data, not pre-event only)"
    }

    report_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    print(f"\nReport saved to: {report_path}")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Vegetation Ablation Study for Camp Fire 2018 Reconstruction"
    )
    parser.add_argument(
        "--config",
        choices=["A", "B", "C", "D"],
        help="Run a single ablation config (A/B/C/D)",
    )
    parser.add_argument(
        "--ablation",
        action="store_true",
        help="Run full ablation study (all 4 configs + baselines)",
    )
    parser.add_argument(
        "--json-output",
        type=Path,
        help="Optional path for a machine-readable JSON report.",
    )

    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    if args.ablation:
        run_ablation()
    elif args.config:
        run_single_config(args.config, args.json_output)
    else:
        print("Please specify --config A/B/C/D or --ablation")
        print("Run with --help for usage details.")
        sys.exit(1)


if __name__ == "__main__":
    main()
