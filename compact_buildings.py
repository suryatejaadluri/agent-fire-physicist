#!/usr/bin/env python3
import json
import os

with open("data/test_buildings_150_features.json") as f:
    features = json.load(f)

# Create compact one-line summaries for each building
batches = []
batch = []

for i, b in enumerate(features):
    bf = b.get('basic_features', {})
    af = b.get('advanced_features', {})

    fe = bf.get('fire_exposure', {})
    te = bf.get('terrain', {})
    veg = bf.get('vegetation', {})
    wind = bf.get('wind', {})
    bldg = bf.get('building', {})
    nb = bf.get('neighborhood', {})
    ds = bf.get('defensible_space', {})
    nq = bf.get('neighbor_quality', {})

    # Advanced
    fc = af.get('fuel_connectivity', {}) if isinstance(af, dict) else {}
    tpi = af.get('tpi', {}) if isinstance(af, dict) else {}
    twi = af.get('twi', {}) if isinstance(af, dict) else {}
    road = af.get('distance_to_road', {}) if isinstance(af, dict) else {}

    inside = fe.get('inside_perimeter', False)
    dist = fe.get('distance_to_edge_m', 0) or 0

    fuel_name = str(veg.get('fuel_model_name', '?'))[:20]
    struct_type = str(bldg.get('structure_type', '?'))[:25]

    summary = (
        f"B{i+1}: "
        f"{'IN' if inside else 'OUT'} {abs(dist):.0f}m | "
        f"fuel={fuel_name} ndvi={veg.get('ndvi','?')} can={veg.get('canopy_cover_pct','?')}% | "
        f"wind={wind.get('wind_speed_kmh','?')}km/h align={wind.get('wind_alignment_score','?')} {'DW' if wind.get('is_downwind') else ''} | "
        f"yr={bldg.get('year_built','?')} type={struct_type} vuln={bldg.get('vulnerability_score','?')} | "
        f"nsi_mat={bldg.get('construction_material','?')} found={bldg.get('foundation_type','?')} | "
        f"nb={nb.get('neighbors_within_100m','?')} sep={nb.get('min_separation_m','?')}m dest={nb.get('destruction_fraction_100m','?')} | "
        f"ds={ds.get('clearance_score','?')} | "
        f"fuel_cont={fc.get('fuel_continuity_pct','?')}% rdx={fc.get('num_road_crossings','?')} | "
        f"twi={twi.get('twi_value','?')} | "
        f"road={road.get('distance_to_road_m','?')}m type={road.get('nearest_road_type','?')}"
    )

    batch.append(summary)

    if len(batch) == 30:
        batches.append(batch)
        batch = []

if batch:
    batches.append(batch)

print(f"Created {len(batches)} batches of {[len(b) for b in batches]} buildings")

# Save each batch
os.makedirs("data", exist_ok=True)
for i, bat in enumerate(batches):
    with open(f"data/batch_{i+1}_of_{len(batches)}.txt", "w") as f:
        f.write("\n".join(bat))
    print(f"Batch {i+1}: {len(bat)} buildings saved")

# Also save all as one file
with open("data/all_150_compact.txt", "w") as f:
    for bat in batches:
        f.write("\n".join(bat) + "\n")

print("\nAll files saved.")
print("\n===== FIRST 5 LINES (sample) =====")
with open("data/all_150_compact.txt") as f:
    for i, line in enumerate(f):
        if i >= 5:
            break
        print(line.rstrip())

print("\n===== FULL all_150_compact.txt CONTENT =====")
with open("data/all_150_compact.txt") as f:
    print(f.read())
