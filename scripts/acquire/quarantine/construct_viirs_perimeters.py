#!/usr/bin/env python3
# ruff: noqa
# QUARANTINED: salvaged from archive/main-20260702, but it imports old
# `gis_tools` and `advanced_gis_tools` physics modules that are not present in
# the R2 data-layer repo. Keep this here for later R3 porting; do not run it as
# an acquisition helper until those dependencies are restored or replaced.
"""
Construct fire perimeters from VIIRS hotspot data and compute features
for the 10 test buildings using CONSTRUCTED perimeters instead of NIFC final.

Steps:
1. Load VIIRS hotspots, accumulate by timestamp
2. Buffer each hotspot by ~375m (VIIRS pixel), union, convex hull
3. Save perimeters as GeoJSON at each timestamp
4. Pick best perimeters for comparison
5. Compute fire exposure features for all 10 test buildings
6. Compare constructed vs NIFC perimeter results
"""

import sys
import os
import json
import math
import warnings
from pathlib import Path
import numpy as np
import pandas as pd
from shapely.geometry import Point, MultiPoint, mapping
from shapely.ops import unary_union, nearest_points
import geopandas as gpd

warnings.filterwarnings("ignore")

# Setup paths
BASE = str(Path(__file__).resolve().parents[3])
sys.path.insert(0, os.path.join(BASE, "src/tools"))

from gis_tools import compute_fire_exposure, _load_fire_perimeter, _haversine_m, _bearing_deg
from advanced_gis_tools import (
    compute_fuel_connectivity,
    compute_fire_exposure_angle,
)

# Data paths
VIIRS_PATH = os.path.join(BASE, "data/external/firms/camp_fire_viirs.csv")
NIFC_PATH = os.path.join(BASE, "data/processed/camp_fire_2018_perimeter.geojson")
TEST_BUILDINGS = os.path.join(BASE, "data/test_buildings_10.csv")
LANDFIRE_PATH = os.path.join(BASE, "data/external/landfire/fbfm40.tif")
OSM_PATH = os.path.join(BASE, "data/external/osm/camp_fire_roads.graphml")
OUTPUT_DIR = os.path.join(BASE, "data/processed")

print("=" * 70)
print("VIIRS HOTSPOT PERIMETER CONSTRUCTION")
print("=" * 70)

# ─── Step 1: Load VIIRS data ─────────────────────────────────────────
viirs = pd.read_csv(VIIRS_PATH)
print(f"\nTotal VIIRS hotspots: {len(viirs)}")
print(f"Date range: {viirs['acq_date'].min()} to {viirs['acq_date'].max()}")
print(f"\nHotspots per timestamp:")
ts_counts = viirs.groupby(['acq_date', 'acq_time']).size().reset_index(name='count')
ts_counts = ts_counts.sort_values(['acq_date', 'acq_time'])
for _, row in ts_counts.iterrows():
    print(f"  {row['acq_date']} {int(row['acq_time']):04d} UTC: {row['count']} hotspots")

# ─── Step 2: Construct perimeters at each timestamp ──────────────────
print("\n" + "=" * 70)
print("CONSTRUCTING PERIMETERS")
print("=" * 70)

# VIIRS pixel size = 375m, but at nadir. Buffer by ~375m ≈ 0.0034 degrees at 39.7°N
# 1 degree ≈ 111,320 * cos(39.7°) ≈ 85,700m  → 375m ≈ 0.00437 degrees
# Use 0.004 as a reasonable approximation
BUFFER_DEG = 0.004

perimeters = {}
accumulated_points = []
perimeter_geojsons = {}

for _, row in ts_counts.iterrows():
    date, time = row['acq_date'], int(row['acq_time'])
    mask = (viirs['acq_date'] == date) & (viirs['acq_time'] == time)
    new_points = list(zip(viirs[mask]['longitude'], viirs[mask]['latitude']))
    accumulated_points.extend(new_points)

    if len(accumulated_points) >= 3:
        # Create points, buffer by VIIRS pixel size
        points = [Point(x, y) for x, y in accumulated_points]
        buffered = unary_union([p.buffer(BUFFER_DEG) for p in points])

        # Use convex hull for a cleaner perimeter
        perimeter = buffered.convex_hull

        # Also keep the union of buffers (more realistic shape)
        perimeter_detailed = buffered

        key = f"{date}_{time:04d}"

        # Area in sq degrees → approximate sq km
        # 1 deg lat ≈ 111 km, 1 deg lon ≈ 85.7 km at 39.7°N
        area_sq_km_approx = perimeter.area * 111 * 85.7
        area_detailed_sq_km = perimeter_detailed.area * 111 * 85.7

        perimeters[key] = {
            'convex_hull': perimeter,
            'buffered_union': perimeter_detailed,
            'n_hotspots': len(accumulated_points),
            'area_convex_km2': area_sq_km_approx,
            'area_buffered_km2': area_detailed_sq_km,
            'timestamp': f"{date} {time:04d} UTC",
        }

        print(f"  {key}: {len(accumulated_points):4d} hotspots, "
              f"convex={area_sq_km_approx:7.1f} km², "
              f"buffered={area_detailed_sq_km:7.1f} km²")

# ─── Step 3: Save key perimeters as GeoJSON ──────────────────────────
print("\n" + "=" * 70)
print("SAVING PERIMETERS")
print("=" * 70)

# Key timestamps:
# 2018-11-08_1950 — First VIIRS pass (~5.5 hrs after ignition)
# 2018-11-08_2130 — Second VIIRS pass, end of Nov 8 (~7 hrs)
# 2018-11-09_0949 — Next morning (~27 hrs)
# 2018-11-09_2111 — End of Nov 9
# 2018-11-10_2053 — End of Nov 10

key_timestamps = [
    "2018-11-08_1950",  # First detection
    "2018-11-08_2130",  # End of day 1
    "2018-11-09_0949",  # Morning of day 2
    "2018-11-09_2111",  # End of day 2
    "2018-11-10_2053",  # End of day 3
]

saved_files = {}
for key in key_timestamps:
    if key not in perimeters:
        print(f"  WARNING: {key} not in perimeters")
        continue

    data = perimeters[key]

    # Save both convex hull and buffered union versions
    for version, geom in [('convex', data['convex_hull']), ('buffered', data['buffered_union'])]:
        geojson = {
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "properties": {
                    "source": "VIIRS_constructed",
                    "timestamp": data['timestamp'],
                    "n_hotspots": data['n_hotspots'],
                    "version": version,
                },
                "geometry": mapping(geom)
            }]
        }
        filepath = os.path.join(OUTPUT_DIR, f"constructed_perimeter_{key}_{version}.geojson")
        with open(filepath, 'w') as f:
            json.dump(geojson, f, indent=2)
        saved_files[f"{key}_{version}"] = filepath
        print(f"  Saved: {os.path.basename(filepath)}")

# ─── Step 4: Compare with NIFC perimeter ─────────────────────────────
print("\n" + "=" * 70)
print("NIFC vs CONSTRUCTED PERIMETER COMPARISON")
print("=" * 70)

nifc = _load_fire_perimeter(NIFC_PATH)
nifc_area_km2 = nifc.area * 111 * 85.7
print(f"\nNIFC final perimeter area: {nifc_area_km2:.1f} km²")

for key in key_timestamps:
    if key not in perimeters:
        continue
    data = perimeters[key]
    convex_area = data['area_convex_km2']
    buffered_area = data['area_buffered_km2']

    # Intersection with NIFC
    intersection_convex = data['convex_hull'].intersection(nifc).area * 111 * 85.7
    iou_convex = intersection_convex / (convex_area + nifc_area_km2 - intersection_convex) if (convex_area + nifc_area_km2 - intersection_convex) > 0 else 0

    print(f"\n  {key} ({data['n_hotspots']} hotspots):")
    print(f"    Convex hull area:  {convex_area:7.1f} km² ({convex_area/nifc_area_km2*100:.0f}% of NIFC)")
    print(f"    Buffered union:    {buffered_area:7.1f} km² ({buffered_area/nifc_area_km2*100:.0f}% of NIFC)")
    print(f"    IoU with NIFC:     {iou_convex:.3f}")

# ─── Step 5: Compute features for test buildings ─────────────────────
print("\n" + "=" * 70)
print("COMPUTING FEATURES FOR 10 TEST BUILDINGS")
print("=" * 70)

test = pd.read_csv(TEST_BUILDINGS)

# Use the END OF NOV 8 perimeter (both VIIRS passes combined)
# This is what an agent would have ~7 hours after fire start
best_key = "2018-11-08_2130"
best_convex_path = saved_files.get(f"{best_key}_convex")
best_buffered_path = saved_files.get(f"{best_key}_buffered")

print(f"\nUsing constructed perimeter: {best_key}")
print(f"  Convex hull path: {best_convex_path}")
print(f"  Buffered union path: {best_buffered_path}")

# Load the NIFC final perimeter features for comparison
try:
    nifc_features = json.load(open(os.path.join(BASE, "data/test_buildings_10_features_v3.json")))
except:
    nifc_features = None

results = []
comparison_table = []

for i in range(len(test)):
    row = test.iloc[i]
    lat, lon = row['lat'], row['lon']
    building_id = row.get('objectid', i+1)
    scenario = row.get('scenario', f'Building {i+1}')
    damage = row.get('damage', 'Unknown')
    address = row.get('site_address', 'N/A')

    print(f"\n--- Building {i+1}: {scenario} ---")
    print(f"    Location: ({lat:.6f}, {lon:.6f})")
    print(f"    Actual damage: {damage}")

    # Compute fire exposure with CONSTRUCTED convex hull perimeter
    exposure_convex = compute_fire_exposure(lat, lon, best_convex_path)
    print(f"    [Convex]   inside={exposure_convex['inside_perimeter']}, "
          f"dist={exposure_convex['distance_to_edge_m']}m")

    # Compute fire exposure with CONSTRUCTED buffered union perimeter
    exposure_buffered = compute_fire_exposure(lat, lon, best_buffered_path)
    print(f"    [Buffered] inside={exposure_buffered['inside_perimeter']}, "
          f"dist={exposure_buffered['distance_to_edge_m']}m")

    # Compute fire exposure with NIFC perimeter for comparison
    exposure_nifc = compute_fire_exposure(lat, lon, NIFC_PATH)
    print(f"    [NIFC]     inside={exposure_nifc['inside_perimeter']}, "
          f"dist={exposure_nifc['distance_to_edge_m']}m")

    # Compute fire exposure angle with constructed perimeter
    try:
        angle_convex = compute_fire_exposure_angle(lat, lon, best_convex_path)
    except Exception as e:
        angle_convex = {'fire_arc_degrees': None, 'exposure_fraction': None, 'note': str(e)}

    try:
        angle_buffered = compute_fire_exposure_angle(lat, lon, best_buffered_path)
    except Exception as e:
        angle_buffered = {'fire_arc_degrees': None, 'exposure_fraction': None, 'note': str(e)}

    # Compute fuel connectivity with constructed perimeter
    try:
        fuel_conn_convex = compute_fuel_connectivity(lat, lon, LANDFIRE_PATH, OSM_PATH, best_convex_path)
    except Exception as e:
        fuel_conn_convex = {'fuel_continuity_pct': None, 'note': str(e)}

    try:
        fuel_conn_buffered = compute_fuel_connectivity(lat, lon, LANDFIRE_PATH, OSM_PATH, best_buffered_path)
    except Exception as e:
        fuel_conn_buffered = {'fuel_continuity_pct': None, 'note': str(e)}

    print(f"    [Convex]   arc={angle_convex.get('fire_arc_degrees')}°, "
          f"fuel_cont={fuel_conn_convex.get('fuel_continuity_pct')}%")
    print(f"    [Buffered] arc={angle_buffered.get('fire_arc_degrees')}°, "
          f"fuel_cont={fuel_conn_buffered.get('fuel_continuity_pct')}%")

    # Track status changes
    nifc_inside = exposure_nifc['inside_perimeter']
    convex_inside = exposure_convex['inside_perimeter']
    buffered_inside = exposure_buffered['inside_perimeter']

    status_change = "SAME"
    if nifc_inside != convex_inside:
        status_change = f"CHANGED (NIFC={nifc_inside} → Convex={convex_inside})"

    comparison_table.append({
        'building': i + 1,
        'scenario': scenario,
        'damage': damage,
        'nifc_inside': nifc_inside,
        'nifc_dist_m': exposure_nifc['distance_to_edge_m'],
        'convex_inside': convex_inside,
        'convex_dist_m': exposure_convex['distance_to_edge_m'],
        'buffered_inside': buffered_inside,
        'buffered_dist_m': exposure_buffered['distance_to_edge_m'],
        'status_change': status_change,
    })

    # Full feature record
    building_result = {
        'building_id': int(building_id) if not pd.isna(building_id) else i + 1,
        'scenario_num': int(row.get('scenario_num', i + 1)),
        'scenario': scenario,
        'address': address,
        'lat': float(lat),
        'lon': float(lon),
        'damage': damage,
        'perimeter_source': f"VIIRS_constructed_{best_key}",
        'features': {
            'fire_exposure_convex_hull': exposure_convex,
            'fire_exposure_buffered_union': exposure_buffered,
            'fire_exposure_nifc_comparison': exposure_nifc,
            'fire_exposure_angle_convex': angle_convex,
            'fire_exposure_angle_buffered': angle_buffered,
            'fuel_connectivity_convex': fuel_conn_convex,
            'fuel_connectivity_buffered': fuel_conn_buffered,
        },
        'status_change_vs_nifc': status_change,
    }
    results.append(building_result)

# ─── Step 6: Save results ────────────────────────────────────────────
output_path = os.path.join(BASE, "data/test_buildings_10_constructed_perimeter_features.json")
with open(output_path, 'w') as f:
    json.dump(results, f, indent=2, default=str)
print(f"\n\nSaved features to: {output_path}")

# ─── Step 7: Print comparison summary ────────────────────────────────
print("\n" + "=" * 70)
print("COMPARISON SUMMARY: CONSTRUCTED vs NIFC PERIMETER")
print("=" * 70)

print(f"\n{'#':>2} {'Scenario':<40} {'Damage':<20} {'NIFC':<8} {'Convex':<8} {'Buffered':<8} {'Change'}")
print("-" * 110)
for c in comparison_table:
    print(f"{c['building']:>2} {c['scenario']:<40} {c['damage']:<20} "
          f"{'IN' if c['nifc_inside'] else 'OUT':<8} "
          f"{'IN' if c['convex_inside'] else 'OUT':<8} "
          f"{'IN' if c['buffered_inside'] else 'OUT':<8} "
          f"{c['status_change']}")

# Distance comparison
print(f"\n{'#':>2} {'Scenario':<40} {'NIFC dist':>10} {'Convex dist':>12} {'Buffered dist':>14}")
print("-" * 85)
for c in comparison_table:
    nifc_d = f"{c['nifc_dist_m']:.0f}m" if c['nifc_dist_m'] is not None else "N/A"
    conv_d = f"{c['convex_dist_m']:.0f}m" if c['convex_dist_m'] is not None else "N/A"
    buff_d = f"{c['buffered_dist_m']:.0f}m" if c['buffered_dist_m'] is not None else "N/A"
    print(f"{c['building']:>2} {c['scenario']:<40} {nifc_d:>10} {conv_d:>12} {buff_d:>14}")

# Status change summary
changes = [c for c in comparison_table if "CHANGED" in c['status_change']]
print(f"\nBuildings with status change (NIFC vs Convex): {len(changes)}")
for c in changes:
    print(f"  Building {c['building']}: {c['scenario']} — {c['status_change']}")

# ─── Step 8: Also compute multi-timestamp evolution ──────────────────
print("\n" + "=" * 70)
print("PERIMETER EVOLUTION OVER TIME")
print("=" * 70)

# For the first 3 buildings, show how features change as perimeter grows
evolution_buildings = [0, 5, 6]  # Building 1 (destroyed), 6 (survived inside), 7 (edge destroyed)
evolution_keys = ["2018-11-08_1950", "2018-11-08_2130", "2018-11-09_0949", "2018-11-09_2111"]

for bi in evolution_buildings:
    row = test.iloc[bi]
    lat, lon = row['lat'], row['lon']
    print(f"\n  Building {bi+1}: {row['scenario']} (Actual: {row['damage']})")

    for key in evolution_keys:
        convex_path = saved_files.get(f"{key}_convex")
        if convex_path:
            exp = compute_fire_exposure(lat, lon, convex_path)
            inside_str = "INSIDE" if exp['inside_perimeter'] else "outside"
            print(f"    {key}: {inside_str}, dist={exp['distance_to_edge_m']:.0f}m")

# ─── Step 9: Save a comprehensive summary ────────────────────────────
summary = {
    'analysis_timestamp': '2026-04-09',
    'viirs_data': {
        'total_hotspots': int(len(viirs)),
        'date_range': f"{viirs['acq_date'].min()} to {viirs['acq_date'].max()}",
        'timestamps_count': len(ts_counts),
    },
    'perimeters_constructed': {
        key: {
            'timestamp': data['timestamp'],
            'n_hotspots': data['n_hotspots'],
            'area_convex_km2': round(data['area_convex_km2'], 1),
            'area_buffered_km2': round(data['area_buffered_km2'], 1),
            'pct_of_nifc': round(data['area_convex_km2'] / nifc_area_km2 * 100, 1),
        }
        for key, data in perimeters.items()
        if key in key_timestamps
    },
    'nifc_perimeter_area_km2': round(nifc_area_km2, 1),
    'demo_perimeter_used': best_key,
    'buildings_with_status_change': len(changes),
    'comparison_table': comparison_table,
}

summary_path = os.path.join(BASE, "data/processed/viirs_perimeter_analysis_summary.json")
with open(summary_path, 'w') as f:
    json.dump(summary, f, indent=2, default=str)
print(f"\nSummary saved to: {summary_path}")

print("\n" + "=" * 70)
print("DONE")
print("=" * 70)
