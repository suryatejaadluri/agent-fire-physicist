"""Schemas for the leak-free v12 agent contract."""

TOOL_OUTPUT_SECTIONS = [
    "exposure",
    "terrain",
    "vegetation_fuel",
    "wind",
    "neighborhood_structure",
    "fuel_connectivity",
]

AGENT_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "damage_probability": {
            "type": "number",
            "minimum": 0.0,
            "maximum": 1.0,
        },
        "predicted_outcome": {
            "type": "string",
            "enum": ["destroyed", "survived"],
        },
        "confidence": {
            "type": "string",
            "enum": ["low", "medium", "high"],
        },
        "reasoning": {"type": "string"},
        "key_factors": {
            "type": "array",
            "items": {"type": "string"},
        },
        "applied_gates": {
            "type": "array",
            "items": {"type": "string"},
        },
        "uncertainty": {"type": "string"},
    },
    "required": [
        "damage_probability",
        "predicted_outcome",
        "confidence",
        "reasoning",
        "key_factors",
        "applied_gates",
        "uncertainty",
    ],
}
