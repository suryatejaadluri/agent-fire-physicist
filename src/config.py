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
        "min_lat": 39.59,
        "max_lat": 39.90,
        "min_lon": -121.78,
        "max_lon": -121.35,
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

# Heat of combustion for wildland fuels (kJ/kg)
HEAT_OF_COMBUSTION = 18000

# Fuel load consumed per m² by Anderson fuel model
FUEL_LOADS_KG_M2 = {
    1: 0.17,   # Short grass
    2: 0.45,   # Timber grass
    3: 0.68,   # Tall grass
    4: 1.12,   # Chaparral
    5: 0.56,   # Brush
    6: 0.34,   # Dormant brush
    7: 0.52,   # Southern rough
    8: 0.34,   # Compact timber litter
    9: 0.16,   # Hardwood litter (Paradise default)
    10: 0.68,  # Timber
    11: 0.34,  # Light logging slash
    12: 0.90,  # Medium logging slash
    13: 1.58,  # Heavy logging slash
}

# --------------------------------------------------------------------------- #
# Scott & Burgan 40 Fuel Model Mappings (LANDFIRE FBFM40, codes 91-204)
# References:
#   Scott & Burgan (2005) "Standard Fire Behavior Fuel Models"
#   USDA Gen. Tech. Rep. RMRS-GTR-153
# --------------------------------------------------------------------------- #

# Fuel load (kg/m²) for each SB40 code
SB40_TO_FUEL_LOAD = {
    # Non-burnable
    91: 0.05,   # NB1 - Urban/Developed
    92: 0.0,    # NB2 - Snow/Ice
    93: 0.22,   # NB3 - Agriculture
    98: 0.0,    # NB8 - Water
    99: 0.0,    # NB9 - Barren
    # GR - Grass
    101: 0.10,  # GR1 - Short, sparse dry climate grass
    102: 0.22,  # GR2 - Low load, dry climate grass
    103: 0.34,  # GR3 - Low load, very coarse, humid climate grass
    104: 0.45,  # GR4 - Moderate load, dry climate grass
    105: 0.56,  # GR5 - Low load, humid climate grass
    106: 0.67,  # GR6 - Moderate load, humid climate grass
    107: 0.90,  # GR7 - High load, dry climate grass
    108: 1.12,  # GR8 - High load, very coarse, humid climate grass
    109: 1.35,  # GR9 - Very high load, humid climate grass
    # GS - Grass-Shrub
    121: 0.28,  # GS1 - Low load, dry climate grass-shrub
    122: 0.45,  # GS2 - Moderate load, dry climate grass-shrub
    123: 0.56,  # GS3 - Moderate load, humid climate grass-shrub
    124: 0.67,  # GS4 - High load, humid climate grass-shrub
    # SH - Shrub
    141: 0.17,  # SH1 - Low load, dry climate shrub
    142: 0.62,  # SH2 - Moderate load, dry climate shrub
    143: 0.45,  # SH3 - Moderate load, humid climate shrub
    144: 0.78,  # SH4 - Low load, humid climate timber-shrub
    145: 1.46,  # SH5 - High load, dry climate shrub
    146: 1.12,  # SH6 - Low load, humid climate shrub
    147: 1.58,  # SH7 - Very high load, dry climate shrub
    148: 1.80,  # SH8 - High load, humid climate shrub
    149: 2.25,  # SH9 - Very high load, humid climate shrub
    # TU - Timber-Understory
    161: 0.45,  # TU1 - Low load, dry climate timber-grass-shrub
    162: 0.56,  # TU2 - Moderate load, humid climate timber-shrub
    163: 0.68,  # TU3 - Moderate load, humid climate timber-grass-shrub
    164: 1.01,  # TU4 - Dwarf conifer understory
    165: 1.12,  # TU5 - Very high load, dry climate timber-shrub
    # TL - Timber Litter
    181: 0.23,  # TL1 - Low load, compact conifer litter
    182: 0.34,  # TL2 - Low load, broadleaf litter
    183: 0.34,  # TL3 - Moderate load, conifer litter
    184: 0.45,  # TL4 - Small downed logs
    185: 0.56,  # TL5 - High load, conifer litter
    186: 0.90,  # TL6 - Moderate load, broadleaf litter
    187: 0.56,  # TL7 - Large downed logs
    188: 1.12,  # TL8 - Long-needle litter
    189: 1.35,  # TL9 - Very high load, broadleaf litter
    # SB - Slash-Blowdown
    201: 0.68,  # SB1 - Low load, activity fuel
    202: 1.35,  # SB2 - Moderate load, activity fuel or low blowdown
    203: 1.80,  # SB3 - High load, activity fuel or moderate blowdown
    204: 2.25,  # SB4 - High load, blowdown
}

# Base spread rate (m/min) for each SB40 code
# Derived from Scott & Burgan (2005) benchmark spread rates under
# reference conditions (6.4 km/h midflame wind, 0% slope, low-to-moderate MC)
SB40_TO_SPREAD_RATE = {
    # Non-burnable
    91: 0.1,    # NB1 - Urban/Developed
    92: 0.0,    # NB2 - Snow/Ice
    93: 0.5,    # NB3 - Agriculture
    98: 0.0,    # NB8 - Water
    99: 0.0,    # NB9 - Barren
    # GR - Grass (fast spreading)
    101: 2.0,   # GR1
    102: 3.0,   # GR2
    103: 3.5,   # GR3
    104: 4.5,   # GR4
    105: 5.0,   # GR5
    106: 6.0,   # GR6
    107: 7.0,   # GR7
    108: 8.0,   # GR8
    109: 9.0,   # GR9
    # GS - Grass-Shrub
    121: 2.5,   # GS1
    122: 3.5,   # GS2
    123: 4.0,   # GS3
    124: 5.0,   # GS4
    # SH - Shrub
    141: 1.0,   # SH1
    142: 2.0,   # SH2
    143: 1.5,   # SH3
    144: 2.5,   # SH4
    145: 3.5,   # SH5
    146: 2.0,   # SH6
    147: 4.0,   # SH7
    148: 3.0,   # SH8
    149: 4.5,   # SH9
    # TU - Timber-Understory
    161: 1.5,   # TU1
    162: 1.8,   # TU2
    163: 2.0,   # TU3
    164: 2.5,   # TU4
    165: 3.0,   # TU5
    # TL - Timber Litter (slow spreading)
    181: 0.3,   # TL1
    182: 0.5,   # TL2
    183: 0.5,   # TL3
    184: 0.6,   # TL4
    185: 0.8,   # TL5
    186: 1.0,   # TL6
    187: 0.7,   # TL7
    188: 1.2,   # TL8
    189: 1.5,   # TL9
    # SB - Slash-Blowdown
    201: 1.5,   # SB1
    202: 2.5,   # SB2
    203: 3.5,   # SB3
    204: 4.0,   # SB4
}

# Merge SB40 codes into FUEL_MODELS and FUEL_LOADS_KG_M2 so all lookups
# (e.g. `if fm in FUEL_MODELS`) work for both Anderson 13 and SB40 codes.
for _code, _load in SB40_TO_FUEL_LOAD.items():
    FUEL_LOADS_KG_M2[_code] = _load

for _code, _rate in SB40_TO_SPREAD_RATE.items():
    _desc = {
        91: "NB1 Urban/Developed", 92: "NB2 Snow/Ice", 93: "NB3 Agriculture",
        98: "NB8 Water", 99: "NB9 Barren",
        101: "GR1 Short sparse grass", 102: "GR2 Low load grass",
        103: "GR3 Low load coarse grass", 104: "GR4 Moderate load grass",
        105: "GR5 Low load humid grass", 106: "GR6 Moderate load humid grass",
        107: "GR7 High load grass", 108: "GR8 High load coarse grass",
        109: "GR9 Very high load grass",
        121: "GS1 Low load grass-shrub", 122: "GS2 Moderate load grass-shrub",
        123: "GS3 Moderate load humid grass-shrub", 124: "GS4 High load grass-shrub",
        141: "SH1 Low load shrub", 142: "SH2 Moderate load shrub",
        143: "SH3 Moderate load humid shrub", 144: "SH4 Low load timber-shrub",
        145: "SH5 High load shrub", 146: "SH6 Low load humid shrub",
        147: "SH7 Very high load shrub", 148: "SH8 High load humid shrub",
        149: "SH9 Very high load humid shrub",
        161: "TU1 Low load timber-grass-shrub", 162: "TU2 Moderate load timber-shrub",
        163: "TU3 Moderate load timber-grass-shrub", 164: "TU4 Dwarf conifer understory",
        165: "TU5 Very high load timber-shrub",
        181: "TL1 Low load conifer litter", 182: "TL2 Low load broadleaf litter",
        183: "TL3 Moderate load conifer litter", 184: "TL4 Small downed logs",
        185: "TL5 High load conifer litter", 186: "TL6 Moderate load broadleaf litter",
        187: "TL7 Large downed logs", 188: "TL8 Long-needle litter",
        189: "TL9 Very high load broadleaf litter",
        201: "SB1 Low load activity fuel", 202: "SB2 Moderate load activity fuel",
        203: "SB3 High load activity fuel", 204: "SB4 High load blowdown",
    }.get(_code, f"SB40 code {_code}")
    FUEL_MODELS[_code] = (_rate, _desc)

# Vegetation data paths
VEGETATION_PATHS = {
    "fbfm40": "data/external/landfire/fbfm40.tif",
    "canopy_cover": "data/external/nlcd/tree_canopy_cover.tif",
    "ndvi": "data/external/ndvi/camp_fire_ndvi_pre.tif",
}
