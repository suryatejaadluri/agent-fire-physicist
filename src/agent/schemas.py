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
