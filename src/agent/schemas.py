"""
JSON schemas for agent structured output and tool definitions.

Anthropic tool use format: each tool has name, description, input_schema.
The agent calls tools by name, receives results, then generates structured output.
"""

# -----------------------------------------------------------------------
# Tool input schemas (Anthropic tool calling format)
# -----------------------------------------------------------------------

TOOL_DEFINITIONS = [
    {
        "name": "get_distance_to_perimeter",
        "description": (
            "Get the signed distance from this building to the fire perimeter edge. "
            "Negative = inside perimeter (engulfed area), positive = outside. "
            "This is the single strongest predictor of building fate."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "building_id": {
                    "type": "string",
                    "description": "The building identifier to query.",
                }
            },
            "required": ["building_id"],
        },
    },
    {
        "name": "get_terrain_features",
        "description": (
            "Get terrain features at the building location: slope steepness, "
            "aspect (direction the slope faces), terrain classification, and "
            "wind acceleration factor. Steep upslope terrain aligned with wind "
            "dramatically accelerates fire spread."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "building_id": {
                    "type": "string",
                    "description": "The building identifier to query.",
                }
            },
            "required": ["building_id"],
        },
    },
    {
        "name": "get_canopy_cover",
        "description": (
            "Get the tree canopy cover percentage at the building location. "
            "High canopy (>60%) increases ember interception, crown fire risk, "
            "and radiant heat exposure. IBHS research: 60-90% of WUI ignitions "
            "come from embers landing in vegetative fuels near structures."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "building_id": {
                    "type": "string",
                    "description": "The building identifier to query.",
                }
            },
            "required": ["building_id"],
        },
    },
    {
        "name": "get_vegetation_dryness",
        "description": (
            "Get pre-fire NDVI (vegetation greenness) and computed dryness score. "
            "Low NDVI + high dryness = vegetation is dry fuel ready to ignite. "
            "Camp Fire occurred during extreme drought conditions."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "building_id": {
                    "type": "string",
                    "description": "The building identifier to query.",
                }
            },
            "required": ["building_id"],
        },
    },
    {
        "name": "get_ember_exposure",
        "description": (
            "Get zone-based ember transport probability at the building. "
            "Uses plateau model (not smooth exponential decay) reflecting "
            "observed ember shower behavior — highly intermittent bursts. "
            "Wind speed shifts zone boundaries; downwind extends reach 1.5x. "
            "CRITICAL: embers cause 90% of WUI structure ignitions."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "building_id": {
                    "type": "string",
                    "description": "The building identifier to query.",
                }
            },
            "required": ["building_id"],
        },
    },
    {
        "name": "get_wind_exposure",
        "description": (
            "Get wind exposure score for the building. Measures alignment "
            "between the building's position relative to the nearest fire "
            "perimeter point and the prevailing wind direction. "
            "Camp Fire: NE Diablo winds at 80 km/h (50 mph)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "building_id": {
                    "type": "string",
                    "description": "The building identifier to query.",
                }
            },
            "required": ["building_id"],
        },
    },
    {
        "name": "get_neighborhood",
        "description": (
            "Get structure density and spacing features around the building. "
            "Based on Jack Cohen's Home Ignition Zone framework: "
            "0-10m = radiant heat ignition zone (structures <10m apart ignite "
            "each other at ~43.5 kW/m^2), 10-30m = embers + radiant heat, "
            "30-100m = ember shower zone. NIST found adjacent structure fate "
            "was the #1 predictor of individual structure survival."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "building_id": {
                    "type": "string",
                    "description": "The building identifier to query.",
                }
            },
            "required": ["building_id"],
        },
    },
    {
        "name": "get_cascade_potential",
        "description": (
            "Get the cascade ignition potential — probability that neighboring "
            "structures can ignite this building via radiant heat from structure "
            "fires. Combines count of neighbors within 10m (exceed 12.5 kW/m^2 "
            "ignition threshold) with building spacing score."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "building_id": {
                    "type": "string",
                    "description": "The building identifier to query.",
                }
            },
            "required": ["building_id"],
        },
    },
    {
        "name": "get_fire_zone",
        "description": (
            "Classify the building into a fire exposure zone: "
            "Zone 1 = Direct Flame (inside perimeter), "
            "Zone 2 = Ember Assault (0-500m downwind), "
            "Zone 3 = Radiant Heat (0-100m any direction), "
            "Zone 4 = Long-Range Spotting (0-6km downwind), "
            "Zone 5 = Minimal Exposure."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "building_id": {
                    "type": "string",
                    "description": "The building identifier to query.",
                }
            },
            "required": ["building_id"],
        },
    },
    {
        "name": "get_fixed_formula_score",
        "description": (
            "Get the existing fixed formula's score and weight breakdown "
            "for this building. Use this to understand exactly how the "
            "current system scored it and identify where the fixed weights "
            "may be inappropriate for this building's context."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "building_id": {
                    "type": "string",
                    "description": "The building identifier to query.",
                }
            },
            "required": ["building_id"],
        },
    },
    {
        "name": "get_naip_image",
        "description": (
            "Check availability of the building's pre-fire NAIP 1m RGB aerial "
            "crop and return text metadata (media type, byte size, path) for "
            "the default 100m window. Returns text only — the image bytes are "
            "supplied to the vision pass separately. Use this to confirm an "
            "aerial crop exists before relying on visual vulnerability cues."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "building_id": {
                    "type": "string",
                    "description": "The building identifier to query.",
                }
            },
            "required": ["building_id"],
        },
    },
]


# -----------------------------------------------------------------------
# Agent output schema (for structured response parsing)
# -----------------------------------------------------------------------

AGENT_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "risk_score": {
            "type": "number",
            "description": "Agent's assessed risk score 0.0 (safe) to 1.0 (destroyed).",
            "minimum": 0.0,
            "maximum": 1.0,
        },
        "confidence": {
            "type": "string",
            "enum": ["low", "medium", "high"],
            "description": "Agent's confidence in the assessment.",
        },
        "predicted_outcome": {
            "type": "string",
            "enum": ["destroyed", "survived"],
            "description": "Binary prediction: was this building destroyed?",
        },
        "top_risk_factors": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Top 3 risk factors in order of importance for this specific building.",
            "maxItems": 5,
        },
        "reasoning": {
            "type": "string",
            "description": (
                "Plain-English reasoning about this building's fire exposure. "
                "Include factor interactions and local context."
            ),
        },
        "formula_critique": {
            "type": "string",
            "description": (
                "Analysis of whether the fixed formula's weights are appropriate "
                "for this building. Identify which weights are over- or under-weighted."
            ),
        },
        "suggested_weights": {
            "type": "object",
            "description": (
                "What weights the agent would assign for this building's context. "
                "Keys are factor names, values are weights summing to 1.0."
            ),
        },
    },
    "required": [
        "risk_score",
        "confidence",
        "predicted_outcome",
        "top_risk_factors",
        "reasoning",
        "formula_critique",
        "suggested_weights",
    ],
}


# -----------------------------------------------------------------------
# NAIP zero-shot vulnerability extraction schema (vision pass)
# -----------------------------------------------------------------------
#
# Output contract for a single NAIP 1m RGB crop analyzed zero-shot by a
# vision model. This describes PRE-FIRE physical vulnerability CUES only —
# it is NOT a damage/survival prediction and must never reference fire,
# perimeter, weather, or outcome. Many features are simply not inferable
# from 1m aerial RGB; the schema makes "unknown" / "not_inferable" first
# class so the model declares uncertainty instead of guessing.
#
# Style mirrors AGENT_OUTPUT_SCHEMA above: a stdlib JSON-schema-style dict
# (type/properties/required) with the same confidence enum.

# Reused enum values.
_VISION_CONFIDENCE_ENUM = ["low", "medium", "high"]
# Shared categorical for cues that frequently can't be read at 1m.
_VISION_LEVEL_ENUM = ["low", "moderate", "high", "unknown", "not_inferable"]

# The six feature-group keys + the scalar fields, listed once for reuse by
# both the schema and validate_vision_output.
VISION_FEATURE_GROUPS = [
    "defensible_space",
    "roof",
    "structure_separation",
    "vegetation_proximity",
    "access",
    "image_quality",
]

NAIP_VULN_VISION_SCHEMA = {
    "type": "object",
    "description": (
        "Zero-shot extraction of pre-fire physical vulnerability cues from a "
        "single NAIP 1m RGB crop. Cues only — never a damage or survival "
        "prediction. Prefer 'unknown'/'not_inferable' over guessing."
    ),
    "properties": {
        "defensible_space": {
            "type": "object",
            "description": (
                "Cleared/managed space immediately around the structure "
                "(Home Ignition Zone). Read vegetation vs cleared ground."
            ),
            "properties": {
                "rating": {
                    "type": "string",
                    "enum": _VISION_LEVEL_ENUM,
                    "description": (
                        "Quality of defensible space: 'high' = well cleared, "
                        "'low' = vegetation abuts structure."
                    ),
                },
                "vegetation_within_5m": {
                    "type": "string",
                    "enum": ["none", "sparse", "dense", "unknown", "not_inferable"],
                    "description": "Apparent vegetation density within ~5m of the structure.",
                },
                "notes": {"type": "string", "description": "Free-text observation."},
            },
            "required": ["rating"],
        },
        "roof": {
            "type": "object",
            "description": (
                "Roof characteristics visible from above. Roof MATERIAL is "
                "frequently not determinable from 1m RGB — say so explicitly."
            ),
            "properties": {
                "roof_inferable": {
                    "type": "boolean",
                    "description": (
                        "True only if meaningful roof attributes can actually "
                        "be read from this crop. If False, set fields to "
                        "'not_inferable'."
                    ),
                },
                "material": {
                    "type": "string",
                    "enum": [
                        "metal",
                        "tile",
                        "asphalt_shingle",
                        "other",
                        "unknown",
                        "not_inferable",
                    ],
                    "description": (
                        "Apparent roof material. Use 'not_inferable' when 1m "
                        "RGB cannot distinguish material (the common case)."
                    ),
                },
                "complexity": {
                    "type": "string",
                    "enum": ["simple", "complex", "unknown", "not_inferable"],
                    "description": (
                        "Roof geometry complexity (valleys/dormers trap embers)."
                    ),
                },
                "notes": {"type": "string", "description": "Free-text observation."},
            },
            "required": ["roof_inferable"],
        },
        "structure_separation": {
            "type": "object",
            "description": (
                "Spacing to neighboring structures — structure-to-structure "
                "ignition is a dominant WUI loss mechanism."
            ),
            "properties": {
                "rating": {
                    "type": "string",
                    "enum": _VISION_LEVEL_ENUM,
                    "description": (
                        "Separation quality: 'high' = well separated, "
                        "'low' = closely packed neighbors."
                    ),
                },
                "nearest_structure_m": {
                    "type": ["number", "null"],
                    "description": (
                        "Approximate distance to nearest neighboring structure "
                        "in meters, or null if not inferable."
                    ),
                },
                "notes": {"type": "string", "description": "Free-text observation."},
            },
            "required": ["rating"],
        },
        "vegetation_proximity": {
            "type": "object",
            "description": "Overhanging canopy / nearby vegetation around the structure.",
            "properties": {
                "rating": {
                    "type": "string",
                    "enum": _VISION_LEVEL_ENUM,
                    "description": (
                        "Vegetation proximity hazard: 'high' = canopy overhangs "
                        "or abuts the structure."
                    ),
                },
                "overhanging_canopy": {
                    "type": "string",
                    "enum": ["yes", "no", "unknown", "not_inferable"],
                    "description": "Whether tree canopy appears to overhang the roof.",
                },
                "notes": {"type": "string", "description": "Free-text observation."},
            },
            "required": ["rating"],
        },
        "access": {
            "type": "object",
            "description": (
                "Apparent road access / driveway around the structure "
                "(narrow or absent access hampers defense)."
            ),
            "properties": {
                "rating": {
                    "type": "string",
                    "enum": _VISION_LEVEL_ENUM,
                    "description": "Access quality from visible roads/driveways.",
                },
                "notes": {"type": "string", "description": "Free-text observation."},
            },
            "required": ["rating"],
        },
        "image_quality": {
            "type": "object",
            "description": (
                "Quality/usability of this NAIP crop for extraction "
                "(shadow, occlusion, cloud, resolution limits)."
            ),
            "properties": {
                "rating": {
                    "type": "string",
                    "enum": ["good", "fair", "poor", "unusable"],
                    "description": "Overall usability of the crop for extraction.",
                },
                "occlusion": {
                    "type": "string",
                    "enum": ["none", "shadow", "canopy", "cloud", "other", "unknown"],
                    "description": "Dominant occlusion limiting what is visible.",
                },
                "notes": {"type": "string", "description": "Free-text observation."},
            },
            "required": ["rating"],
        },
        "confidence": {
            "type": "string",
            "enum": _VISION_CONFIDENCE_ENUM,
            "description": "Overall confidence in this extraction.",
        },
        "limitations": {
            "type": "array",
            "items": {"type": "string"},
            "description": (
                "What could NOT be determined from this crop and why "
                "(resolution, shadow, canopy, occlusion). Required — may be "
                "empty only if genuinely nothing was limiting."
            ),
        },
        "extraction_notes": {
            "type": "string",
            "description": (
                "Optional overall free-text notes about the extraction. "
                "No fire/outcome content."
            ),
        },
    },
    "required": VISION_FEATURE_GROUPS + ["confidence", "limitations"],
}


def validate_vision_output(obj) -> list:
    """Validate a NAIP vision-extraction output dict against the contract.

    Dependency-free (stdlib only). Returns a list of human-readable error
    strings; an empty list means the object is valid. Designed to be lenient
    about extra keys but strict about required structure, the confidence enum,
    the limitations list, and nested feature-group object types.
    """
    errors = []

    # Top-level must be a dict — bail early if not, nothing else makes sense.
    if not isinstance(obj, dict):
        return [f"output must be a dict, got {type(obj).__name__}"]

    required = NAIP_VULN_VISION_SCHEMA["required"]
    for key in required:
        if key not in obj:
            errors.append(f"missing required key: {key}")

    # confidence enum.
    if "confidence" in obj and obj["confidence"] not in _VISION_CONFIDENCE_ENUM:
        errors.append(
            "confidence must be one of "
            f"{_VISION_CONFIDENCE_ENUM}, got {obj['confidence']!r}"
        )

    # limitations must be a list (of strings).
    if "limitations" in obj:
        if not isinstance(obj["limitations"], list):
            errors.append(
                f"limitations must be a list, got {type(obj['limitations']).__name__}"
            )
        else:
            for i, item in enumerate(obj["limitations"]):
                if not isinstance(item, str):
                    errors.append(f"limitations[{i}] must be a string")

    # Each feature group, when present, must be a nested object (dict).
    for key in VISION_FEATURE_GROUPS:
        if key in obj and not isinstance(obj[key], dict):
            errors.append(
                f"feature group {key!r} must be an object, "
                f"got {type(obj[key]).__name__}"
            )
        elif key in obj:
            group_schema = NAIP_VULN_VISION_SCHEMA["properties"][key]
            group_obj = obj[key]
            for nested_key in group_schema.get("required", []):
                if nested_key not in group_obj:
                    errors.append(f"missing required key: {key}.{nested_key}")
            _validate_known_properties(
                group_obj,
                group_schema.get("properties", {}),
                key,
                errors,
            )

    # extraction_notes, when present, must be a string.
    if "extraction_notes" in obj and not isinstance(obj["extraction_notes"], str):
        errors.append(
            "extraction_notes must be a string, "
            f"got {type(obj['extraction_notes']).__name__}"
        )

    return errors


def _validate_known_properties(obj, properties, prefix, errors):
    """Validate simple nested schema properties used by the NAIP contract."""
    for key, value in obj.items():
        if key not in properties:
            continue
        schema = properties[key]
        allowed = schema.get("enum")
        if allowed is not None and value not in allowed:
            errors.append(f"{prefix}.{key} must be one of {allowed}, got {value!r}")
        expected_type = schema.get("type")
        if expected_type is not None and not _matches_json_type(value, expected_type):
            errors.append(
                f"{prefix}.{key} must be {_type_name(expected_type)}, "
                f"got {type(value).__name__}"
            )


def _matches_json_type(value, expected_type):
    if isinstance(expected_type, list):
        return any(_matches_json_type(value, item) for item in expected_type)
    if expected_type == "string":
        return isinstance(value, str)
    if expected_type == "boolean":
        return isinstance(value, bool)
    if expected_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected_type == "null":
        return value is None
    if expected_type == "object":
        return isinstance(value, dict)
    if expected_type == "array":
        return isinstance(value, list)
    return True


def _type_name(expected_type):
    if isinstance(expected_type, list):
        return " or ".join(str(t) for t in expected_type)
    return str(expected_type)
