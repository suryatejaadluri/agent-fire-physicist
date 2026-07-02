#!/usr/bin/env python3
"""Fetch IRWIN/NIFC Camp Fire reference records from ArcGIS REST services."""

from __future__ import annotations

import json
from pathlib import Path

import requests


REPO_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = REPO_ROOT / "data" / "external" / "irwin"
ARCGIS_BASE = "https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services"
SERVICES = {
    "irwin_viewshed_camp_fire.json": (
        f"{ARCGIS_BASE}/IRWIN_Post_2014_x_Viewsheds_3D_point/FeatureServer/0",
        "IncidentName LIKE '%Camp%' AND Year = 2018",
        False,
    ),
    "fire_perimeters.json": (
        f"{ARCGIS_BASE}/InterAgencyFirePerimeterHistory_All_Years_View/FeatureServer/0",
        "INCIDENT LIKE '%Camp%' AND FIRE_YEAR = 2018",
        True,
    ),
}


def query_arcgis(url: str, where: str, *, return_geometry: bool) -> dict[str, object]:
    params = {
        "where": where,
        "outFields": "*",
        "returnGeometry": str(return_geometry).lower(),
        "resultRecordCount": 2000,
        "f": "json",
    }
    response = requests.get(f"{url}/query", params=params, timeout=60)
    response.raise_for_status()
    payload = response.json()
    if "error" in payload:
        raise RuntimeError(payload["error"])
    return payload


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for filename, (url, where, return_geometry) in SERVICES.items():
        payload = query_arcgis(url, where, return_geometry=return_geometry)
        output = OUTPUT_DIR / filename
        output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(f"saved {len(payload.get('features', []))} features to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
