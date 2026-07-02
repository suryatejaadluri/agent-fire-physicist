#!/usr/bin/env python3
# ruff: noqa
"""
Download OSM data using multiple Overpass servers with smaller queries.
"""
import urllib.request
import urllib.parse
import time
import sys
import os
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
osm_dir = REPO_ROOT / "data" / "external" / "osm"
os.makedirs(osm_dir, exist_ok=True)

# List of Overpass API endpoints to try
SERVERS = [
    "https://overpass-api.de/api/interpreter",
    "https://z.overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]

def download_overpass(query, timeout=120):
    """Try each server until one works."""
    data = urllib.parse.urlencode({"data": query}).encode()

    for server in SERVERS:
        try:
            print(f"  Trying {server.split('//')[1].split('/')[0]}...", end=" ")
            sys.stdout.flush()
            req = urllib.request.Request(server, data=data)
            t0 = time.time()
            with urllib.request.urlopen(req, timeout=timeout) as response:
                result = response.read()
                elapsed = time.time() - t0
                size_mb = len(result) / 1024 / 1024
                print(f"OK! {size_mb:.1f}MB in {elapsed:.1f}s")
                return result
        except Exception as e:
            print(f"FAILED ({e})")
            time.sleep(2)

    return None

# Try smaller bbox first (just Paradise core area)
print("Strategy 1: Download core Paradise area (smaller bbox)...")
sys.stdout.flush()

# Small bbox centered on Paradise: covers all buildings and most stations
query_small = """
[out:xml][timeout:120];
(
  way["highway"](39.62,-121.85,39.83,-121.38);
  >;
);
out body;
"""

result = download_overpass(query_small, timeout=180)

if result:
    path = os.path.join(osm_dir, "camp_fire.osm")
    with open(path, "wb") as f:
        f.write(result)
    print(f"Saved to {path} ({len(result)/1024/1024:.1f}MB)")
    sys.exit(0)

# Strategy 2: Even smaller, just Paradise town
print("\nStrategy 2: Even smaller bbox (Paradise town only)...")
sys.stdout.flush()

query_tiny = """
[out:xml][timeout:60];
(
  way["highway"](39.70,-121.67,39.83,-121.50);
  >;
);
out body;
"""

result = download_overpass(query_tiny, timeout=120)

if result:
    path = os.path.join(osm_dir, "camp_fire.osm")
    with open(path, "wb") as f:
        f.write(result)
    print(f"Saved to {path} ({len(result)/1024/1024:.1f}MB)")
    print("NOTE: Smaller bbox - some outlying stations may not have paths")
    sys.exit(0)

# Strategy 3: Download via Overpass map endpoint
print("\nStrategy 3: Map endpoint...")
sys.stdout.flush()

for server_base in ["https://overpass-api.de", "https://z.overpass-api.de", "https://overpass.kumi.systems"]:
    try:
        url = f"{server_base}/api/map?bbox=-121.7,39.65,-121.4,39.83"
        print(f"  Trying {server_base.split('//')[1]}...", end=" ")
        sys.stdout.flush()
        req = urllib.request.Request(url)
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=180) as response:
            result = response.read()
            elapsed = time.time() - t0
            print(f"OK! {len(result)/1024/1024:.1f}MB in {elapsed:.1f}s")

            path = os.path.join(osm_dir, "camp_fire.osm")
            with open(path, "wb") as f:
                f.write(result)
            print(f"Saved to {path}")
            sys.exit(0)
    except Exception as e:
        print(f"FAILED ({e})")
        time.sleep(2)

print("\nAll download strategies failed. Overpass API may be down.")
print("Falling back to osmnx place-based download...")

# Last resort: use osmnx with place name (uses Nominatim + Overpass)
try:
    import osmnx as ox
    ox.settings.timeout = 300
    ox.settings.log_console = True

    print("Downloading via osmnx place query 'Paradise, California'...")
    sys.stdout.flush()
    G = ox.graph_from_place("Paradise, California, USA", network_type="drive")
    ox.save_graphml(G, os.path.join(osm_dir, "camp_fire_roads.graphml"))
    print(f"Saved! Nodes: {G.number_of_nodes()}, Edges: {G.number_of_edges()}")
except Exception as e:
    print(f"osmnx place download also failed: {e}")
    sys.exit(1)
