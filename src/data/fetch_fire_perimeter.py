"""
Fetch fire perimeter data from NIFC (National Interagency Fire Center).
Uses ArcGIS REST API to query historical fire perimeters.
"""

import json
import requests

from src.config import NIFC_ENDPOINTS, PROCESSED_DIR


def get_endpoint_for_year(year: int) -> str:
    if year in NIFC_ENDPOINTS:
        return NIFC_ENDPOINTS[year]
    elif 2010 <= year <= 2019:
        return NIFC_ENDPOINTS["2010s"]
    elif year >= 2020:
        return NIFC_ENDPOINTS["2020s"]
    else:
        return NIFC_ENDPOINTS["all"]


def fetch_fire_by_name(fire_name: str, year: int = None) -> dict:
    """
    Fetch fire perimeter by name from NIFC.

    Returns GeoJSON FeatureCollection.
    """
    endpoint = get_endpoint_for_year(year) if year else NIFC_ENDPOINTS["all"]

    where_clause = f"UPPER(incidentname) LIKE '%{fire_name.upper()}%'"
    if year:
        where_clause += f" AND fireyear = {year}"

    params = {
        "where": where_clause,
        "outFields": "*",
        "f": "geojson",
        "returnGeometry": "true",
    }

    print(f"Querying NIFC for '{fire_name}' fire...")
    response = requests.get(endpoint, params=params)
    response.raise_for_status()

    data = response.json()

    if "features" in data:
        print(f"Found {len(data['features'])} matching fire perimeter(s)")
        for feature in data["features"]:
            props = feature.get("properties", {})
            name = props.get("incidentname", "Unknown")
            fyear = props.get("fireyear", "Unknown")
            acres = props.get("gisacres", 0)
            if acres:
                print(f"  - {name} ({fyear}): {acres:,.0f} acres")
            else:
                print(f"  - {name} ({fyear})")
    else:
        print("No fires found matching criteria")

    return data


def fetch_camp_fire_2018() -> dict:
    return fetch_fire_by_name("Camp", year=2018)


def fetch_recent_ca_fires(days: int = 30) -> dict:
    params = {
        "where": "attr_POOState = 'US-CA'",
        "outFields": "*",
        "f": "geojson",
        "returnGeometry": "true",
        "orderByFields": "poly_CreateDate DESC",
        "resultRecordCount": 20,
    }

    print("Querying NIFC for recent California fires...")
    response = requests.get(NIFC_ENDPOINTS["current"], params=params)
    response.raise_for_status()
    return response.json()


def save_geojson(data: dict, filename: str):
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    filepath = PROCESSED_DIR / filename
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)
    print(f"Saved to: {filepath}")
    return filepath


if __name__ == "__main__":
    camp_fire = fetch_camp_fire_2018()
    if camp_fire.get("features"):
        save_geojson(camp_fire, "camp_fire_2018_perimeter.geojson")
