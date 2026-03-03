"""
Configuration constants for GeoAI Triage Engine.
All fire parameters, paths, API endpoints, and model weights.
"""

from pathlib import Path
import os

# Project paths
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / os.getenv("DATA_DIR", "data")
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
EXTERNAL_DIR = DATA_DIR / "external"
RESULTS_DIR = PROJECT_ROOT / os.getenv("RESULTS_DIR", "results")

# API endpoints
NIFC_ENDPOINTS = {
    2018: "https://services3.arcgis.com/T4QMspbfLg3qTGWY/ArcGIS/rest/services/Historic_Geomac_Perimeters_2018/FeatureServer/0/query",
    2019: "https://services3.arcgis.com/T4QMspbfLg3qTGWY/ArcGIS/rest/services/Historic_GeoMAC_Perimeters_2019/FeatureServer/0/query",
    "2010s": "https://services3.arcgis.com/T4QMspbfLg3qTGWY/ArcGIS/rest/services/InteragencyFirePerimeterHistory_2010s_Read_Only/FeatureServer/0/query",
    "2020s": "https://services3.arcgis.com/T4QMspbfLg3qTGWY/ArcGIS/rest/services/InterAgencyFirePerimeterHistory_2020s_Read_Only/FeatureServer/0/query",
    "current": "https://services3.arcgis.com/T4QMspbfLg3qTGWY/ArcGIS/rest/services/WFIGS_Interagency_Perimeters/FeatureServer/0/query",
    "all": "https://services3.arcgis.com/T4QMspbfLg3qTGWY/ArcGIS/rest/services/InterAgencyFirePerimeterHistory_All_Years_View/FeatureServer/0/query",
}

OVERPASS_API = "https://overpass-api.de/api/interpreter"

# Camp Fire 2018 parameters
CAMP_FIRE = {
    "name": "Camp Fire 2018",
    "origin": (-121.4377, 39.8103),  # Near Pulga, CA (lon, lat)
    "wind_direction_deg": 45,  # NE Diablo winds
    "wind_speed_kmh": 80,  # ~50 mph sustained
    "start_date": "2018-11-08",
    "end_date": "2018-11-25",
    "total_acres": 153_336,
    "structures_destroyed": 18_804,
    "insured_losses_usd": 12_500_000_000,
    "bbox": {
        "min_lat": 39.60,
        "max_lat": 39.90,
        "min_lon": -121.80,
        "max_lon": -121.45,
    },
    "max_spotting_distance_km": 6.3,
    "peak_spread_rate_kmh": 33,
}

# Damage classification mapping
DAMAGE_LABELS = {
    "No Damage": 0,
    "Affected (>0-10%)": 1,
    "Minor (10-25%)": 2,
    "Major (25-50%)": 3,
    "Destroyed (>50%)": 4,
}

# Physics engine constants
EARTH_RADIUS_M = 6_371_000
STEFAN_BOLTZMANN = 5.67e-8  # W/m^2/K^4
DEGREES_TO_METERS = 111_000  # approximate at mid-latitudes

# Radiant heat thresholds (kW/m^2)
HEAT_THRESHOLDS = {
    "piloted_ignition": 12.5,
    "spontaneous_ignition": 25.0,
    "structural_failure": 40.0,
}

# Physics model weights (v2 - calibrated on Camp Fire)
PHYSICS_WEIGHTS = {
    "distance_to_edge": 0.25,
    "ember_probability": 0.20,
    "wind_exposure": 0.15,
    "slope_risk": 0.15,
    "vulnerability_score": 0.10,
    "radiant_heat": 0.10,
    "other": 0.05,
}

# Ground truth matching
MATCH_RADIUS_M = 50  # max distance for matching predictions to ground truth

# Rothermel fuel model parameters (Anderson 13)
# Format: {model_id: (R0_m_per_min, description)}
FUEL_MODELS = {
    1: (1.5, "Short grass, 1 ft"),
    2: (1.8, "Timber grass/understory"),
    3: (5.0, "Tall grass, 2.5 ft"),
    4: (6.0, "Chaparral, 6 ft"),
    5: (1.0, "Brush, 2 ft"),
    6: (2.0, "Dormant brush/hardwood slash"),
    7: (1.5, "Southern rough"),
    8: (0.3, "Closed timber litter"),
    9: (1.2, "Hardwood litter"),
    10: (2.5, "Timber/litter/understory"),
    11: (1.0, "Light logging slash"),
    12: (3.5, "Medium logging slash"),
    13: (5.5, "Heavy logging slash"),
}
