"""
Vision runner: zero-shot NAIP vulnerability extraction for one building.

This is the ONLY model-specific piece of the vision pass. It calls a vision
model on a single pre-fire NAIP crop and returns structured cues validated
against NAIP_VULN_VISION_SCHEMA. The prompt (vision_prompt), schema/validation
(schemas) and crop loading (naip_loader) are model-agnostic and reused as-is.

It deliberately shells out to ``openclaw infer image describe`` rather than
importing a vendor SDK: that routes the call through the OpenAI ChatGPT
*subscription* (no API key, no metered billing), which is the only vision auth
available on this machine. Default model: openai/gpt-5.4.

Envelope returned by the CLI (``--json``):
    {"ok": true, "outputs": [{"text": "<model reply>", ...}], ...}
The model reply (outputs[0].text) is the JSON extraction we validate.
"""

import json
import logging
import subprocess

from src.agent.naip_loader import DEFAULT_SIZE_M, crop_path, image_exists
from src.agent.schemas import VISION_FEATURE_GROUPS, validate_vision_output
from src.agent.vision_prompt import (
    VISION_SYSTEM_PROMPT,
    build_vision_extraction_prompt,
)

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "openai/gpt-5.4"
DEFAULT_TIMEOUT_MS = 120_000

_JSON_ONLY = (
    "\n\nIMPORTANT: Return ONLY a single valid JSON object with the required "
    "fields and nested key names shown below. No prose, no explanation, no "
    "markdown code fences.\n"
    '{"defensible_space":{"rating":"unknown","vegetation_within_5m":"unknown",'
    '"notes":""},"roof":{"roof_inferable":false,"material":"not_inferable",'
    '"complexity":"unknown","notes":""},"structure_separation":{'
    '"rating":"unknown","nearest_structure_m":null,"notes":""},'
    '"vegetation_proximity":{"rating":"unknown","overhanging_canopy":"unknown",'
    '"notes":""},"access":{"rating":"unknown","notes":""},'
    '"image_quality":{"rating":"fair","occlusion":"unknown","notes":""},'
    '"confidence":"medium","limitations":[],"extraction_notes":""}'
)


def _build_prompt(building_id, crop_descriptor="", retry=False):
    """Concatenate system + per-building user prompt (CLI takes one --prompt)."""
    user = build_vision_extraction_prompt(
        building_id=building_id, crop_descriptor=crop_descriptor
    )
    prompt = f"{VISION_SYSTEM_PROMPT}\n\n{user}{_JSON_ONLY}"
    if retry:
        prompt += (
            "\n\nYour previous reply could not be parsed as the required JSON "
            "object. Reply again with ONLY the JSON object."
        )
    return prompt


def _strip_fences(text):
    """Drop ```json ... ``` fences if the model wrapped its JSON."""
    t = (text or "").strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[-1] if "\n" in t else ""
        end = t.rfind("```")
        if end != -1:
            t = t[:end]
    return t.strip()


def _call_vision(crop_file, prompt, model, timeout_ms):
    """Invoke the openclaw CLI; return the model's raw text reply or None."""
    cmd = [
        "openclaw", "infer", "image", "describe",
        "--file", str(crop_file),
        "--prompt", prompt,
        "--model", model,
        "--json",
        "--timeout-ms", str(timeout_ms),
    ]
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout_ms / 1000 + 30
        )
    except subprocess.TimeoutExpired:
        logger.warning("vision CLI timed out for %s", crop_file)
        return None
    except FileNotFoundError:
        logger.error("openclaw CLI not found on PATH")
        return None
    if proc.returncode != 0:
        logger.warning("vision CLI rc=%s: %s", proc.returncode, proc.stderr[:300])
        return None
    try:
        env = json.loads(proc.stdout)
    except json.JSONDecodeError:
        logger.warning("vision CLI returned a non-JSON envelope")
        return None
    if not env.get("ok") or not env.get("outputs"):
        logger.warning("vision CLI envelope not ok: %s", str(env)[:200])
        return None
    return env["outputs"][0].get("text")


def _parse_extraction(text):
    """Parse the model reply into a dict, or None on failure."""
    try:
        obj = json.loads(_strip_fences(text))
        return obj if isinstance(obj, dict) else None
    except (json.JSONDecodeError, TypeError):
        return None


def _normalize_extraction(obj):
    """Normalize common model key variants into NAIP_VULN_VISION_SCHEMA keys."""
    if not isinstance(obj, dict):
        return obj

    norm = dict(obj)
    norm["defensible_space"] = _normalize_defensible_space(
        obj.get("defensible_space")
    )
    norm["roof"] = _normalize_roof(obj.get("roof"))
    norm["structure_separation"] = _normalize_structure_separation(
        obj.get("structure_separation")
    )
    norm["vegetation_proximity"] = _normalize_vegetation_proximity(
        obj.get("vegetation_proximity")
    )
    norm["access"] = _normalize_access(obj.get("access"))
    norm["image_quality"] = _normalize_image_quality(obj.get("image_quality"))

    if norm.get("confidence") not in ("low", "medium", "high"):
        norm["confidence"] = "low"
    if not isinstance(norm.get("limitations"), list):
        norm["limitations"] = []
    norm["limitations"] = [str(item) for item in norm["limitations"]]
    if "extraction_notes" in norm and not isinstance(norm["extraction_notes"], str):
        norm["extraction_notes"] = str(norm["extraction_notes"])
    return norm


def _normalize_defensible_space(value):
    src = value if isinstance(value, dict) else {}
    vegetation = _first(
        src,
        "vegetation_within_5m",
        "vegetation_within_home_ignition_zone",
        "immediate_surroundings",
    )
    return {
        "rating": _level(
            _first(src, "rating", "cleared_space_extent", "immediate_surroundings"),
            default=_defensible_rating_from_vegetation(vegetation),
        ),
        "vegetation_within_5m": _vegetation_density(vegetation),
        "notes": _notes(
            src,
            "notes",
            "description",
            "defensible_space_assessment",
            "immediate_surroundings",
        ),
    }


def _normalize_roof(value):
    src = value if isinstance(value, dict) else {}
    inferable = src.get("roof_inferable")
    if not isinstance(inferable, bool):
        material_hint = _first(src, "material", "roof_material")
        inferable = material_hint not in (None, "", "unknown", "not_inferable")
    material = _roof_material(_first(src, "material", "roof_material"))
    if inferable is False:
        material = "not_inferable"
    return {
        "roof_inferable": inferable,
        "material": material,
        "complexity": _roof_complexity(_first(src, "complexity", "roof_shape")),
        "notes": _notes(src, "notes", "visible_notes", "description"),
    }


def _normalize_structure_separation(value):
    src = value if isinstance(value, dict) else {}
    return {
        "rating": _level(_first(src, "rating", "separation"), default="unknown"),
        "nearest_structure_m": _distance_m(
            _first(src, "nearest_structure_m", "nearest_structure_distance")
        ),
        "notes": _notes(src, "notes", "description", "separation_assessment"),
    }


def _normalize_vegetation_proximity(value):
    src = value if isinstance(value, dict) else {}
    overhang = _first(src, "overhanging_canopy", "canopy_overhang")
    rating = _first(src, "rating", "tree_density_near_structure")
    return {
        "rating": _vegetation_proximity_rating(
            rating, default=_vegetation_hazard_from_overhang(overhang)
        ),
        "overhanging_canopy": _yes_no_unknown(overhang),
        "notes": _notes(src, "notes", "description", "assessment"),
    }


def _normalize_access(value):
    src = value if isinstance(value, dict) else {}
    return {
        "rating": _level(
            _first(src, "rating", "access_clarity", "road_proximity"),
            default="unknown",
        ),
        "notes": _notes(src, "notes", "description", "access_assessment"),
    }


def _normalize_image_quality(value):
    src = value if isinstance(value, dict) else {}
    usable = src.get("usable")
    default = "unusable" if usable is False else "unknown"
    return {
        "rating": _quality(_first(src, "rating", "quality", "overall_quality"), default),
        "occlusion": _occlusion(src),
        "notes": _notes(src, "notes", "description", "main_limitations", "issues"),
    }


def _first(src, *keys):
    for key in keys:
        value = src.get(key)
        if value not in (None, ""):
            return value
    return None


def _notes(src, *keys):
    parts = []
    for key in keys:
        value = src.get(key)
        if value in (None, ""):
            continue
        if isinstance(value, list):
            parts.extend(str(item) for item in value)
        else:
            parts.append(str(value))
    return "; ".join(parts)


def _level(value, default="unknown"):
    text = _text(value)
    if text in ("high", "moderate", "low", "unknown", "not_inferable"):
        return text
    if any(token in text for token in ("extensive", "well_cleared", "clear", "good")):
        return "high"
    if any(token in text for token in ("moderate", "partial", "mixed", "some")):
        return "moderate"
    if any(token in text for token in ("limited", "dense", "close", "present")):
        return "low"
    return default


def _vegetation_proximity_rating(value, default="unknown"):
    text = _text(value)
    if any(token in text for token in ("near", "close", "adjacent", "touching")):
        return "high"
    return _level(value, default=default)


def _quality(value, default="unknown"):
    text = _text(value)
    if text in ("good", "fair", "poor", "unusable"):
        return text
    if text in ("high", "clear"):
        return "good"
    if text in ("moderate", "medium", "usable"):
        return "fair"
    if text in ("low", "limited"):
        return "poor"
    return default if default in ("good", "fair", "poor", "unusable") else "fair"


def _roof_material(value):
    text = _text(value)
    if text in ("metal", "tile", "asphalt_shingle", "other", "unknown", "not_inferable"):
        return text
    if "asphalt" in text or "shingle" in text:
        return "asphalt_shingle"
    if "metal" in text:
        return "metal"
    if "tile" in text:
        return "tile"
    return "unknown" if text else "not_inferable"


def _roof_complexity(value):
    text = _text(value)
    if text in ("simple", "complex", "unknown", "not_inferable"):
        return text
    if any(token in text for token in ("rectangular", "simple", "single")):
        return "simple"
    if any(token in text for token in ("complex", "multiple", "valley", "dormer")):
        return "complex"
    return "unknown" if text else "not_inferable"


def _vegetation_density(value):
    text = _text(value)
    if text in ("none", "sparse", "dense", "unknown", "not_inferable"):
        return text
    if text in ("yes", "present"):
        return "dense"
    if text == "no":
        return "none"
    if any(token in text for token in ("none", "absent", "cleared")):
        return "none"
    if any(token in text for token in ("sparse", "limited", "partial", "mixed")):
        return "sparse"
    if any(token in text for token in ("dense", "present", "tree", "vegetation")):
        return "dense"
    return "unknown"


def _yes_no_unknown(value):
    text = _text(value)
    if text in ("yes", "no", "unknown", "not_inferable"):
        return text
    if any(token in text for token in ("yes", "present", "overhang", "nearby")):
        return "yes"
    if any(token in text for token in ("no", "none", "absent")):
        return "no"
    return "unknown"


def _distance_m(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


def _occlusion(src):
    text = _text(_first(src, "occlusion", "occlusion_level", "issues", "main_limitations"))
    if "cloud" in text:
        return "cloud"
    if "canopy" in text or "tree" in text:
        return "canopy"
    if "shadow" in text:
        return "shadow"
    if text in ("none", "other", "unknown"):
        return text
    return "unknown"


def _defensible_rating_from_vegetation(value):
    text = _text(value)
    if any(token in text for token in ("dense", "present", "tree", "vegetation")):
        return "low"
    if any(token in text for token in ("none", "cleared")):
        return "high"
    if any(token in text for token in ("sparse", "mixed", "partial")):
        return "moderate"
    return "unknown"


def _vegetation_hazard_from_overhang(value):
    yn = _yes_no_unknown(value)
    if yn == "yes":
        return "high"
    if yn == "no":
        return "low"
    return "unknown"


def _text(value):
    if isinstance(value, list):
        value = " ".join(str(item) for item in value)
    return str(value or "").strip().lower().replace(" ", "_")


def _fallback_extraction(reason):
    """A clearly-marked sentinel record for the failure path (ok=False).

    Not required to pass validate_vision_output; downstream code filters on
    the record's ``ok`` flag. Kept minimal and obvious rather than faking a
    full schema-shaped object.
    """
    obj = {group: {"status": "not_inferable"} for group in VISION_FEATURE_GROUPS}
    obj["confidence"] = "low"
    obj["limitations"] = [f"vision extraction unavailable: {reason}"]
    obj["extraction_notes"] = ""
    return obj


def run_vision_on_building(
    building_id,
    size_m=None,
    crop_dir=None,
    model=None,
    timeout_ms=DEFAULT_TIMEOUT_MS,
    crop_descriptor="",
):
    """Run zero-shot vision extraction on one building's NAIP crop.

    Returns a dict and never raises on a model/parse failure:
        {
          "building_id": str,
          "ok": bool,            # True iff a schema-valid extraction landed
          "extraction": {...},   # NAIP_VULN_VISION_SCHEMA-shaped (or sentinel)
          "model": str,
          "errors": [str, ...],  # empty when ok
          "crop_path": str,
        }
    """
    model = model or DEFAULT_MODEL
    size_m = size_m or DEFAULT_SIZE_M
    path = crop_path(building_id, size_m, crop_dir)

    if not image_exists(building_id, size_m, crop_dir):
        return {
            "building_id": building_id,
            "ok": False,
            "extraction": _fallback_extraction("crop not found"),
            "model": model,
            "errors": [f"crop not found: {path}"],
            "crop_path": str(path),
        }

    errors = ["no attempt made"]
    for retry in (False, True):
        prompt = _build_prompt(building_id, crop_descriptor, retry=retry)
        text = _call_vision(path, prompt, model, timeout_ms)
        obj = _parse_extraction(text)
        if obj is None:
            errors = ["could not parse model output as JSON"]
            continue
        obj = _normalize_extraction(obj)
        errors = validate_vision_output(obj)
        if not errors:
            return {
                "building_id": building_id,
                "ok": True,
                "extraction": obj,
                "model": model,
                "errors": [],
                "crop_path": str(path),
            }
        logger.info("[%s] attempt invalid: %s", building_id, errors[:3])

    return {
        "building_id": building_id,
        "ok": False,
        "extraction": _fallback_extraction("schema validation failed"),
        "model": model,
        "errors": errors,
        "crop_path": str(path),
    }


if __name__ == "__main__":
    # Real smoke: python -m src.agent.vision_runner B001 B002 ...
    import sys

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    ids = sys.argv[1:] or ["B001"]
    n_ok = 0
    for bid in ids:
        rec = run_vision_on_building(bid)
        status = "OK " if rec["ok"] else "FAIL"
        n_ok += int(rec["ok"])
        print(f"\n=== {bid}: {status} (model={rec['model']}) ===")
        if rec["ok"]:
            ex = rec["extraction"]
            print(f"  confidence: {ex.get('confidence')}")
            print(f"  limitations: {len(ex.get('limitations', []))} listed")
            for g in VISION_FEATURE_GROUPS:
                print(f"  {g}: {json.dumps(ex.get(g))[:90]}")
        else:
            print(f"  errors: {rec['errors'][:3]}")
    print(f"\n{n_ok}/{len(ids)} schema-valid extractions.")
    sys.exit(0 if n_ok == len(ids) else 1)
