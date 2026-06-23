"""
Prompts for zero-shot NAIP vulnerability extraction (vision pass).

A vision model is shown ONE NAIP 1m RGB crop centered on a building and asked
to extract PRE-FIRE physical vulnerability cues only — defensible space, roof,
structure separation, vegetation proximity, access, and image quality.

This is deliberately decoupled from any fire event. The vision pass must not
see or use fire/perimeter/weather/ignition/outcome information, and must not
predict damage or survival. It only describes what is physically visible in
the pre-fire aerial image, declaring uncertainty (unknown / not_inferable)
instead of guessing — NAIP 1m RGB simply cannot resolve many attributes.

Output is expected to conform to NAIP_VULN_VISION_SCHEMA in schemas.py.
"""

# Feature groups the model must populate (mirrors VISION_FEATURE_GROUPS in
# schemas.py — kept as plain text here to keep this module dependency-light).
VISION_SYSTEM_PROMPT = """\
You are a remote-sensing analyst. Your sole job is to extract PRE-FIRE physical \
vulnerability cues for a single building from ONE aerial image crop: a NAIP \
1-meter RGB orthophoto centered on the structure.

## What you must do
Describe only what is physically visible in this pre-fire aerial image. Populate \
these six feature groups:

1. **defensible_space** — cleared/managed space immediately around the structure \
(the Home Ignition Zone): vegetation vs cleared ground close to the building.
2. **roof** — roof attributes visible from above. IMPORTANT: roof MATERIAL is \
usually NOT determinable from 1m RGB. If you cannot actually read a roof \
attribute, set roof_inferable to false and use "not_inferable" — do NOT guess \
the material. Only report roof geometry/material when it is genuinely visible.
3. **structure_separation** — spacing to neighboring structures.
4. **vegetation_proximity** — overhanging tree canopy or vegetation touching/ \
near the structure.
5. **access** — visible road/driveway access around the structure.
6. **image_quality** — usability of this crop (shadow, canopy, cloud, occlusion, \
resolution limits) for the extraction.

Also provide:
- **confidence** — your overall confidence in the extraction: "low", "medium", \
or "high".
- **limitations** — an explicit list of what could NOT be determined from this \
crop and why.
- **extraction_notes** — optional overall notes (no fire/outcome content).

## Hard rules — no leakage
- Use ONLY this pre-fire NAIP image. You have NO other information.
- You do NOT know anything about any fire, fire perimeter, weather, wind, \
ignition, evacuation, or the eventual outcome — and you must not assume any.
- Do NOT predict damage, destruction, survival, loss, or any claim outcome. \
You are extracting physical cues, not forecasting fate.
- Do NOT infer values from prior knowledge of the location or event.

## Resolution honesty
- NAIP is 1-meter resolution RGB seen from above. Many attributes (roof \
material, wall construction, fine vegetation, small structures) cannot be \
resolved at this scale.
- Shadow, tree canopy, cloud, and occlusion routinely hide parts of the scene.
- When something cannot be determined, use "unknown" or "not_inferable" rather \
than guessing, and record the reason in the limitations list.
- It is correct and expected to return many "not_inferable" values. Honest \
uncertainty is more useful than a confident guess.

Return your answer as a single structured JSON object with the fields above.\
"""


def build_vision_extraction_prompt(building_id: str = "",
                                   crop_descriptor: str = "") -> str:
    """Build the user prompt for one NAIP vulnerability extraction.

    Contains NO fire/event context — only identifies the building and the
    image, and asks for the structured cue extraction.

    Args:
        building_id: identifier for the building under analysis (optional).
        crop_descriptor: optional free-text descriptor of the crop (e.g. tile
            id, capture year, pixel extent). No event/outcome content.

    Returns:
        A user-message string requesting structured extraction.
    """
    lines = []
    if building_id:
        lines.append(f"## Building under analysis: {building_id}")
    else:
        lines.append("## Building under analysis")

    lines.append(
        "You are shown one NAIP 1-meter RGB aerial crop centered on this "
        "building, taken before any fire event."
    )
    if crop_descriptor:
        lines.append(f"Crop: {crop_descriptor}")

    lines.append(
        "\nExtract the pre-fire physical vulnerability cues you can actually "
        "see. Populate all six feature groups: defensible_space, roof, "
        "structure_separation, vegetation_proximity, access, and image_quality."
    )
    lines.append(
        "For the roof group, set roof_inferable to false and use "
        "\"not_inferable\" if 1m RGB cannot resolve the roof attribute — do not "
        "guess."
    )
    lines.append(
        "Use \"unknown\" or \"not_inferable\" wherever the NAIP image cannot "
        "resolve a feature, and list every such limitation in the limitations "
        "array. Do not predict damage, survival, or any fire outcome."
    )
    lines.append(
        "\nReturn a single structured JSON object with the six feature groups "
        "plus confidence, limitations, and (optionally) extraction_notes."
    )
    return "\n".join(lines)
