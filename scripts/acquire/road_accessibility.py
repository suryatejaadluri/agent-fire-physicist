#!/usr/bin/env python3
"""Build road-accessibility features from the local Camp Fire OSM graph."""

from __future__ import annotations

import json
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
OSM_DIR = REPO_ROOT / "data" / "external" / "osm"
OSM_PATH = OSM_DIR / "camp_fire.osm"
GRAPHML_PATH = OSM_DIR / "camp_fire_roads.graphml"
OUTPUT_PATH = REPO_ROOT / "data" / "building_accessibility.json"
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
BUILDINGS = [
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


def load_graph():
    import osmnx as ox

    if GRAPHML_PATH.exists():
        return ox.load_graphml(GRAPHML_PATH)
    if not OSM_PATH.exists():
        raise FileNotFoundError(f"missing {OSM_PATH}; run download_osm.py first")
    graph = ox.graph_from_xml(OSM_PATH, retain_all=False, simplify=True)
    ox.save_graphml(graph, GRAPHML_PATH)
    return graph


def nearest_station_results(graph, building: dict[str, float]) -> list[dict[str, object]]:
    import networkx as nx
    import osmnx as ox

    building_node = ox.nearest_nodes(graph, building["lon"], building["lat"])
    results: list[dict[str, object]] = []
    for station in STATIONS:
        station_node = ox.nearest_nodes(graph, station["lon"], station["lat"])
        try:
            path_length = nx.shortest_path_length(
                graph, station_node, building_node, weight="length"
            )
            drive_time_min = (path_length / 1000) / 30 * 60
            results.append(
                {
                    "station": station["name"],
                    "road_distance_m": round(path_length),
                    "drive_time_min": round(drive_time_min, 1),
                }
            )
        except nx.NetworkXNoPath:
            results.append({"station": station["name"], "no_path": True})
    return sorted(results, key=lambda row: row.get("road_distance_m", 999999))


def main() -> int:
    import osmnx as ox

    OSM_DIR.mkdir(parents=True, exist_ok=True)
    graph = load_graph()
    graph_undirected = graph.to_undirected()
    buildings = []
    for building in BUILDINGS:
        node = ox.nearest_nodes(graph, building["lon"], building["lat"])
        node_data = graph.nodes[node]
        distance_to_road_m = ox.distance.great_circle(
            building["lat"], building["lon"], node_data["y"], node_data["x"]
        )
        neighbors = list(graph_undirected.neighbors(node))
        stations = nearest_station_results(graph, building)
        buildings.append(
            {
                "building_id": building["id"],
                "lat": building["lat"],
                "lon": building["lon"],
                "nearest_road_node": int(node),
                "distance_to_nearest_road_m": round(distance_to_road_m),
                "is_dead_end": len(neighbors) <= 1,
                "num_road_connections": len(neighbors),
                "nearest_station": stations[0],
                "all_stations": stations,
            }
        )

    OUTPUT_PATH.write_text(
        json.dumps(
            {
                "metadata": {
                    "network_source": "OpenStreetMap via osmnx",
                    "network_type": "drive",
                    "speed_assumption_kmh": 30,
                    "num_stations": len(STATIONS),
                    "num_buildings": len(BUILDINGS),
                },
                "stations": STATIONS,
                "buildings": buildings,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"saved {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
