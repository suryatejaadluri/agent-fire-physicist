#!/usr/bin/env python3
"""Run the deterministic forecast engine over the Summit Fire threat-area buildings.

What this produces, in plain words: a ranked list of the buildings inside the
study area, ordered by how exposed the physics engine thinks each one is to the
Summit Fire, using ONLY information that existed before the fire's outcomes were
known. No machine-learning model is fit here and no language-model is called;
this is the repository's deterministic "forecast lane" (the same
``score_forecast_exposure`` kernel the Camp Fire receipt uses), driven by:

  * the pre-fire building footprints (the things we rank),
  * the fire's ignition point (to measure distance-decay of exposure),
  * the NWS wind FORECAST for the days ahead (as scalar wind parameters), and
  * the forecast-clean landscape layers in the locked pack (LANDFIRE fuel,
    pre-fire Sentinel-2 NDVI, and a dated static Copernicus GLO-30 elevation
    model that restores slope/aspect physics); canopy is absent by design and
    the engine falls back to a neutral default for it.

Before scoring, every locked pack file handed to the engine is passed through
``assert_forecast_admissible`` — the temporal-admission law — so the run REFUSES
to proceed if any input is anything other than ``forecast_clean``. That is the
machine-checked proof that this forecast used no after-the-fact information.

The outputs (written under ``experiments/summit2026-live-forecast/outputs/``):
  * ``summit2026_building_exposure_ranked.csv`` — every building with its rank
    and the engine's component scores.
  * ``summit2026_forecast_receipt.json`` — the run's provenance: timestamps,
    git commit, plan + manifest hashes, ignition point and wind source, engine
    parameters, admission result, and the top-ranked buildings.

Usage:
    .venv/bin/python experiments/summit2026-live-forecast/forecast_run.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

import geopandas as gpd  # noqa: E402
import pandas as pd  # noqa: E402

from src import receipts  # noqa: E402
from src.engine.forecast import (  # noqa: E402
    ORIGIN_DECAY_M,
    WIND_CONE_HALF_ANGLE_DEG,
    load_rasters,
    score_forecast_exposure,
)
from src.fetch.admission import acquisition_temporal_classes, assert_forecast_admissible  # noqa: E402

PACK = REPO_ROOT / "data" / "events" / "summit2026"
OUT_DIR = Path(__file__).resolve().parent / "outputs"

FOOTPRINTS = PACK / "footprints" / "summit_footprints_prefire.geojson"
FUEL = PACK / "rasters" / "summit_fbfm40_lf2024.tif"
NDVI = PACK / "rasters" / "summit_ndvi_pre.tif"
DEM = PACK / "rasters" / "summit_dem_glo30.tif"

# Scope + weather facts, pinned from the live public feeds on 2026-07-15.
# Ignition point: NIFC WFIGS Incident Locations (current), IRWIN
# {5A2DB248-4450-48D2-925C-0B1404F927A8}, FireDiscoveryDateTime
# 2026-07-10T19:48:05Z.
IGNITION_POINT = (-117.68601, 34.45499)  # (lon, lat)
IGNITION_SOURCE = {
    "feed": "NIFC WFIGS Incident Locations (current)",
    "irwin_id": "{5A2DB248-4450-48D2-925C-0B1404F927A8}",
    "fire_discovery_datetime_utc": "2026-07-10T19:48:05Z",
    "lon": IGNITION_POINT[0],
    "lat": IGNITION_POINT[1],
}
# Wind: NWS LOX gridpoint forecast (api.weather.gov/gridpoints/LOX/178,58),
# generated 2026-07-15T08:33:53Z. Near-term winds are light and W/WNW, backing
# to SW/S later. wind_dir_deg is the meteorological FROM direction; the engine
# pushes fire toward (dir + 180). We take the near-term daytime sector (WNW).
WIND = {
    "source": "NWS LOX gridpoint forecast api.weather.gov/gridpoints/LOX/178,58",
    "generated_utc": "2026-07-15T08:33:53Z",
    "forecast_periods_summary": [
        "Overnight: W 5-10 mph", "Wed: WNW 5 mph", "Wed night: SW 0-5 mph",
        "Thu: SSW 0-10 mph", "Thu night: SSW 5-10 mph", "Fri: S 5 mph",
    ],
    "wind_dir_deg_from": 292.5,  # WNW
    "wind_speed_kmh": 16.0,      # ~10 mph, the upper of the near-term forecast
    "note": (
        "A weather FORECAST issued during the fire; it is forward-looking and "
        "contains no building-damage-outcome information, so it is not leakage."
    ),
}


def _git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True
        ).strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def _manifest_sha256() -> str:
    return receipts.sha256_file(PACK / "MANIFEST.sha256")


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1) Prove every engine input is forecast_clean before touching the engine.
    engine_inputs = [FOOTPRINTS, DEM, FUEL, NDVI]
    assert_forecast_admissible(engine_inputs)
    classes = acquisition_temporal_classes("summit2026")
    admission = {
        str(p.relative_to(REPO_ROOT)): classes.get(f"data/events/summit2026/{p.relative_to(PACK).as_posix()}")
        for p in engine_inputs
    }
    print("temporal admission (all must be forecast_clean):", admission)

    # 2) Load the buildings and the forecast-clean rasters.
    parcels = gpd.read_file(FOOTPRINTS)
    if parcels.crs is None:
        parcels = parcels.set_crs("EPSG:4326")
    parcels = parcels.to_crs("EPSG:4326")
    print(f"buildings in study area: {len(parcels)}")

    rasters = load_rasters({"dem": DEM, "fuel": FUEL, "canopy": None, "ndvi": NDVI})

    # 3) Primary forecast lane: canonical perimeter-blind, distance-decay only
    #    (use_wind_cone=False) -- the same lane as the Camp Fire headline receipt.
    primary = score_forecast_exposure(
        parcels, rasters,
        ignition_point=IGNITION_POINT,
        wind_dir_deg=WIND["wind_dir_deg_from"],
        wind_speed_kmh=WIND["wind_speed_kmh"],
        use_wind_cone=False,
    )
    # 4) Sensitivity lane: downwind wind-cone modulation (use_wind_cone=True).
    windcone = score_forecast_exposure(
        parcels, rasters,
        ignition_point=IGNITION_POINT,
        wind_dir_deg=WIND["wind_dir_deg_from"],
        wind_speed_kmh=WIND["wind_speed_kmh"],
        use_wind_cone=True,
    )

    centroids = parcels.geometry.centroid
    out = pd.DataFrame({
        "building_index": parcels.index,
        "lon": centroids.x.values,
        "lat": centroids.y.values,
        "intensity_score": primary["intensity_score"].values,
        "distance_to_ignition_m": primary["origin_distance_m"].values,
        "distance_score": primary["distance_score"].values,
        "spread_rate_m_min": primary["spread_rate_m_min"].values,
        "flame_length_m": primary["flame_length_m"].values,
        "ember_exposure": primary["ember_exposure"].values,
        "fuel_model": primary["fuel_model"].values,
        "ndvi": primary["ndvi"].values,
        "vegetation_dryness": primary["vegetation_dryness"].values,
        "n_within_30m": primary["n_within_30m"].values,
        "cascade_potential": primary["cascade_potential"].values,
        "terrain_wind_multiplier": primary["terrain_wind_multiplier"].values,
        "effective_wind_speed_kmh": primary["effective_wind_speed"].values,
        "intensity_score_windcone": windcone["intensity_score"].values,
        "wind_cone_exposure": windcone["wind_cone_exposure"].values,
    })
    out = out.sort_values("intensity_score", ascending=False).reset_index(drop=True)
    out.insert(0, "rank", out.index + 1)
    out["rank_windcone"] = out["intensity_score_windcone"].rank(ascending=False, method="first").astype(int)

    ranked_csv = OUT_DIR / "summit2026_building_exposure_ranked.csv"
    out.to_csv(ranked_csv, index=False)

    generated = datetime.now(timezone.utc).isoformat()
    receipt = {
        "kind": "summit2026_live_forecast",
        "what_this_is": (
            "A perimeter-blind building-exposure forecast for the Summit Fire (Los "
            "Angeles County, CA), produced 2026-07-15. The precise, honest claim: "
            "this forecast was committed BEFORE any building-damage outcomes were "
            "PUBLISHED, and WITHOUT accessing any outcome information. It is NOT a "
            "before-the-fire forecast -- by the scope time the fire was ~64% "
            "contained, so much of the physical damage that will occur has likely "
            "already occurred. What the commit timestamp and pack fingerprints "
            "prove is the abstention: the ranking was fixed with no access to "
            "damage reports, post-ignition structure imagery, or news-derived "
            "building outcomes (verifiable from the pack MANIFEST -- see "
            "self_restriction below)."
        ),
        "claim_precise": (
            "Committed before any damage outcomes were published, and without "
            "accessing any outcome information."
        ),
        "containment_context": {
            "at_brief_time": {"percent_contained": 8, "as_of": "2026-07-15 (brief)"},
            "at_scope_time": {
                "percent_contained": 64,
                "as_of": "2026-07-15 (NIFC WFIGS live feed at scope time)",
            },
            "note": (
                "Both figures stated so the fire's maturity is not hidden. At 64% "
                "containment this is a pre-outcome-PUBLICATION forecast, not a "
                "pre-fire one."
            ),
        },
        "self_restriction": {
            "statement": (
                "This pack deliberately contains NO outcome information. Its "
                "integrity rests on that abstention being verifiable from the pack "
                "MANIFEST.sha256 (the only files are pre-fire footprints, LANDFIRE "
                "fuel, pre-fire NDVI, a dated static elevation model, and the "
                "perimeter used solely to slice the study area)."
            ),
            "deliberately_not_fetched": [
                "CAL FIRE / DINS structure damage inspections for this fire",
                "any post-ignition satellite or aerial imagery of the structures",
                "news-derived or crowd-sourced building damage/loss reports",
                "current (post-ignition) OpenStreetMap building edits",
                "the fire's containment/damage attributes on the perimeter record "
                "(out_fields restricted to geometry + identification)",
            ],
        },
        "artifact_is_two_things": {
            "a_pre_publication_forecast": (
                "A ranked exposure forecast that becomes GRADEABLE once Los Angeles "
                "County / CAL FIRE damage inspections publish; grading is a "
                "strictly-later, separate step that must not peek now."
            ),
            "b_operational_speed_proof": (
                "A live demonstration that the pipeline can produce a temporal-"
                "admission-verified forecast for an active incident within hours of "
                "acquiring public data -- this operational claim stands regardless "
                "of how the eventual grading turns out."
            ),
        },
        "generated_at_utc": generated,
        "git_commit": _git_commit(),
        "pack": "data/events/summit2026",
        "pack_manifest_sha256": _manifest_sha256(),
        "plan_sha256": receipts.sha256_file(PACK / "PLAN.yaml"),
        "temporal_admission": {
            "checked_inputs": [str(p.relative_to(REPO_ROOT)) for p in engine_inputs],
            "classes": admission,
            "result": "PASS: all engine inputs forecast_clean",
        },
        "ignition": IGNITION_SOURCE,
        "wind": WIND,
        "engine": {
            "lane": "forecast (perimeter-blind); src.engine.forecast.score_forecast_exposure",
            "primary_leg": "ignition_point_only (use_wind_cone=False)",
            "sensitivity_leg": "ignition_wind_cone (use_wind_cone=True)",
            "origin_decay_m": ORIGIN_DECAY_M,
            "wind_cone_half_angle_deg": WIND_CONE_HALF_ANGLE_DEG,
            "origin_decay_note": (
                "ORIGIN_DECAY_M is the engine's default spotting-distance prior "
                "(derived from the Camp Fire max spotting distance); no "
                "Summit-specific calibration exists, so the documented default "
                "is used. No model is fit; no post-fire field is read."
            ),
            "terrain": (
                "Copernicus DEM GLO-30 (dated static 2021 edition, forecast_clean) "
                "restores slope/aspect physics -- a first-order driver in the San "
                "Gabriel Mountains. Native EPSG:4326 float32 ~30 m; slope/aspect use "
                "a fixed 30 m cell size, a close approximation with minor east-west "
                "foreshortening by cos(latitude)."
            ),
            "absent_layers": {
                "canopy_cover": "NLCD TCC service multitemporal, not cleanly pinnable; 30% default",
            },
        },
        "buildings_scored": int(len(out)),
        "score_summary": {
            "intensity_score_max": float(out["intensity_score"].max()),
            "intensity_score_mean": float(out["intensity_score"].mean()),
            "intensity_score_min": float(out["intensity_score"].min()),
        },
        "outcomes_known_at_forecast_time": False,
        "ranked_output_csv": str(ranked_csv.relative_to(REPO_ROOT)),
        "top_20_buildings": json.loads(
            out.head(20)[
                ["rank", "building_index", "lon", "lat", "intensity_score",
                 "distance_to_ignition_m", "fuel_model", "vegetation_dryness",
                 "cascade_potential", "rank_windcone"]
            ].to_json(orient="records")
        ),
    }
    receipt_path = OUT_DIR / "summit2026_forecast_receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")

    print(f"scored {len(out)} buildings")
    print(f"wrote {ranked_csv}")
    print(f"wrote {receipt_path}")
    print("TOP 5:")
    print(out.head(5)[["rank", "lon", "lat", "intensity_score", "distance_to_ignition_m", "fuel_model"]].to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
