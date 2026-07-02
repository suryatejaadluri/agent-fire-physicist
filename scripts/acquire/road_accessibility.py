#!/usr/bin/env python3
"""Build road-accessibility features from local OSM data without touching locked outputs."""

from __future__ import annotations

import argparse
import json
import urllib.parse
import urllib.request
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST = REPO_ROOT / "data" / "MANIFEST.sha256"
DEFAULT_OSM_PATH = REPO_ROOT / "data" / "external" / "osm" / "camp_fire.osm"
DEFAULT_GRAPHML_PATH = REPO_ROOT / "data" / "external" / "osm" / "camp_fire_roads.graphml"
DEFAULT_BUILDINGS = REPO_ROOT / "data" / "test_buildings_10.csv"
DEFAULT_OUTPUT = REPO_ROOT / "derived" / "building_accessibility.json"
STATIONS = [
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
OVERPASS_QUERY = """
[out:xml][timeout:300];
(
  way["highway"]["highway"!~"footway|cycleway|path|pedestrian|steps|bridleway|construction|proposed|abandoned|service"]
    (39.65,-121.8,39.85,-121.2);
  >;
);
out body;
"""


def resolve_repo_path(path: Path) -> Path:
    return path if path.is_absolute() else REPO_ROOT / path


def manifest_paths() -> set[Path]:
    if not MANIFEST.exists():
        return set()
    paths = set()
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        _, rel_path = line.split(maxsplit=1)
        paths.add((REPO_ROOT / rel_path).resolve())
    return paths


def refuse_locked_output(output: Path, *, update_manifest: bool) -> None:
    output_resolved = output.resolve()
    if output_resolved in manifest_paths() and not update_manifest:
        rel = output_resolved.relative_to(REPO_ROOT)
        raise SystemExit(
            f"Refusing to overwrite manifest-locked output {rel}. "
            "Write to derived/ by default, or pass --update-manifest only as part of the "
            "documented data-lock procedure."
        )


def download_osm(osm_path: Path) -> None:
    if osm_path.exists():
        return
    osm_path.parent.mkdir(parents=True, exist_ok=True)
    payload = urllib.parse.urlencode({"data": OVERPASS_QUERY}).encode()
    request = urllib.request.Request("https://overpass-api.de/api/interpreter", data=payload)
    with urllib.request.urlopen(request, timeout=300) as response:
        osm_path.write_bytes(response.read())


def load_buildings(path: Path) -> list[dict[str, object]]:
    import pandas as pd

    df = pd.read_csv(path)
    required = {"lat", "lon"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"{path} missing required columns: {sorted(missing)}")
    buildings = []
    for index, row in df.iterrows():
        buildings.append(
            {
                "id": int(row["objectid"]) if "objectid" in df.columns else int(index + 1),
                "lat": float(row["lat"]),
                "lon": float(row["lon"]),
            }
        )
    return buildings


def load_graph(osm_path: Path, graphml_path: Path):
    import osmnx as ox

    if graphml_path.exists():
        return ox.load_graphml(graphml_path)
    if not osm_path.exists():
        download_osm(osm_path)
    graph = ox.graph_from_xml(osm_path, retain_all=False, simplify=True)
    graphml_path.parent.mkdir(parents=True, exist_ok=True)
    ox.save_graphml(graph, graphml_path)
    return graph


def station_results(graph, building: dict[str, object]) -> list[dict[str, object]]:
    import networkx as nx
    import osmnx as ox

    building_node = ox.nearest_nodes(graph, building["lon"], building["lat"])
    results = []
    for station in STATIONS:
        station_node = ox.nearest_nodes(graph, station["lon"], station["lat"])
        try:
            path_length = nx.shortest_path_length(graph, station_node, building_node, weight="length")
            drive_time_min = (path_length / 1000) / 30 * 60
            straight_line = ox.distance.great_circle(
                station["lat"], station["lon"], building["lat"], building["lon"]
            )
            results.append(
                {
                    "station": station["name"],
                    "road_distance_m": round(path_length),
                    "straight_line_m": round(straight_line),
                    "circuity_ratio": round(path_length / straight_line, 2)
                    if straight_line
                    else None,
                    "drive_time_min": round(drive_time_min, 1),
                }
            )
        except nx.NetworkXNoPath:
            results.append({"station": station["name"], "no_path": True})
    return sorted(results, key=lambda result: result.get("road_distance_m", 999999))


def build_accessibility(osm_path: Path, graphml_path: Path, buildings_path: Path) -> dict[str, object]:
    import osmnx as ox

    graph = load_graph(osm_path, graphml_path)
    graph_undirected = graph.to_undirected()
    outputs = []
    for building in load_buildings(buildings_path):
        node = ox.nearest_nodes(graph, building["lon"], building["lat"])
        node_data = graph.nodes[node]
        distance_to_road_m = ox.distance.great_circle(
            building["lat"], building["lon"], node_data["y"], node_data["x"]
        )
        neighbors = list(graph_undirected.neighbors(node))
        stations = station_results(graph, building)
        nearest = stations[0]
        outputs.append(
            {
                "building_id": building["id"],
                "lat": building["lat"],
                "lon": building["lon"],
                "nearest_road_node": int(node),
                "distance_to_nearest_road_m": round(distance_to_road_m),
                "is_dead_end": len(neighbors) <= 1,
                "num_road_connections": len(neighbors),
                "nearest_station": nearest.get("station"),
                "nearest_station_road_distance_m": nearest.get("road_distance_m"),
                "nearest_station_drive_time_min": nearest.get("drive_time_min"),
                "all_stations": stations,
            }
        )
    return {
        "metadata": {
            "network_source": "OpenStreetMap via osmnx",
            "network_type": "drive",
            "speed_assumption_kmh": 30,
            "num_stations": len(STATIONS),
            "num_buildings": len(outputs),
            "locked_output": False,
        },
        "stations": STATIONS,
        "buildings": outputs,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--osm", type=Path, default=DEFAULT_OSM_PATH)
    parser.add_argument("--graphml", type=Path, default=DEFAULT_GRAPHML_PATH)
    parser.add_argument("--buildings", type=Path, default=DEFAULT_BUILDINGS)
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output path. Defaults to untracked derived/building_accessibility.json.",
    )
    parser.add_argument(
        "--update-manifest",
        action="store_true",
        help="Permit writing a manifest-locked output only during the documented data-lock procedure.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    output = resolve_repo_path(args.output)
    refuse_locked_output(output, update_manifest=args.update_manifest)
    report = build_accessibility(
        resolve_repo_path(args.osm),
        resolve_repo_path(args.graphml),
        resolve_repo_path(args.buildings),
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"saved {output.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
