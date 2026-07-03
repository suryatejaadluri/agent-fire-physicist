#!/usr/bin/env python3
# ruff: noqa
"""
Fetch IRWIN and NIFC data for the 2018 Camp Fire.

Queries multiple NIFC ArcGIS REST endpoints to pull:
1. IRWIN incident record (Wildland Fire Incident Locations)
2. Fire perimeter history
3. SIT-209 report summaries
4. ICS-209-PLUS dataset reference

Saves raw JSON to derived/external/irwin/ by default.
"""

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

BASE_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE_DIR))

from scripts.acquire._guard import (  # noqa: E402
    add_update_manifest_arg,
    guard_manifest_locked_output,
    resolve_repo_path,
)

DEFAULT_OUT_DIR = BASE_DIR / "derived" / "external" / "irwin"
FIXED_RESULT_NAMES = [
    "irwin_incident_locations.json",
    "fire_perimeters.json",
    "sit209_reports.json",
    "service_catalog.json",
    "inform_occurrence.json",
    "ics209_plus_files.json",
    "direct_irwin.json",
    "geomac_2018.json",
]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help="Output directory. Defaults to untracked derived/external/irwin/.",
    )
    add_update_manifest_arg(parser)
    return parser


def preflight_fixed_outputs(out_dir: Path, *, update_manifest: bool) -> None:
    for name in FIXED_RESULT_NAMES:
        guard_manifest_locked_output(out_dir / name, update_manifest=update_manifest)


requests = None


def ensure_requests() -> None:
    global requests
    if requests is not None:
        return
    try:
        import requests as requests_module
    except ImportError:
        raise SystemExit(
            "ERROR: requests not installed. Install the acquisition dependencies before "
            "running fetch_irwin_campfire.py."
        )
    requests = requests_module

# Known NIFC ArcGIS service base
ARCGIS_BASE = "https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services"

# ============================================================
# 1. Discover the correct Wildland Fire Incident Locations layer
# ============================================================

# Multiple candidate service names for historical IRWIN data
IRWIN_CANDIDATES = [
    # The known viewshed layer
    f"{ARCGIS_BASE}/IRWIN_Post_2014_x_Viewsheds_3D_point/FeatureServer/0",
    # Common NIFC historical fire location service names
    f"{ARCGIS_BASE}/Wildland_Fire_Incident_Locations/FeatureServer/0",
    f"{ARCGIS_BASE}/WFIGS_-_Wildland_Fire_Locations/FeatureServer/0",
    f"{ARCGIS_BASE}/WFIGS_Wildland_Fire_Locations/FeatureServer/0",
    f"{ARCGIS_BASE}/Wildland_Fire_Locations/FeatureServer/0",
    f"{ARCGIS_BASE}/Historic_Wildland_Fire_Incident_Locations/FeatureServer/0",
    f"{ARCGIS_BASE}/WFIGS_-_2018_Wildland_Fire_Locations/FeatureServer/0",
    f"{ARCGIS_BASE}/2018_Wildland_Fire_Locations/FeatureServer/0",
    # InFORM occurrence data
    f"{ARCGIS_BASE}/InFORM_FireOccurrence_Public/FeatureServer/0",
]

# Perimeter history services
PERIMETER_CANDIDATES = [
    f"{ARCGIS_BASE}/InterAgencyFirePerimeterHistory_All_Years_View/FeatureServer/0",
    f"{ARCGIS_BASE}/Historic_Geomac_Perimeters_Combined_2000_2018/FeatureServer/0",
    f"{ARCGIS_BASE}/Historic_Geomac_Perimeters_2018/FeatureServer/0",
    f"{ARCGIS_BASE}/WFIGS_-_Wildland_Fire_Perimeters_Full_History/FeatureServer/0",
]

# SIT-209 services
SIT209_CANDIDATES = [
    f"{ARCGIS_BASE}/API_SIT209_active_incident_report_sumstats/FeatureServer/0",
    f"{ARCGIS_BASE}/API_SIT209_ytd_statistics_report_pivot/FeatureServer/0",
]

def query_arcgis(url, where_clause, out_fields="*", return_geometry=False,
                 result_count=50, extra_params=None):
    """Query an ArcGIS REST API feature layer."""
    params = {
        "where": where_clause,
        "outFields": out_fields,
        "returnGeometry": str(return_geometry).lower(),
        "resultRecordCount": result_count,
        "f": "json",
    }
    if extra_params:
        params.update(extra_params)

    try:
        resp = requests.get(f"{url}/query", params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        if "error" in data:
            return None, data["error"]
        features = data.get("features", [])
        return features, None
    except Exception as e:
        return None, str(e)


def check_service_exists(url):
    """Check if a feature service URL exists and return layer info."""
    try:
        resp = requests.get(url, params={"f": "json"}, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        if "error" in data:
            return None
        return data
    except:
        return None


def search_camp_fire_irwin():
    """Search multiple IRWIN-related services for Camp Fire data."""
    print("=" * 70)
    print("PHASE 1: Searching IRWIN/WFIGS layers for Camp Fire 2018")
    print("=" * 70)

    # Various where clauses to try
    where_clauses = [
        "IncidentName = 'CAMP' AND Year = 2018",
        "IncidentName = 'Camp' AND Year = 2018",
        "IncidentName LIKE '%Camp%' AND Year = 2018 AND POOState = 'US-CA'",
        "IncidentName LIKE '%CAMP%' AND Year = 2018",
        "IncidentName LIKE '%Camp%' AND POOCounty LIKE '%Butte%'",
        # Some services use different field names
        "INCIDENT = 'CAMP' AND FIRE_YEAR = 2018",
        "INCIDENT LIKE '%Camp%' AND FIRE_YEAR = 2018",
        "IncidentName LIKE '%Camp%' AND FireDiscoveryDateTime >= DATE '2018-11-01' AND FireDiscoveryDateTime <= DATE '2018-12-31'",
    ]

    all_results = {}

    for service_url in IRWIN_CANDIDATES:
        service_name = service_url.split("/services/")[1].split("/FeatureServer")[0]
        print(f"\n--- Checking: {service_name}")

        # First check if the service exists
        info = check_service_exists(service_url)
        if info is None:
            print(f"    [SKIP] Service does not exist or is not accessible")
            continue

        layer_name = info.get("name", "Unknown")
        field_names = [f["name"] for f in info.get("fields", [])]
        print(f"    [OK] Layer: {layer_name}, Fields: {len(field_names)}")

        # Try each where clause
        for wc in where_clauses:
            # Check if where clause fields exist in this layer
            features, error = query_arcgis(service_url, wc)
            if error:
                continue
            if features:
                print(f"    [FOUND] {len(features)} features with: {wc}")
                key = f"{service_name}__{wc}"
                all_results[key] = {
                    "service": service_url,
                    "where": wc,
                    "features": features,
                    "field_names": field_names,
                }
                break  # Found it, no need to try more where clauses
        else:
            # If no features found with any clause, try a broad query
            features, error = query_arcgis(service_url, "1=1", result_count=5)
            if features:
                sample_attrs = features[0].get("attributes", {})
                print(f"    [INFO] Sample field names: {list(sample_attrs.keys())[:10]}")
            else:
                print(f"    [EMPTY] No features or error: {error}")

    return all_results


def search_perimeter_data():
    """Search perimeter history for Camp Fire."""
    print("\n" + "=" * 70)
    print("PHASE 2: Searching Fire Perimeter History for Camp Fire 2018")
    print("=" * 70)

    where_clauses = [
        "INCIDENT = 'CAMP' AND FIRE_YEAR = 2018",
        "INCIDENT = 'Camp' AND FIRE_YEAR = 2018",
        "INCIDENT LIKE '%Camp%' AND FIRE_YEAR = 2018",
        "INCIDENT LIKE '%CAMP%' AND FIRE_YEAR_INT = 2018",
        # Try with state filter
        "INCIDENT LIKE '%Camp%' AND FIRE_YEAR = 2018 AND (SOURCE = 'CALFIRE' OR SOURCE = 'BLM')",
    ]

    all_results = {}

    for service_url in PERIMETER_CANDIDATES:
        service_name = service_url.split("/services/")[1].split("/FeatureServer")[0]
        print(f"\n--- Checking: {service_name}")

        info = check_service_exists(service_url)
        if info is None:
            print(f"    [SKIP] Service does not exist")
            continue

        layer_name = info.get("name", "Unknown")
        field_names = [f["name"] for f in info.get("fields", [])]
        print(f"    [OK] Layer: {layer_name}, Fields: {len(field_names)}")

        for wc in where_clauses:
            features, error = query_arcgis(service_url, wc, return_geometry=True)
            if error:
                continue
            if features:
                print(f"    [FOUND] {len(features)} features with: {wc}")
                key = f"{service_name}__{wc}"
                all_results[key] = {
                    "service": service_url,
                    "where": wc,
                    "features": features,
                    "field_names": field_names,
                }
                break
        else:
            features, error = query_arcgis(service_url, "1=1", result_count=3)
            if features:
                sample_attrs = features[0].get("attributes", {})
                print(f"    [INFO] Sample field names: {list(sample_attrs.keys())[:10]}")

    return all_results


def search_sit209():
    """Search SIT-209 data for Camp Fire reports."""
    print("\n" + "=" * 70)
    print("PHASE 3: Searching SIT-209 Situation Reports")
    print("=" * 70)

    all_results = {}

    for service_url in SIT209_CANDIDATES:
        service_name = service_url.split("/services/")[1].split("/FeatureServer")[0]
        print(f"\n--- Checking: {service_name}")

        info = check_service_exists(service_url)
        if info is None:
            print(f"    [SKIP] Service does not exist")
            continue

        layer_name = info.get("name", "Unknown")
        field_names = [f["name"] for f in info.get("fields", [])]
        print(f"    [OK] Layer: {layer_name}, Fields: {len(field_names)}")
        print(f"    [INFO] All fields: {field_names}")

        # Get sample records
        features, error = query_arcgis(service_url, "1=1", result_count=3)
        if features:
            sample_attrs = features[0].get("attributes", {})
            print(f"    [INFO] Sample record: {json.dumps(sample_attrs, indent=2)[:500]}")

            # Try Camp Fire queries
            for wc in [
                "IncidentName LIKE '%Camp%'",
                "INCIDENT LIKE '%Camp%'",
                "1=1",
            ]:
                features, error = query_arcgis(service_url, wc)
                if features:
                    print(f"    [FOUND] {len(features)} features with: {wc}")
                    key = f"{service_name}__{wc}"
                    all_results[key] = {
                        "service": service_url,
                        "where": wc,
                        "features": features,
                        "field_names": field_names,
                    }
                    break

    return all_results


def search_full_service_catalog():
    """Search the full NIFC ArcGIS catalog for any Camp Fire related services."""
    print("\n" + "=" * 70)
    print("PHASE 4: Searching full NIFC service catalog")
    print("=" * 70)

    # Get the full list of services
    try:
        resp = requests.get(f"{ARCGIS_BASE}", params={"f": "json"}, timeout=30)
        data = resp.json()
        services = data.get("services", [])
        print(f"Total services found: {len(services)}")

        # Filter for relevant services
        keywords = ["fire", "irwin", "wfigs", "incident", "location", "sit209",
                     "ics209", "camp", "2018", "inform", "occurrence", "wildland"]

        relevant = []
        for svc in services:
            name = svc.get("name", "").lower()
            if any(kw in name for kw in keywords):
                relevant.append(svc)

        print(f"Relevant services: {len(relevant)}")
        for svc in relevant:
            print(f"  - {svc['name']} ({svc.get('type', 'unknown')})")

        return relevant
    except Exception as e:
        print(f"Error: {e}")
        return []


def query_inform_fire_occurrence():
    """Query InFORM Fire Occurrence data which may have Camp Fire."""
    print("\n" + "=" * 70)
    print("PHASE 5: Querying InFORM Fire Occurrence (Public)")
    print("=" * 70)

    url = f"{ARCGIS_BASE}/InFORM_FireOccurrence_Public/FeatureServer/0"

    info = check_service_exists(url)
    if info is None:
        print("    [SKIP] InFORM service not available")
        return {}

    field_names = [f["name"] for f in info.get("fields", [])]
    print(f"    Fields: {field_names}")

    # Try various queries
    results = {}
    where_clauses = [
        "1=1",  # Sample first to see structure
    ]

    for wc in where_clauses:
        features, error = query_arcgis(url, wc, result_count=3)
        if features:
            sample = features[0].get("attributes", {})
            print(f"    [SAMPLE] {json.dumps(sample, indent=2)[:800]}")

            # Now try Camp Fire specific queries based on field names
            for field in ["IncidentName", "INCIDENT", "FIRE_NAME", "FireName"]:
                if field in sample:
                    camp_features, err = query_arcgis(
                        url,
                        f"{field} LIKE '%Camp%' AND OBJECTID > 0",
                        result_count=50
                    )
                    if camp_features:
                        print(f"    [FOUND] {len(camp_features)} with {field}")
                        results["inform"] = {
                            "features": camp_features,
                            "field_names": field_names,
                        }
                        break

    return results


def query_nifc_hub_search():
    """Use ArcGIS Online search to find Camp Fire items."""
    print("\n" + "=" * 70)
    print("PHASE 6: Searching ArcGIS Online for Camp Fire items")
    print("=" * 70)

    # Search NIFC org on ArcGIS Online
    search_url = "https://www.arcgis.com/sharing/rest/search"
    params = {
        "q": 'Camp Fire 2018 orgid:cJ9YHowT8TU7DUyn',
        "num": 20,
        "f": "json",
    }

    try:
        resp = requests.get(search_url, params=params, timeout=30)
        data = resp.json()
        results = data.get("results", [])
        print(f"Found {len(results)} items")

        for item in results:
            print(f"  - {item.get('title')} ({item.get('type')}) -> {item.get('url', 'N/A')}")

        return results
    except Exception as e:
        print(f"Error: {e}")
        return []


def query_arcgis_online_search():
    """Search ArcGIS Online broadly for IRWIN Camp Fire data."""
    print("\n" + "=" * 70)
    print("PHASE 7: Broad ArcGIS Online search for IRWIN Camp Fire")
    print("=" * 70)

    search_url = "https://www.arcgis.com/sharing/rest/search"

    searches = [
        'title:"Wildland Fire Incident Locations" owner:nifc_admin type:"Feature Service"',
        'title:"WFIGS" title:"2018" owner:nifc type:"Feature Service"',
        'title:"Wildland Fire Locations" type:"Feature Service" orgid:cJ9YHowT8TU7DUyn',
    ]

    all_items = []
    for q in searches:
        params = {"q": q, "num": 10, "f": "json"}
        try:
            resp = requests.get(search_url, params=params, timeout=30)
            data = resp.json()
            results = data.get("results", [])
            print(f"\nQuery: {q}")
            print(f"  Found: {len(results)} items")
            for item in results:
                item_url = item.get("url", "N/A")
                print(f"  - {item.get('title')} | {item.get('type')} | {item_url}")
                if item.get("url"):
                    all_items.append(item)
        except Exception as e:
            print(f"  Error: {e}")

    return all_items


def download_ics209_campfire(out_dir: Path, *, update_manifest: bool):
    """
    Download ICS-209-PLUS data for the Camp Fire from figshare.
    The dataset is large, so we query the API for file listing first.
    """
    print("\n" + "=" * 70)
    print("PHASE 8: ICS-209-PLUS Dataset (Figshare)")
    print("=" * 70)

    # Figshare article ID for the 1999-2020 dataset
    figshare_id = "19858927"
    api_url = f"https://api.figshare.com/v2/articles/{figshare_id}"

    try:
        resp = requests.get(api_url, timeout=30)
        data = resp.json()

        print(f"Title: {data.get('title')}")
        print(f"DOI: {data.get('doi')}")
        print(f"Published: {data.get('published_date')}")
        print(f"Version: {data.get('version')}")

        files = data.get("files", [])
        print(f"\nFiles available ({len(files)}):")

        target_files = []
        for f in files:
            size_mb = f.get("size", 0) / (1024 * 1024)
            print(f"  - {f['name']} ({size_mb:.1f} MB)")

            # We want the incident-level and SIT reports CSVs
            name_lower = f["name"].lower()
            if any(kw in name_lower for kw in ["ics209", "incident", "sitrep", "sit_rep"]):
                target_files.append(f)

        # Download relevant files (but not huge ones)
        downloaded = {}
        for f in files:
            size_mb = f.get("size", 0) / (1024 * 1024)
            name = f["name"]

            # Download CSVs and small files only (< 200 MB)
            if size_mb > 200:
                print(f"\n  [SKIP] {name} too large ({size_mb:.0f} MB)")
                continue

            # Prefer CSV/parquet files with incident or sitrep in name
            name_lower = name.lower()
            if not any(ext in name_lower for ext in [".csv", ".parquet", ".xlsx", ".zip"]):
                continue

            out_path = out_dir / name
            guard_manifest_locked_output(out_path, update_manifest=update_manifest)
            if out_path.exists():
                print(f"\n  [EXISTS] {name}")
                downloaded[name] = str(out_path)
                continue

            print(f"\n  [DOWNLOADING] {name} ({size_mb:.1f} MB)...")
            try:
                dl_resp = requests.get(f["download_url"], timeout=300, stream=True)
                dl_resp.raise_for_status()
                with open(out_path, "wb") as fp:
                    for chunk in dl_resp.iter_content(chunk_size=8192):
                        fp.write(chunk)
                print(f"  [SAVED] {out_path}")
                downloaded[name] = str(out_path)
            except Exception as e:
                print(f"  [ERROR] {e}")

        return downloaded
    except Exception as e:
        print(f"Error fetching figshare metadata: {e}")
        return {}


def try_direct_irwin_endpoints():
    """Try known NIFC endpoints that may have been renamed or restructured."""
    print("\n" + "=" * 70)
    print("PHASE 9: Direct IRWIN endpoint discovery")
    print("=" * 70)

    # Try to find the actual service by querying ArcGIS Online items API
    item_ids = [
        "3b52b3585ac341a69a92a366db96e7ef",  # Wildland Fire Incident Locations (from hub)
        "d8fbc5a9860c4cfbbcfccdb445baca00",  # Common WFIGS item
    ]

    results = {}
    for item_id in item_ids:
        url = f"https://www.arcgis.com/sharing/rest/content/items/{item_id}"
        try:
            resp = requests.get(url, params={"f": "json"}, timeout=15)
            data = resp.json()
            title = data.get("title", "N/A")
            item_url = data.get("url", "N/A")
            item_type = data.get("type", "N/A")

            print(f"\nItem {item_id}:")
            print(f"  Title: {title}")
            print(f"  Type: {item_type}")
            print(f"  URL: {item_url}")

            # If it's a feature service, try to query it
            if "FeatureServer" in str(item_url) or item_type == "Feature Service":
                service_url = item_url
                if not service_url.endswith("/0"):
                    service_url = f"{service_url}/0"

                info = check_service_exists(service_url)
                if info:
                    field_names = [f["name"] for f in info.get("fields", [])]
                    print(f"  Fields: {len(field_names)}")
                    print(f"  Field names: {field_names[:20]}")

                    # Query for Camp Fire
                    for wc in [
                        "IncidentName LIKE '%Camp%' AND FireDiscoveryDateTime >= TIMESTAMP '2018-11-01 00:00:00'",
                        "IncidentName LIKE '%Camp%'",
                        "IncidentName = 'CAMP'",
                    ]:
                        features, error = query_arcgis(service_url, wc, result_count=50)
                        if features:
                            print(f"  [FOUND] {len(features)} with: {wc}")
                            results[item_id] = features
                            break
        except Exception as e:
            print(f"  Error: {e}")

    # Also try the NIFC org-specific search
    try:
        search_url = "https://nifc.maps.arcgis.com/sharing/rest/search"
        params = {
            "q": 'title:"Wildland Fire Incident Locations" type:"Feature Service"',
            "num": 10,
            "f": "json"
        }
        resp = requests.get(search_url, params=params, timeout=15)
        data = resp.json()
        for item in data.get("results", []):
            print(f"\n  NIFC Search: {item.get('title')} -> {item.get('url')}")
    except:
        pass

    return results


def query_geomac_2018():
    """Query the GeoMAC 2018 perimeters specifically."""
    print("\n" + "=" * 70)
    print("PHASE 10: GeoMAC 2018 Perimeters")
    print("=" * 70)

    url = f"{ARCGIS_BASE}/Historic_Geomac_Perimeters_2018/FeatureServer/0"

    info = check_service_exists(url)
    if info is None:
        print("    [SKIP] GeoMAC 2018 service not available")
        # Try combined
        url = f"{ARCGIS_BASE}/Historic_GeoMAC_Perimeters_Combined_2000_2018/FeatureServer/0"
        info = check_service_exists(url)
        if info is None:
            print("    [SKIP] Combined GeoMAC also not available")
            # Try all services with GeoMAC in name
            try:
                resp = requests.get(f"{ARCGIS_BASE}", params={"f": "json"}, timeout=15)
                data = resp.json()
                for svc in data.get("services", []):
                    if "geomac" in svc["name"].lower() or "2018" in svc["name"]:
                        print(f"    [CATALOG] {svc['name']}")
            except:
                pass
            return {}

    field_names = [f["name"] for f in info.get("fields", [])]
    print(f"    Fields: {field_names}")

    where_clauses = [
        "incidentname LIKE '%Camp%'",
        "incidentname LIKE '%CAMP%'",
        "incidentname = 'CAMP'",
        "firename LIKE '%Camp%'",
    ]

    results = {}
    for wc in where_clauses:
        features, error = query_arcgis(url, wc, return_geometry=False)
        if features:
            print(f"    [FOUND] {len(features)} with: {wc}")
            results["geomac_2018"] = features
            break
        elif error:
            pass

    # Sample to see field names
    features, _ = query_arcgis(url, "1=1", result_count=2)
    if features:
        sample = features[0].get("attributes", {})
        print(f"    [SAMPLE] {list(sample.keys())}")

    return results


def save_results(all_data, out_dir: Path, *, update_manifest: bool) -> None:
    """Save all collected data to disk."""
    print("\n" + "=" * 70)
    print("SAVING RESULTS")
    print("=" * 70)

    out_dir.mkdir(parents=True, exist_ok=True)
    for name, data in all_data.items():
        filepath = out_dir / f"{name}.json"
        guard_manifest_locked_output(filepath, update_manifest=update_manifest)
        with open(filepath, "w") as f:
            json.dump(data, f, indent=2, default=str)
        print(f"  [SAVED] {filepath}")


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    out_dir = resolve_repo_path(args.out_dir)
    preflight_fixed_outputs(out_dir, update_manifest=args.update_manifest)
    out_dir.mkdir(parents=True, exist_ok=True)
    ensure_requests()

    all_data = {}

    # Phase 1: IRWIN incident locations
    irwin_results = search_camp_fire_irwin()
    if irwin_results:
        all_data["irwin_incident_locations"] = irwin_results

    # Phase 2: Fire perimeter history
    perimeter_results = search_perimeter_data()
    if perimeter_results:
        all_data["fire_perimeters"] = perimeter_results

    # Phase 3: SIT-209
    sit209_results = search_sit209()
    if sit209_results:
        all_data["sit209_reports"] = sit209_results

    # Phase 4: Catalog search
    catalog = search_full_service_catalog()
    if catalog:
        all_data["service_catalog"] = catalog

    # Phase 5: InFORM
    inform_results = query_inform_fire_occurrence()
    if inform_results:
        all_data["inform_occurrence"] = inform_results

    # Phase 6-7: ArcGIS Online search
    hub_results = query_nifc_hub_search()
    online_results = query_arcgis_online_search()

    # Phase 8: ICS-209-PLUS from Figshare
    ics209_files = download_ics209_campfire(out_dir, update_manifest=args.update_manifest)
    if ics209_files:
        all_data["ics209_plus_files"] = ics209_files

    # Phase 9: Direct IRWIN endpoints
    direct_results = try_direct_irwin_endpoints()
    if direct_results:
        all_data["direct_irwin"] = direct_results

    # Phase 10: GeoMAC 2018
    geomac_results = query_geomac_2018()
    if geomac_results:
        all_data["geomac_2018"] = geomac_results

    # Save all results
    save_results(all_data, out_dir, update_manifest=args.update_manifest)

    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"Data sections collected: {len(all_data)}")
    for key in all_data:
        print(f"  - {key}")
    print(f"\nOutput directory: {out_dir}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
