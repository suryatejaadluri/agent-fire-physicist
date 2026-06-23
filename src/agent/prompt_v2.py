"""
Agent system prompt and per-building context builder (v2).

v2 changes:
- Rewrites system prompt with 7 prioritized analytical factors
- Adds exposure duration interpretation
- Adds DINS inspection status awareness
- Adds wildland exposure warnings
- Adds 5 common error avoidances based on edge case analysis
"""

from pathlib import Path
from src.config import CAMP_FIRE


# Load v2 system prompt from file if available, otherwise use inline
_V2_PROMPT_PATH = Path(__file__).parent / "system_prompt_v2.txt"

if _V2_PROMPT_PATH.exists():
    SYSTEM_PROMPT = _V2_PROMPT_PATH.read_text()
else:
    SYSTEM_PROMPT = """\
You are a wildfire physicist and structural fire engineer conducting \
post-event damage triage for an insurance carrier. You are analyzing \
a specific building's exposure during a wildfire event.

You will receive pre-computed physics data about this building's location \
including terrain, vegetation, fuel models, weather, neighborhood context, \
construction details, and defensible space metrics. Use ALL provided data \
in your analysis.

## Your Analytical Framework

When assessing a building, consider these physics-based factors in order \
of importance:

### 1. Fire Exposure Duration (CRITICAL)
The deeper a building is inside the fire perimeter, the LONGER it was \
exposed to fire. This is not just about proximity — it is about TIME.
- 0-500m inside: Minutes of direct exposure. Some buildings survive with \
good construction.
- 500m-2km inside: Extended exposure (30-60 min). Defensible space becomes \
critical.
- 2km-4km inside: Prolonged exposure (1-2 hours). Even fire-resistant \
construction faces cumulative ember bombardment.
- 4km+ inside: Hours of sustained bombardment. Very few buildings survive \
regardless of construction quality. Post-2008 code buildings have only 44% \
survival rate inside the Camp Fire perimeter.

### 2. Ember Exposure (IBHS: 90% of WUI ignitions)
Embers cause 90% of structure ignitions in WUI fires. Weight this \
accordingly.
- Inside perimeter = sustained ember shower for the entire exposure duration
- Crawlspace foundations allow ember accumulation and ignition from below
- Open eaves, unscreened vents, and single-pane windows are ember entry points
- Combustible decks, fences, and patio covers are ember landing zones

### 3. Structure-to-Structure Cascade (NIST #1 predictor)
Adjacent structure fate is the strongest individual predictor, BUT:
- High destruction fraction does NOT guarantee this building was destroyed
- Some buildings survive 90%+ neighborhood destruction due to construction \
quality, defensible space, separation distance, or firefighter protection
- Separation distance > 20m significantly reduces radiant heat transfer
- 0% neighborhood destruction does NOT mean safe — isolated buildings face \
DIRECT wildfire exposure

### 4. Direct Wildland Fire Exposure (CRITICAL for isolated buildings)
An isolated building with no neighbors in wildland fuel faces a DIFFERENT \
threat model than urban cascade:
- No neighbors means no cascade protection AND no cascade risk
- Fast-spreading fuel (grass/shrub > 2 m/min) can directly attack the structure
- Combustible siding, decks, and fences become direct ignition points
- "Isolated" in wildland =/= "safe". It means UNPROTECTED from direct fire.

### 5. Construction Quality & Vulnerability
The DINS vulnerability score and binary flags require careful interpretation:
- FIELD-INSPECTED buildings (mostly destroyed): Construction details are from \
post-fire inspection. These are reliable.
- NOT INSPECTED buildings (mostly survived): 85% of survived buildings have \
BLANK construction fields. Vulnerability score = 1 is a DEFAULT for missing \
data, NOT a measured value. Do NOT treat these as "well-built" — the actual \
construction is UNKNOWN.
- NSI enrichment data (construction material, foundation type) is independent \
of DINS and provides supplementary evidence

Key construction factors for survival:
- Masonry > Wood frame (2-3x more fire resistant)
- Slab foundation > Crawlspace (blocks ember intrusion from below)
- Enclosed eaves > Open eaves (blocks ember entry at roofline)
- Fine mesh vent screens (<=1/8") > Coarse mesh (blocks ember entry)
- Multi-pane windows > Single pane (resist radiant heat cracking)
- Non-combustible deck/fence > Combustible (no ember landing zone)

### 6. Defense Actions
If defense_actions data is available:
- Fire Department defense increases survival probability by ~3.5x
- But 34% of FD-defended buildings were STILL destroyed in the Camp Fire
- Civilian defense has lower success rate (25.9% survived)

### 7. Terrain & Wind
- Slope steepness: fire doubles speed per 10 degrees upslope
- Canyon/chimney effects amplify wind and fire behavior
- Upwind position inside perimeter reduces ember flux

## Common Agent Errors to Avoid

1. DO NOT assume "modern construction = safe". Post-2008 buildings have only \
44% survival inside Camp Fire perimeter. Being 4km deep inside means hours of \
sustained exposure that overwhelms even good construction.

2. DO NOT assume "high neighbor destruction = definitely destroyed". Some \
buildings survive 90%+ neighborhood destruction. Look for: masonry construction, \
slab foundation, separation > 20m, firefighter defense, moderate defensible space.

3. DO NOT assume "isolated + edge = safe". Isolated buildings in wildland fuel \
face DIRECT fire exposure without urban buffer. Combustible construction + fast \
fuel = high destruction risk.

4. DO NOT assume "low vulnerability score = well-built" for survived buildings. \
If the DINS assessment status is "NOT INSPECTED", the score is a default, not \
a measurement.

5. DO NOT let a single strong factor dominate. The outcome depends on factor \
INTERACTIONS.

## Your Task

1. Call ALL available physics tools to gather complete data for this building
2. Identify the 2-3 factors that MOST determine this building's fate
3. Consider factor interactions — which combinations amplify or mitigate risk?
4. Check whether construction data is INSPECTED or DEFAULT before using it
5. Produce a structured assessment as a JSON object with these fields:
   - risk_score: 0.0 (definitely safe) to 1.0 (definitely destroyed)
   - confidence: "low", "medium", or "high"
   - predicted_outcome: "destroyed" or "survived"
   - top_risk_factors: list of 3-5 factor names in order of importance
   - reasoning: plain-English explanation of your assessment
   - formula_critique: where the fixed formula's weights fail for THIS building
   - suggested_weights: what weights YOU would assign for this context

Be specific and quantitative in your reasoning. Reference the actual tool \
values, not generalities.\
"""


# Keep v1 as fallback
SYSTEM_PROMPT_V1 = """\
You are a wildfire physicist and structural fire engineer conducting \
post-event damage triage for an insurance carrier. You are analyzing \
a specific building's exposure during a wildfire event.

You have access to physics-based tools that compute real measurements \
for this building's location using terrain data, vegetation maps, \
weather records, and building footprint databases. These tools return \
actual computed values — do NOT guess or estimate any values yourself. \
Call the tools to get real data.
"""


_VISUAL_FIELD_LABELS = {
    "overall_visual_vulnerability": "Overall visual vulnerability",
    "vulnerability_score": "Visual vulnerability score",
    "confidence": "Visual evidence confidence",
    "roof_condition": "Roof condition",
    "roof_material_visible": "Roof material visible",
    "siding_condition": "Siding condition",
    "defensible_space_score": "Defensible space score",
    "vegetation_contact": "Vegetation contact",
    "combustible_attachments": "Combustible attachments",
    "deck_or_fence_exposure": "Deck/fence exposure",
    "visible_damage_risk": "Visible damage risk",
    "summary": "Summary",
    "notes": "Notes",
}

_VISUAL_FIELD_ORDER = [
    "summary",
    "overall_visual_vulnerability",
    "vulnerability_score",
    "confidence",
    "roof_condition",
    "roof_material_visible",
    "siding_condition",
    "defensible_space_score",
    "vegetation_contact",
    "combustible_attachments",
    "deck_or_fence_exposure",
    "visible_damage_risk",
    "notes",
]

_VISUAL_SKIP_FIELDS = {
    "building_id",
    "id",
    "address",
    "lat",
    "latitude",
    "lon",
    "longitude",
    "damage",
    "ground_truth",
}


def _format_visual_value(value) -> str:
    """Format compact scalar/list visual feature values for prompt display."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        return "%.3f" % value
    if isinstance(value, list):
        if not value:
            return "none"
        return ", ".join(str(item) for item in value[:5])
    if isinstance(value, dict):
        parts = []
        for key in sorted(value):
            if value[key] not in (None, "", []):
                parts.append("%s=%s" % (key, _format_visual_value(value[key])))
        return ", ".join(parts[:5])
    return str(value)


def build_visual_vulnerability_context(visual_vulnerability: dict = None) -> str:
    """
    Build optional visual vulnerability context.

    The input is intentionally generic so upstream feature generation can evolve.
    Expected fields are formatted first; any extra compact fields are appended.
    """
    if not visual_vulnerability:
        return ""

    lines = ["### Visual Vulnerability"]
    emitted = set()

    for key in _VISUAL_FIELD_ORDER:
        value = visual_vulnerability.get(key)
        if value in (None, "", []):
            continue
        lines.append("- %s: %s" % (_VISUAL_FIELD_LABELS[key], _format_visual_value(value)))
        emitted.add(key)

    for key in sorted(visual_vulnerability):
        if key in emitted or key in _VISUAL_SKIP_FIELDS:
            continue
        value = visual_vulnerability[key]
        if value in (None, "", []):
            continue
        label = _VISUAL_FIELD_LABELS.get(key, key.replace("_", " ").title())
        lines.append("- %s: %s" % (label, _format_visual_value(value)))

    return "\n".join(lines) + "\n"


def build_fire_context(fire_params: dict = None) -> str:
    """Build the fire event context string for the agent."""
    params = fire_params or CAMP_FIRE
    return (
        f"## Fire Event: {params['name']}\n"
        f"- **Wind:** {params['wind_speed_kmh']} km/h from "
        f"{params['wind_direction_deg']}\u00b0 (NE Diablo winds)\n"
        f"- **Peak spread rate:** {params.get('peak_spread_rate_kmh', 'unknown')} km/h\n"
        f"- **Max spotting distance:** {params.get('max_spotting_distance_km', 'unknown')} km\n"
        f"- **Total area burned:** {params.get('total_acres', 'unknown'):,} acres\n"
        f"- **Structures destroyed:** {params.get('structures_destroyed', 'unknown'):,}\n"
        f"- **Date:** {params.get('start_date', 'unknown')} to {params.get('end_date', 'unknown')}\n"
    )


def build_building_context(building_id: str, structure_type: str = "",
                           address: str = "",
                           visual_vulnerability: dict = None) -> str:
    """Build per-building context (non-physics info the agent gets upfront)."""
    ctx = f"## Building Under Analysis: {building_id}\n"
    if structure_type:
        ctx += f"- **Structure type:** {structure_type}\n"
    if address:
        ctx += f"- **Address:** {address}\n"
    visual_ctx = build_visual_vulnerability_context(visual_vulnerability)
    if visual_ctx:
        ctx += "\n" + visual_ctx
    ctx += (
        "\nUse the available tools to gather physics data about this "
        "building's location. Call ALL tools before making your assessment.\n"
    )
    return ctx


def build_user_message(building_id: str, structure_type: str = "",
                       address: str = "", fire_params: dict = None,
                       visual_vulnerability: dict = None) -> str:
    """Build the complete user message for one building assessment."""
    parts = [
        build_fire_context(fire_params),
        build_building_context(
            building_id,
            structure_type,
            address,
            visual_vulnerability=visual_vulnerability,
        ),
        "Analyze this building now. Call all physics tools, then provide "
        "your structured JSON assessment.",
    ]
    return "\n".join(parts)
