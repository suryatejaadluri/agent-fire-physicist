"""
Test GIS Tools on Camp Fire buildings.
======================================
Tests all 6 GIS tools on a mix of destroyed and surviving buildings.
Since no test_buildings_10.csv exists, we select 10 buildings from
the DINS dataset — 5 destroyed and 5 surviving — spread across Paradise.
"""
import os
import sys
import json
import time
import pandas as pd

# Add the tools directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gis_tools import (
    compute_fire_exposure,
    compute_terrain_risk,
    compute_vegetation_fuel,
    compute_wind_exposure,
    compute_building_vulnerability,
    compute_neighborhood_cascade,
    compute_all_features,
)

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PATHS = {
    'fire_perimeter': os.path.join(BASE, 'data/processed/camp_fire_final.geojson'),
    'dem': os.path.join(BASE, 'data/external/dem/camp_fire_dem_10m.tif'),
    'landfire': os.path.join(BASE, 'data/external/landfire/fbfm40.tif'),
    'ndvi': os.path.join(BASE, 'data/external/ndvi/camp_fire_ndvi_pre.tif'),
    'nlcd': os.path.join(BASE, 'data/external/nlcd/tree_canopy_cover.tif'),
    'weather': os.path.join(BASE, 'data/raw/camp_fire_weather/'),
    'dins': os.path.join(BASE, 'data/processed/camp_fire_clean.csv'),
}


def select_test_buildings(dins_path, n=10):
    """Select n test buildings — half destroyed, half survived."""
    df = pd.read_csv(dins_path)
    df.columns = [c.strip().lower() for c in df.columns]

    # Get 5 destroyed buildings spread across lat range
    destroyed = df[df['damage'].str.contains('Destroyed', na=False, case=False)].copy()
    destroyed = destroyed.dropna(subset=['lat', 'lon'])
    destroyed = destroyed.sort_values('lat')
    step_d = max(1, len(destroyed) // 5)
    selected_d = destroyed.iloc[::step_d].head(5)

    # Get 5 surviving buildings (No Damage)
    survived = df[df['damage'].str.contains('No Damage', na=False, case=False)].copy()
    survived = survived.dropna(subset=['lat', 'lon'])
    survived = survived.sort_values('lat')
    step_s = max(1, len(survived) // 5)
    selected_s = survived.iloc[::step_s].head(5)

    test = pd.concat([selected_d, selected_s], ignore_index=True)
    return test


def main():
    print("=" * 70)
    print("  GIS TOOLS TEST — Camp Fire Building Damage Agent")
    print("=" * 70)

    # Verify data paths
    print("\n[1/3] Verifying data paths...")
    all_ok = True
    for name, path in PATHS.items():
        exists = os.path.exists(path)
        status = "OK" if exists else "MISSING"
        if not exists:
            all_ok = False
        print(f"  {name:20s} {status:8s} {path}")

    if not all_ok:
        print("\nERROR: Some data paths are missing. Fix paths and retry.")
        return

    # Select test buildings
    print("\n[2/3] Selecting test buildings...")
    test_buildings = select_test_buildings(PATHS['dins'])
    print(f"  Selected {len(test_buildings)} buildings:")
    for i, row in test_buildings.iterrows():
        addr = row.get('site_address', row.get('street_name', 'N/A'))
        print(f"    #{i}: {addr} | {row['damage']} | ({row['lat']:.5f}, {row['lon']:.5f})")

    # Run tools on each building
    print(f"\n[3/3] Running 6 GIS tools on {len(test_buildings)} buildings...")
    t0 = time.time()

    for idx, (_, row) in enumerate(test_buildings.iterrows()):
        lat, lon = row['lat'], row['lon']
        addr = row.get('site_address', row.get('street_name', 'N/A'))
        damage = row['damage']

        print(f"\n{'=' * 70}")
        print(f"  Building {idx + 1}/{len(test_buildings)}: {addr}")
        print(f"  Damage: {damage} | Coords: ({lat:.5f}, {lon:.5f})")
        print(f"{'=' * 70}")

        # Tool 1: Fire Exposure
        t1 = time.time()
        fire = compute_fire_exposure(lat, lon, PATHS['fire_perimeter'])
        print(f"\n  --- Fire Exposure ({time.time()-t1:.2f}s) ---")
        for k, v in fire.items():
            print(f"    {k}: {v}")

        # Tool 2: Terrain Risk
        t1 = time.time()
        terrain = compute_terrain_risk(lat, lon, PATHS['dem'])
        print(f"\n  --- Terrain Risk ({time.time()-t1:.2f}s) ---")
        for k, v in terrain.items():
            print(f"    {k}: {v}")

        # Tool 3: Vegetation & Fuel
        t1 = time.time()
        veg = compute_vegetation_fuel(lat, lon, PATHS['landfire'], PATHS['ndvi'], PATHS['nlcd'])
        print(f"\n  --- Vegetation & Fuel ({time.time()-t1:.2f}s) ---")
        for k, v in veg.items():
            print(f"    {k}: {v}")

        # Tool 4: Wind Exposure
        t1 = time.time()
        wind = compute_wind_exposure(lat, lon, PATHS['weather'], PATHS['fire_perimeter'])
        print(f"\n  --- Wind Exposure ({time.time()-t1:.2f}s) ---")
        for k, v in wind.items():
            print(f"    {k}: {v}")

        # Tool 5: Building Vulnerability
        t1 = time.time()
        vuln = compute_building_vulnerability(lat, lon, PATHS['dins'])
        print(f"\n  --- Building Vulnerability ({time.time()-t1:.2f}s) ---")
        for k, v in vuln.items():
            print(f"    {k}: {v}")

        # Tool 6: Neighborhood Cascade
        t1 = time.time()
        cascade = compute_neighborhood_cascade(lat, lon, PATHS['dins'])
        print(f"\n  --- Neighborhood Cascade ({time.time()-t1:.2f}s) ---")
        for k, v in cascade.items():
            print(f"    {k}: {v}")

    elapsed = time.time() - t0
    print(f"\n{'=' * 70}")
    print(f"  COMPLETE — {len(test_buildings)} buildings × 6 tools in {elapsed:.1f}s")
    print(f"  Average: {elapsed/len(test_buildings):.2f}s per building")
    print(f"{'=' * 70}")


if __name__ == '__main__':
    main()
