"""
Fetch building footprints from OpenStreetMap and Microsoft Building Footprints.
"""

import json
import subprocess
from pathlib import Path

import requests

from src.config import OVERPASS_API, EXTERNAL_DIR, PROCESSED_DIR


def fetch_osm_buildings(min_lat: float, min_lon: float, max_lat: float, max_lon: float) -> dict:
    """
    Fetch building footprints from OpenStreetMap via Overpass API.

    Returns GeoJSON FeatureCollection.
    """
    query = f"""
    [out:json][timeout:120];
    (
      way["building"]({min_lat},{min_lon},{max_lat},{max_lon});
      relation["building"]({min_lat},{min_lon},{max_lat},{max_lon});
    );
    out body;
    >;
    out skel qt;
    """

    print(f"Fetching OSM buildings in bbox: [{min_lat}, {min_lon}, {max_lat}, {max_lon}]...")
    response = requests.post(OVERPASS_API, data={"data": query})
    response.raise_for_status()

    geojson = _osm_to_geojson(response.json())
    print(f"Found {len(geojson['features'])} buildings from OSM")
    return geojson


def _osm_to_geojson(osm_data: dict) -> dict:
    """Convert Overpass API response to GeoJSON."""
    features = []
    nodes = {}

    for element in osm_data.get("elements", []):
        if element["type"] == "node":
            nodes[element["id"]] = [element["lon"], element["lat"]]

    for element in osm_data.get("elements", []):
        if element["type"] == "way" and "nodes" in element:
            coords = [nodes[nid] for nid in element["nodes"] if nid in nodes]
            if len(coords) >= 3:
                if coords[0] != coords[-1]:
                    coords.append(coords[0])
                features.append({
                    "type": "Feature",
                    "properties": element.get("tags", {}),
                    "geometry": {"type": "Polygon", "coordinates": [coords]},
                })

    return {"type": "FeatureCollection", "features": features}


def fetch_microsoft_buildings(bbox: dict, output_path: Path = None) -> Path:
    """
    Download Microsoft Building Footprints for a bounding box using Overture Maps CLI.

    Args:
        bbox: dict with min_lat, min_lon, max_lat, max_lon
        output_path: where to save the GeoJSON file

    Returns:
        Path to the downloaded GeoJSON file.
    """
    if output_path is None:
        output_path = EXTERNAL_DIR / "microsoft_buildings" / "camp_fire_buildings.geojson"

    output_path.parent.mkdir(parents=True, exist_ok=True)

    bbox_str = f"{bbox['min_lon']},{bbox['min_lat']},{bbox['max_lon']},{bbox['max_lat']}"

    print(f"Downloading Microsoft Building Footprints for bbox: {bbox_str}")
    print("This may take a few minutes...")

    cmd = [
        "overturemaps", "download",
        f"--bbox={bbox_str}",
        "-f", "geojson",
        "--type=building",
        "-o", str(output_path),
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"overturemaps CLI failed: {result.stderr}")
        print("Falling back to manual download...")
        return _fetch_microsoft_buildings_manual(bbox, output_path)

    print(f"Saved Microsoft buildings to: {output_path}")
    return output_path


def _fetch_microsoft_buildings_manual(bbox: dict, output_path: Path) -> Path:
    """
    Fallback: Stream Microsoft Building Footprints GeoJSONL and filter by bbox.
    Downloads the California file and filters locally.
    """
    import zipfile
    from io import BytesIO

    url = "https://usbuildingdata.blob.core.windows.net/usbuildings-v2/California.geojsonl.zip"
    print(f"Downloading California buildings from: {url}")
    print("Warning: This is a large file (~2GB). Consider installing overturemaps CLI instead.")

    response = requests.get(url, stream=True)
    response.raise_for_status()

    features = []
    total_bytes = 0

    with zipfile.ZipFile(BytesIO(response.content)) as zf:
        for name in zf.namelist():
            if name.endswith(".geojsonl"):
                with zf.open(name) as f:
                    for line in f:
                        total_bytes += len(line)
                        feature = json.loads(line)
                        coords = feature["geometry"]["coordinates"]

                        # Get centroid for quick bbox check
                        if feature["geometry"]["type"] == "Polygon":
                            ring = coords[0]
                            cx = sum(p[0] for p in ring) / len(ring)
                            cy = sum(p[1] for p in ring) / len(ring)
                        else:
                            continue

                        if (bbox["min_lat"] <= cy <= bbox["max_lat"] and
                                bbox["min_lon"] <= cx <= bbox["max_lon"]):
                            features.append(feature)

    geojson = {"type": "FeatureCollection", "features": features}

    with open(output_path, "w") as f:
        json.dump(geojson, f)

    print(f"Filtered {len(features)} buildings in bbox from {total_bytes / 1e9:.1f}GB")
    return output_path


def get_bbox_from_geojson(geojson: dict) -> dict:
    """Extract bounding box from GeoJSON features."""
    min_lat = min_lon = float("inf")
    max_lat = max_lon = float("-inf")

    for feature in geojson.get("features", []):
        geom = feature.get("geometry", {})
        coords = []
        if geom["type"] == "Polygon":
            coords = geom["coordinates"][0]
        elif geom["type"] == "MultiPolygon":
            for poly in geom["coordinates"]:
                coords.extend(poly[0])

        for lon, lat in coords:
            min_lat, min_lon = min(min_lat, lat), min(min_lon, lon)
            max_lat, max_lon = max(max_lat, lat), max(max_lon, lon)

    return {"min_lat": min_lat, "min_lon": min_lon, "max_lat": max_lat, "max_lon": max_lon}


def fetch_buildings_for_perimeter(perimeter_path: Path, padding: float = 0.02) -> dict:
    """Fetch OSM building footprints for a fire perimeter area."""
    with open(perimeter_path) as f:
        perimeter = json.load(f)

    bbox = get_bbox_from_geojson(perimeter)
    return fetch_osm_buildings(
        bbox["min_lat"] - padding, bbox["min_lon"] - padding,
        bbox["max_lat"] + padding, bbox["max_lon"] + padding,
    )


def save_geojson(data: dict, filename: str, directory: Path = None):
    directory = directory or PROCESSED_DIR
    directory.mkdir(parents=True, exist_ok=True)
    filepath = directory / filename
    with open(filepath, "w") as f:
        json.dump(data, f)
    size_kb = filepath.stat().st_size / 1024
    print(f"Saved to: {filepath} ({size_kb:.1f} KB)")
    return filepath
