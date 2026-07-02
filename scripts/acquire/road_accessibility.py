#!/usr/bin/env python3
# ruff: noqa
"""
Road Network Accessibility Analysis Tool v3
Downloads OSM data via single Overpass query, then builds graph with osmnx.
"""
import os
import sys
import json
import time
import subprocess
from pathlib import Path

# --- Step 0: Download OSM data via curl (single request, no osmnx splitting) ---
REPO_ROOT = Path(__file__).resolve().parents[2]
osm_path = REPO_ROOT / "data" / "external" / "osm" / "camp_fire.osm"
graphml_path = REPO_ROOT / "data" / "external" / "osm" / "camp_fire_roads.graphml"

os.makedirs(os.path.dirname(osm_path), exist_ok=True)

if not os.path.exists(osm_path) and not os.path.exists(graphml_path):
    print("Downloading OSM data via Overpass API (single request)...")
    sys.stdout.flush()

    # Overpass QL query for driveable roads in the Camp Fire bbox
    # bbox format for Overpass: south,west,north,east
    query = """
[out:xml][timeout:300];
(
  way["highway"]["highway"!~"footway|cycleway|path|pedestrian|steps|bridleway|construction|proposed|abandoned|service"]
    (39.65,-121.8,39.85,-121.2);
  >;
);
out body;
"""

    import urllib.request
    import urllib.parse

    url = "https://overpass-api.de/api/interpreter"
    data = urllib.parse.urlencode({"data": query}).encode()

    print(f"  Sending Overpass query...")
    sys.stdout.flush()

    try:
        req = urllib.request.Request(url, data=data)
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=300) as response:
            osm_data = response.read()
            elapsed = time.time() - t0
            print(f"  Downloaded {len(osm_data)/1024/1024:.1f}MB in {elapsed:.1f}s")

        with open(osm_path, "wb") as f:
            f.write(osm_data)
        print(f"  Saved to {osm_path}")
    except Exception as e:
        print(f"  Overpass download failed: {e}")
        print("  Trying alternative Overpass server (z.overpass-api.de)...")
        sys.stdout.flush()
        try:
            url2 = "https://z.overpass-api.de/api/interpreter"
            req = urllib.request.Request(url2, data=data)
            t0 = time.time()
            with urllib.request.urlopen(req, timeout=300) as response:
                osm_data = response.read()
                elapsed = time.time() - t0
                print(f"  Downloaded {len(osm_data)/1024/1024:.1f}MB in {elapsed:.1f}s")

            with open(osm_path, "wb") as f:
                f.write(osm_data)
            print(f"  Saved to {osm_path}")
        except Exception as e2:
            print(f"  Alternative also failed: {e2}")
            print("  Trying direct map download...")
            sys.stdout.flush()
            # Last resort: direct map API
            try:
                map_url = "https://overpass-api.de/api/map?bbox=-121.8,39.65,-121.2,39.85"
                req = urllib.request.Request(map_url)
                t0 = time.time()
                with urllib.request.urlopen(req, timeout=300) as response:
                    osm_data = response.read()
                    elapsed = time.time() - t0
                    print(f"  Downloaded {len(osm_data)/1024/1024:.1f}MB in {elapsed:.1f}s")

                with open(osm_path, "wb") as f:
                    f.write(osm_data)
                print(f"  Saved to {osm_path}")
            except Exception as e3:
                print(f"  All download methods failed: {e3}")
                sys.exit(1)

    sys.stdout.flush()

# Now import osmnx (after download to avoid timeout issues)
import osmnx as ox
import networkx as nx

print("=" * 70)
print("ROAD NETWORK ACCESSIBILITY ANALYSIS - Camp Fire Area")
print("=" * 70)

# --- Step 1: Load or build graph ---
if os.path.exists(graphml_path):
    print("\n[1/3] Loading cached road network graph...")
    G = ox.load_graphml(graphml_path)
elif os.path.exists(osm_path):
    print("\n[1/3] Building road network graph from downloaded OSM data...")
    sys.stdout.flush()
    t0 = time.time()
    G = ox.graph_from_xml(osm_path, retain_all=False, simplify=True)
    elapsed = time.time() - t0
    print(f"      Graph built in {elapsed:.1f}s")
    ox.save_graphml(G, graphml_path)
    print(f"      Saved to {graphml_path}")
else:
    print("ERROR: No OSM data or cached graph found!")
    sys.exit(1)

print(f"      Nodes: {G.number_of_nodes()}, Edges: {G.number_of_edges()}")
sys.stdout.flush()

# --- Step 2: Define stations and buildings ---
stations = [
    {"name": "Paradise Station 1", "lat": 39.7596, "lon": -121.6219},
    {"name": "Paradise Station 2", "lat": 39.7730, "lon": -121.6065},
    {"name": "CAL FIRE Station 35", "lat": 39.7700, "lon": -121.5850},
    {"name": "CAL FIRE Station 36 Neal Rd", "lat": 39.7280, "lon": -121.6400},
    {"name": "Magalia Fire Center", "lat": 39.8120, "lon": -121.5780},
    {"name": "Station 31 Magalia", "lat": 39.8200, "lon": -121.6100},
    {"name": "Station 33", "lat": 39.8050, "lon": -121.6150},
    {"name": "Station 61 Berry Creek", "lat": 39.6450, "lon": -121.4050},
    {"name": "Station 37 Concow", "lat": 39.7850, "lon": -121.5200},
    {"name": "Chico Station 1", "lat": 39.7285, "lon": -121.8365},
    {"name": "Chico Station 5", "lat": 39.7490, "lon": -121.7870},
]

buildings = [
    {"id": 1, "lat": 39.7621, "lon": -121.5815},
    {"id": 2, "lat": 39.7496, "lon": -121.6368},
    {"id": 3, "lat": 39.8175, "lon": -121.6063},
    {"id": 4, "lat": 39.6390, "lon": -121.4661},
    {"id": 5, "lat": 39.7527, "lon": -121.6476},
    {"id": 6, "lat": 39.7634, "lon": -121.5928},
    {"id": 7, "lat": 39.7335, "lon": -121.7590},
    {"id": 8, "lat": 39.7680, "lon": -121.6089},
    {"id": 9, "lat": 39.8163, "lon": -121.5979},
    {"id": 10, "lat": 39.7952, "lon": -121.5070},
]

# --- Step 3: Pre-compute station nodes ---
print("\n[2/3] Mapping stations and buildings to road network nodes...")
sys.stdout.flush()
station_nodes = {}
for s in stations:
    s_node = ox.nearest_nodes(G, s["lon"], s["lat"])
    station_nodes[s["name"]] = s_node
    node_data = G.nodes[s_node]
    dist_to_node = ox.distance.great_circle(s["lat"], s["lon"], node_data["y"], node_data["x"])
    print(f"  Station '{s['name']}' -> node {s_node} ({dist_to_node:.0f}m to nearest road)")
sys.stdout.flush()

# --- Step 4: Analyze each building ---
print("\n[3/3] Computing accessibility for each building...")
print("-" * 70)
sys.stdout.flush()

# Pre-compute undirected graph once
G_undirected = G.to_undirected()

all_results = []

for b in buildings:
    b_node = ox.nearest_nodes(G, b["lon"], b["lat"])
    node_data = G.nodes[b_node]
    dist_to_road = ox.distance.great_circle(b["lat"], b["lon"], node_data["y"], node_data["x"])

    # Check road type of access road
    edges = list(G.edges(b_node, data=True))
    in_edges = list(G.in_edges(b_node, data=True))
    all_edges = edges + in_edges

    # Determine road types
    road_types = set()
    for u, v, data in all_edges:
        highway = data.get("highway", "unknown")
        if isinstance(highway, list):
            road_types.update(highway)
        else:
            road_types.add(highway)

    # Check dead-end
    neighbors = list(G_undirected.neighbors(b_node))
    is_dead_end = len(neighbors) <= 1

    # Compute routes from each station
    station_results = []
    for s in stations:
        s_node = station_nodes[s["name"]]
        try:
            path_length = nx.shortest_path_length(G, s_node, b_node, weight="length")
            drive_time_min = (path_length / 1000) / 30 * 60

            straight_line = ox.distance.great_circle(
                s["lat"], s["lon"], b["lat"], b["lon"]
            )
            circuity = path_length / straight_line if straight_line > 0 else 1.0

            station_results.append({
                "station": s["name"],
                "road_distance_m": round(path_length),
                "straight_line_m": round(straight_line),
                "circuity_ratio": round(circuity, 2),
                "drive_time_min": round(drive_time_min, 1),
            })
        except nx.NetworkXNoPath:
            station_results.append({
                "station": s["name"],
                "road_distance_m": None,
                "straight_line_m": None,
                "circuity_ratio": None,
                "drive_time_min": None,
                "no_path": True,
            })

    station_results.sort(key=lambda x: x.get("road_distance_m") or 999999)

    nearest = station_results[0]
    stations_within_5min = sum(
        1 for r in station_results
        if r.get("drive_time_min") is not None and r["drive_time_min"] <= 5
    )
    stations_within_10min = sum(
        1 for r in station_results
        if r.get("drive_time_min") is not None and r["drive_time_min"] <= 10
    )
    unreachable = sum(1 for r in station_results if r.get("no_path"))

    building_result = {
        "building_id": b["id"],
        "lat": b["lat"],
        "lon": b["lon"],
        "nearest_road_node": int(b_node),
        "distance_to_nearest_road_m": round(dist_to_road),
        "access_road_types": sorted(list(road_types)),
        "is_dead_end": is_dead_end,
        "num_road_connections": len(neighbors),
        "nearest_station": nearest["station"],
        "nearest_station_road_distance_m": nearest["road_distance_m"],
        "nearest_station_drive_time_min": nearest.get("drive_time_min"),
        "stations_within_5min": stations_within_5min,
        "stations_within_10min": stations_within_10min,
        "unreachable_stations": unreachable,
        "all_stations": station_results,
    }
    all_results.append(building_result)

    print(f"\nBuilding {b['id']} ({b['lat']}, {b['lon']}):")
    print(f"  Access road: {', '.join(sorted(road_types))} | Dead-end: {is_dead_end} | Connections: {len(neighbors)}")
    print(f"  Distance to nearest road: {dist_to_road:.0f}m")
    print(f"  Nearest station: {nearest['station']}")
    if nearest.get("road_distance_m") is not None:
        print(f"    Road distance: {nearest['road_distance_m']}m | Drive time: {nearest['drive_time_min']}min")
        if nearest.get("circuity_ratio"):
            print(f"    Circuity ratio: {nearest['circuity_ratio']}x (road vs straight-line)")
    else:
        print(f"    NO PATH AVAILABLE")
    print(f"  Stations within 5 min: {stations_within_5min}")
    print(f"  Stations within 10 min: {stations_within_10min}")
    if unreachable > 0:
        no_path_names = [r["station"] for r in station_results if r.get("no_path")]
        print(f"  Unreachable stations ({unreachable}): {', '.join(no_path_names)}")

    print(f"  Top 3 closest:")
    for i, sr in enumerate(station_results[:3]):
        if sr.get("no_path"):
            print(f"    {i+1}. {sr['station']} -- NO PATH")
        else:
            print(f"    {i+1}. {sr['station']} -- {sr['road_distance_m']}m ({sr['drive_time_min']}min)")
    sys.stdout.flush()

# --- Save results ---
output_path = REPO_ROOT / "data" / "building_accessibility.json"
with open(output_path, "w") as f:
    json.dump({
        "metadata": {
            "description": "Road network accessibility analysis for Camp Fire area buildings",
            "network_source": "OpenStreetMap via osmnx",
            "network_type": "drive",
            "bounding_box": {"north": 39.85, "south": 39.65, "east": -121.2, "west": -121.8},
            "network_nodes": G.number_of_nodes(),
            "network_edges": G.number_of_edges(),
            "speed_assumption_kmh": 30,
            "num_stations": len(stations),
            "num_buildings": len(buildings),
        },
        "stations": stations,
        "buildings": all_results,
    }, f, indent=2)

print(f"\n{'=' * 70}")
print(f"Results saved to: {output_path}")
print(f"{'=' * 70}")

# --- Summary statistics ---
print("\n--- SUMMARY ---")
valid_times = [r["nearest_station_drive_time_min"] for r in all_results if r["nearest_station_drive_time_min"] is not None]
avg_nearest = sum(valid_times) / len(valid_times) if valid_times else 0
dead_ends = sum(1 for r in all_results if r["is_dead_end"])
no_5min = sum(1 for r in all_results if r["stations_within_5min"] == 0)
no_10min = sum(1 for r in all_results if r["stations_within_10min"] == 0)

print(f"Average nearest station drive time: {avg_nearest:.1f} min")
print(f"Buildings on dead-end roads: {dead_ends}/{len(buildings)}")
print(f"Buildings with NO station within 5 min: {no_5min}/{len(buildings)}")
print(f"Buildings with NO station within 10 min: {no_10min}/{len(buildings)}")

all_road_types = {}
for r in all_results:
    for rt in r["access_road_types"]:
        all_road_types[rt] = all_road_types.get(rt, 0) + 1
print(f"\nAccess road type distribution:")
for rt, count in sorted(all_road_types.items(), key=lambda x: -x[1]):
    print(f"  {rt}: {count} buildings")

print(f"\nCircuity analysis (road distance / straight-line distance):")
for r in all_results:
    nearest_sr = r["all_stations"][0]
    circ = nearest_sr.get("circuity_ratio", "N/A")
    print(f"  Building {r['building_id']}: {circ}x")
