#!/usr/bin/env python3
"""Run the R4 evidence-pack agent on the intermediate-damage blind spot."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.analyze_intermediate_damage import (  # noqa: E402
    CLASS_NAMES,
    INTERMEDIATE_ORDINALS,
    auc_metric,
    load_scored_data,
    require_inputs,
    spearman_metric,
)
from src.agent import payloads as payloads_module  # noqa: E402
from src.agent.payloads import build_payloads, find_forbidden_payload_keys  # noqa: E402
from src.agent.system_prompt import SYSTEM_PROMPT  # noqa: E402
from src.agent.tools import BuildingRecord, PhysicsToolkit  # noqa: E402
from src.engine.neighborhood import compute_neighborhood_features  # noqa: E402
from src.spatial.analysis import load_fire_perimeter  # noqa: E402


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_MODEL = "openai/gpt-5.5"
PROBE_VERSION = "blind-spot-r4-evidence-pack-v1"
RANDOM_SEED = 20260705
INTERMEDIATE_TARGET = 150
NO_DAMAGE_TARGET = 150
DISTANCE_BANDS = 10

TOOL_DESCRIPTIONS = {
    "get_distance_to_perimeter": "Signed distance to Camp Fire perimeter and inside/outside flag.",
    "get_fire_zone": "Fire exposure zone classification from distance and wind.",
    "get_vegetation_dryness": "Pre-fire Sentinel-2 NDVI and dryness score.",
    "get_canopy_cover": "NLCD canopy cover percent.",
    "get_fuel_model": "LANDFIRE fuel model and non-burnable class flag.",
    "get_ember_exposure": "Ember probability zone using perimeter distance and wind.",
    "get_wind_exposure": "Wind exposure and effective wind speed.",
    "get_terrain_features": "DEM-derived elevation, slope, aspect, terrain class, wind acceleration.",
    "get_neighborhood": "Structure spacing and density within ignition/cascade radii.",
    "get_cascade_potential": "Structure-to-structure cascade potential.",
}
MANDATORY_EVIDENCE_TOOLS = list(TOOL_DESCRIPTIONS)

BLIND_SPOT_INSTRUCTIONS = """You are operating after the harness has executed
a fixed leak-free physics evidence pack for one Camp Fire building. Treat the
tool transcript as the only evidence source. Do not infer from DINS outcomes,
post-fire imagery, or labels.

Task: among buildings that were not destroyed, judge whether this building had
physical exposure consistent with intermediate damage rather than being
untouched, and give an ordinal severity score.

Use the v12 frame:
DAMAGE = EXPOSURE x VULNERABILITY x CASCADE_MODIFIER.

Definitions for your output:
- exposed_probability: probability from 0 to 1 that the non-destroyed building
  had any intermediate physical damage rather than No Damage.
- exposed_call: "exposed" if exposed_probability >= 0.5, else "untouched".
- severity_score: 0 to 3 ordinal physical severity estimate where 0 means
  untouched/no damage, 1 means affected/light exposure, 2 means minor exposure,
  and 3 means major exposure short of destruction.

Reasoning scaffold:
1. Start from the deterministic v12 prior in the payload, but do not blindly copy
   it if the tool transcript gives better exposure/cascade evidence.
2. Use hard negative evidence only when the returned tools support it, such as
   outside perimeter, very low NDVI, non-burnable fuel, weak ember/wind exposure,
   or isolated spacing.
3. Use exposure evidence when returned tools support it, such as deep inside the
   perimeter, direct flame zone, strong ember/wind exposure, high canopy, or
   tight neighboring structures.
4. For severity, explain whether the tools contain any signal that could separate
   affected vs minor vs major. If the evidence only supports generic exposure,
   say so and keep severity uncertain rather than inventing precision.

Return exactly one JSON object and no markdown:
{"action":"final","exposed_probability":0.0,"exposed_call":"untouched","severity_score":0.0,"severity_band":"none","confidence":"low","reasoning":"cite specific returned tool values","key_factors":["..."],"applied_gates":["..."],"uncertainty":"..."}
"""


class ProbeRuntimeError(RuntimeError):
    """Raised when the probe cannot produce valid claim evidence."""


def _json_dumps(obj: Any) -> str:
    return json.dumps(obj, indent=2, sort_keys=True, default=str)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _git(args: list[str]) -> str | None:
    result = subprocess.run(
        ["git", *args],
        cwd=PROJECT_ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def _relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path.resolve())


def _extract_json(text: str) -> dict[str, Any]:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}") + 1
        if start >= 0 and end > start:
            return json.loads(text[start:end])
    raise ProbeRuntimeError("model response did not contain parseable JSON")


def _configure_payload_data_root(data_dir: Path) -> None:
    data_dir = data_dir.resolve()
    if data_dir.name != "data":
        raise ProbeRuntimeError("--data-dir must point at the locked data directory named 'data'")
    from src import config as config_module

    config_module.DATA_DIR = data_dir
    config_module.RAW_DIR = data_dir / "raw"
    config_module.PROCESSED_DIR = data_dir / "processed"
    config_module.EXTERNAL_DIR = data_dir / "external"
    payloads_module.PROJECT_ROOT = data_dir.parent
    payloads_module.EXTERNAL_DIR = data_dir / "external"


def _read_manifest(data_dir: Path) -> dict[str, str]:
    manifest = data_dir / "MANIFEST.sha256"
    if not manifest.exists():
        return {}
    rows = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, rel_path = line.split(maxsplit=1)
        rows[rel_path] = digest
    return rows


def _data_hashes(data_dir: Path, rel_paths: list[str]) -> dict[str, dict[str, Any]]:
    manifest = _read_manifest(data_dir)
    records = {}
    for rel_path in rel_paths:
        path = data_dir.parent / rel_path
        actual = _sha256_file(path) if path.exists() and path.is_file() else None
        records[rel_path] = {
            "path": str(path),
            "exists": path.exists(),
            "manifest_sha256": manifest.get(rel_path),
            "actual_sha256": actual,
            "matches_manifest": bool(actual and manifest.get(rel_path) == actual),
        }
    return records


def allocate_intermediate_counts(class_counts: dict[int, int], total: int) -> dict[int, int]:
    available = {ordinal: class_counts.get(ordinal, 0) for ordinal in sorted(INTERMEDIATE_ORDINALS)}
    available_total = sum(available.values())
    if available_total < total:
        raise ProbeRuntimeError(f"not enough intermediate rows: need {total}, found {available_total}")
    raw = {ordinal: total * count / available_total for ordinal, count in available.items()}
    allocated = {ordinal: min(int(np.floor(value)), available[ordinal]) for ordinal, value in raw.items()}
    remaining = total - sum(allocated.values())
    remainders = sorted(
        raw,
        key=lambda ordinal: (raw[ordinal] - np.floor(raw[ordinal]), available[ordinal]),
        reverse=True,
    )
    while remaining:
        progressed = False
        for ordinal in remainders:
            if remaining == 0:
                break
            if allocated[ordinal] < available[ordinal]:
                allocated[ordinal] += 1
                remaining -= 1
                progressed = True
        if not progressed:
            raise ProbeRuntimeError("could not allocate intermediate sample counts")
    return allocated


def _assign_distance_bands(non_destroyed: pd.DataFrame, bands: int) -> pd.Series:
    ranked = non_destroyed["distance_score"].rank(method="first")
    return pd.qcut(ranked, q=bands, labels=False).astype(int)


def build_probe_sample(
    scored: pd.DataFrame,
    *,
    intermediate_target: int = INTERMEDIATE_TARGET,
    no_damage_target: int = NO_DAMAGE_TARGET,
    seed: int = RANDOM_SEED,
    distance_bands: int = DISTANCE_BANDS,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    df = scored.copy()
    df["working_set_index"] = np.arange(len(df))
    non_destroyed = df[~df["is_destroyed_ordinal"]].copy()
    non_destroyed["distance_band"] = _assign_distance_bands(non_destroyed, distance_bands)
    df.loc[non_destroyed.index, "distance_band"] = non_destroyed["distance_band"]

    class_counts = {
        int(ordinal): int((non_destroyed["damage_ordinal"] == ordinal).sum())
        for ordinal in INTERMEDIATE_ORDINALS
    }
    targets = allocate_intermediate_counts(class_counts, intermediate_target)
    intermediate_parts = []
    for ordinal, count in targets.items():
        pool = non_destroyed[non_destroyed["damage_ordinal"] == ordinal]
        intermediate_parts.append(pool.sample(n=count, random_state=seed + ordinal))
    intermediate = pd.concat(intermediate_parts).sort_values("working_set_index")

    no_damage = non_destroyed[non_destroyed["damage_ordinal"] == 0]
    band_targets = intermediate["distance_band"].astype(int).value_counts().to_dict()
    no_damage_parts = []
    used_indices: set[int] = set()
    for band, count in sorted(band_targets.items()):
        pool = no_damage[(no_damage["distance_band"].astype(int) == band) & ~no_damage.index.isin(used_indices)]
        if len(pool) < int(count):
            raise ProbeRuntimeError(
                f"not enough No Damage rows in distance band {int(band)} for exact match: "
                f"need {int(count)}, found {len(pool)}"
            )
        sample = pool.sample(n=int(count), random_state=seed + 100 + int(band))
        used_indices.update(int(idx) for idx in sample.index)
        no_damage_parts.append(sample)

    selected_no_damage = pd.concat(no_damage_parts) if no_damage_parts else no_damage.head(0)
    missing = no_damage_target - len(selected_no_damage)
    if missing != 0:
        raise ProbeRuntimeError(
            f"matched no-damage sample size is {len(selected_no_damage)}, expected {no_damage_target}"
        )

    sample = pd.concat([intermediate, selected_no_damage]).copy()
    sample["probe_label_intermediate"] = sample["is_intermediate"].astype(int)
    sample["probe_sample_index"] = np.arange(len(sample))
    sample = sample.sample(frac=1.0, random_state=seed + 2000).reset_index(drop=True)
    sample["probe_sample_index"] = np.arange(len(sample))

    summary = {
        "random_seed": seed,
        "distance_bands": distance_bands,
        "intermediate_target": intermediate_target,
        "no_damage_target": no_damage_target,
        "intermediate_class_targets": {
            CLASS_NAMES[ordinal]: count for ordinal, count in targets.items()
        },
        "intermediate_class_available": {
            CLASS_NAMES[ordinal]: count for ordinal, count in class_counts.items()
        },
        "selected_class_counts": {
            str(CLASS_NAMES[int(ordinal)]): int(count)
            for ordinal, count in sample["damage_ordinal"].value_counts().sort_index().items()
        },
        "selected_distance_band_counts": {
            "intermediate": {
                str(int(band)): int(count)
                for band, count in intermediate["distance_band"].astype(int).value_counts().sort_index().items()
            },
            "no_damage": {
                str(int(band)): int(count)
                for band, count in selected_no_damage["distance_band"].astype(int).value_counts().sort_index().items()
            },
        },
        "no_damage_match_deficits": {},
    }
    return sample, summary


def write_sample_inputs(sample: pd.DataFrame, sample_csv: Path, sample_manifest: Path) -> None:
    sample_csv.parent.mkdir(parents=True, exist_ok=True)
    agent_rows = pd.DataFrame(
        {
            "objectid": [f"blindspot-{int(idx)}" for idx in sample["working_set_index"]],
            "lat": sample["lat"].astype(float),
            "lon": sample["lon"].astype(float),
            "address": "",
            "year_built": "",
            "structure_type": "",
        }
    )
    agent_rows.to_csv(sample_csv, index=False)

    label_rows = []
    for row in sample.to_dict(orient="records"):
        label_rows.append(
            {
                "probe_sample_index": int(row["probe_sample_index"]),
                "working_set_index": int(row["working_set_index"]),
                "building_id": f"blindspot-{int(row['working_set_index'])}",
                "damage_class": row["damage_class"],
                "damage_ordinal": int(row["damage_ordinal"]),
                "is_intermediate": bool(row["is_intermediate"]),
                "distance_band": int(row["distance_band"]),
                "engine_intensity_score": float(row["intensity_score"]),
                "distance_score": float(row["distance_score"]),
                "distance_to_edge_m": float(row["distance_to_edge_m"]),
            }
        )
    sample_manifest.write_text(_json_dumps({"labels": label_rows}) + "\n", encoding="utf-8")


def _safe_agent_payload(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "building_id": payload["building_id"],
        "source_row_index": payload["source_row_index"],
        "location": payload["location"],
        "fire_event": payload["fire_event"],
        "pre_fire_building": payload["pre_fire_building"],
        "v12_prior": payload["v12_prior"],
        "input_fingerprint": payload["input_fingerprint"],
    }


def build_toolkit(sample_csv: Path, payloads: list[dict[str, Any]], data_dir: Path) -> PhysicsToolkit:
    rows = pd.read_csv(sample_csv)
    perimeter = load_fire_perimeter(data_dir / "processed" / "camp_fire_final.geojson")
    records = []
    target_geometries = []
    target_index = []
    for payload, row in zip(payloads, rows.itertuples(index=False), strict=True):
        lat = float(getattr(row, "lat"))
        lon = float(getattr(row, "lon"))
        records.append(BuildingRecord(building_id=payload["building_id"], lat=lat, lon=lon))
        target_geometries.append(Point(lon, lat))
        target_index.append(payload["building_id"])

    toolkit = PhysicsToolkit(perimeter, records)
    toolkit.load_rasters(
        dem_path=data_dir / "external" / "dem" / "paradise_dem_3dep.tif",
        canopy_path=data_dir / "external" / "nlcd" / "tree_canopy_cover.tif",
        ndvi_path=data_dir / "external" / "ndvi" / "camp_fire_ndvi_pre.tif",
        fuel_path=data_dir / "external" / "landfire" / "fbfm40.tif",
        require_all=True,
    )

    ms_path = data_dir / "external" / "microsoft_buildings" / "camp_fire_buildings.geojson"
    if ms_path.exists():
        base = gpd.read_file(ms_path)[["geometry"]].copy()
        base = base.set_crs("EPSG:4326", allow_override=True)
    else:
        base = gpd.GeoDataFrame({"geometry": []}, crs="EPSG:4326")
    targets = gpd.GeoDataFrame({"geometry": target_geometries}, index=target_index, crs="EPSG:4326")
    combined = gpd.GeoDataFrame(pd.concat([base, targets]), geometry="geometry", crs="EPSG:4326")
    toolkit._neighborhood_df = compute_neighborhood_features(combined, fire_perimeter_geom=None)
    return toolkit


def prompt_text() -> str:
    return SYSTEM_PROMPT + "\n\n" + BLIND_SPOT_INSTRUCTIONS


def build_prompt(payload: dict[str, Any], tool_calls: list[dict[str, Any]], parse_error: str | None = None) -> str:
    body = {
        "task": "Assess one non-destroyed building from the executed leak-free physics evidence pack.",
        "building_payload_without_precomputed_tool_outputs": _safe_agent_payload(payload),
        "executed_tool_transcript": [
            {
                "tool_name": call["tool_name"],
                "tool_input": call["tool_input"],
                "result": call["result"],
            }
            for call in tool_calls
        ],
        "parse_error_to_fix": parse_error,
    }
    return prompt_text() + "\n\n" + _json_dumps(body)


def execute_evidence_pack(payload: dict[str, Any], toolkit: PhysicsToolkit) -> list[dict[str, Any]]:
    tool_calls = []
    for turn, tool_name in enumerate(MANDATORY_EVIDENCE_TOOLS, start=1):
        tool_input = {"building_id": payload["building_id"]}
        result = toolkit.dispatch_dict(tool_name, tool_input)
        tool_calls.append(
            {
                "turn": turn,
                "tool_name": tool_name,
                "tool_input": tool_input,
                "reason": "mandatory_blind_spot_evidence_pack",
                "result": result,
            }
        )
    return tool_calls


def _extract_numeric_and_bool_markers(value: Any) -> list[str]:
    markers = []
    if isinstance(value, bool):
        markers.append(str(value).lower())
    elif isinstance(value, int | float):
        if np.isfinite(float(value)):
            markers.extend(
                [
                    str(value),
                    f"{float(value):.1f}",
                    f"{float(value):.2f}",
                    f"{float(value):.3f}",
                    f"{float(value):.4f}",
                ]
            )
    elif isinstance(value, dict):
        for child in value.values():
            markers.extend(_extract_numeric_and_bool_markers(child))
    elif isinstance(value, list):
        for child in value:
            markers.extend(_extract_numeric_and_bool_markers(child))
    return sorted({marker for marker in markers if marker not in {"0.0", "0.00", "0.000", "0.0000"}})


def cited_tool_markers(tool_calls: list[dict[str, Any]], judgment: dict[str, Any]) -> list[str]:
    final_text = json.dumps(judgment, sort_keys=True, default=str).lower()
    markers = []
    for call in tool_calls:
        for marker in _extract_numeric_and_bool_markers(call.get("result", {})):
            if marker.lower() in final_text:
                markers.append(marker)
    return sorted(set(markers))


def openclaw_temperature_flag(help_text: str) -> str | None:
    if "--temperature" in help_text:
        return "--temperature"
    if "--temp" in help_text:
        return "--temp"
    return None


def require_temperature_enforcement(temperature: float) -> str:
    if shutil.which("openclaw") is None:
        raise ProbeRuntimeError("openclaw CLI is not available on PATH")
    completed = subprocess.run(
        ["openclaw", "infer", "model", "run", "--help"],
        cwd=PROJECT_ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    help_text = completed.stdout + "\n" + completed.stderr
    flag = openclaw_temperature_flag(help_text)
    if flag is None:
        raise ProbeRuntimeError(
            "temperature cannot be enforced through the installed OpenClaw CLI; "
            f"requested temperature={temperature}. Blocking instead of claiming the "
            "same R4 configuration."
        )
    return flag


def call_openclaw_model(
    prompt: str,
    model: str,
    temperature: float,
    temperature_flag: str,
    retries: int = 2,
) -> tuple[str, dict[str, Any]]:
    if shutil.which("openclaw") is None:
        raise ProbeRuntimeError("openclaw CLI is not available on PATH")
    command = [
        "openclaw",
        "infer",
        "model",
        "run",
        "--gateway",
        "--json",
        "--model",
        model,
        temperature_flag,
        str(temperature),
        "--prompt",
        prompt,
    ]
    last_error = ""
    for attempt in range(1, retries + 2):
        started = time.time()
        completed = subprocess.run(
            command,
            cwd=PROJECT_ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
        )
        elapsed = time.time() - started
        if completed.returncode != 0:
            last_error = completed.stderr.strip() or completed.stdout.strip()
            if attempt <= retries + 1 and any(
                text in last_error.lower()
                for text in ("gateway timeout", "timed out", "socket hang up", "econnreset")
            ):
                continue
            raise ProbeRuntimeError("OpenClaw model run failed: " + last_error[:1000])
        try:
            response_json = json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            raise ProbeRuntimeError("OpenClaw model run returned non-JSON output") from exc
        text = _extract_openclaw_text(response_json)
        return text, {
            "provider": response_json.get("provider"),
            "requested_model": model,
            "actual_model": response_json.get("model"),
            "temperature": temperature,
            "temperature_flag": temperature_flag,
            "transport": response_json.get("transport"),
            "capability": response_json.get("capability"),
            "elapsed_seconds": round(elapsed, 3),
            "attempt": attempt,
            "command": " ".join(shlex.quote(part) for part in command[:10] + ["<prompt>"]),
            "stderr": completed.stderr[-2000:],
        }
    raise ProbeRuntimeError("OpenClaw model run failed: " + last_error[:1000])


def _extract_openclaw_text(response_json: dict[str, Any]) -> str:
    if isinstance(response_json.get("text"), str):
        return response_json["text"]
    if isinstance(response_json.get("output_text"), str):
        return response_json["output_text"]
    if isinstance(response_json.get("content"), str):
        return response_json["content"]
    for key in ("message", "response"):
        value = response_json.get(key)
        if isinstance(value, dict):
            content = value.get("content")
            if isinstance(content, str):
                return content
    raise ProbeRuntimeError("OpenClaw JSON response did not expose text")


def normalize_judgment(raw: dict[str, Any]) -> dict[str, Any]:
    probability = raw.get("exposed_probability", raw.get("damage_probability", raw.get("risk_score", 0.0)))
    try:
        exposed_probability = float(probability)
    except (TypeError, ValueError):
        exposed_probability = 0.0
    exposed_probability = min(1.0, max(0.0, exposed_probability))
    try:
        severity_score = float(raw.get("severity_score", exposed_probability * 3.0))
    except (TypeError, ValueError):
        severity_score = exposed_probability * 3.0
    severity_score = min(3.0, max(0.0, severity_score))
    exposed_call = raw.get("exposed_call") or ("exposed" if exposed_probability >= 0.5 else "untouched")
    if exposed_call not in {"exposed", "untouched"}:
        exposed_call = "exposed" if exposed_probability >= 0.5 else "untouched"
    return {
        "exposed_probability": round(exposed_probability, 4),
        "exposed_call": exposed_call,
        "severity_score": round(severity_score, 4),
        "severity_band": raw.get("severity_band", ""),
        "confidence": raw.get("confidence", "low"),
        "reasoning": raw.get("reasoning", ""),
        "key_factors": raw.get("key_factors", []),
        "applied_gates": raw.get("applied_gates", []),
        "uncertainty": raw.get("uncertainty", ""),
    }


def run_one_agent(
    payload: dict[str, Any],
    toolkit: PhysicsToolkit,
    model: str,
    temperature: float,
    temperature_flag: str,
    max_parse_turns: int = 2,
) -> tuple[dict[str, Any], dict[str, Any]]:
    tool_calls = execute_evidence_pack(payload, toolkit)
    model_turns = []
    parse_error = None
    for turn in range(1, max_parse_turns + 1):
        prompt = build_prompt(payload, tool_calls, parse_error)
        text, turn_metadata = call_openclaw_model(prompt, model, temperature, temperature_flag)
        model_turn = {
            "turn": turn,
            "prompt_sha256": _sha256_text(prompt),
            "raw_text": text,
            "metadata": turn_metadata,
        }
        model_turns.append(model_turn)
        try:
            raw = _extract_json(text)
        except Exception as exc:
            parse_error = f"Return exactly one parseable JSON object. Error: {exc}"
            model_turn["parse_error"] = parse_error
            continue
        model_turn["parsed_action"] = raw
        if raw.get("action") != "final":
            parse_error = "Evidence-pack mode already executed tools; return action='final'."
            continue
        judgment = normalize_judgment(raw)
        markers = cited_tool_markers(tool_calls, judgment)
        if not markers:
            raise ProbeRuntimeError(f"final answer did not cite returned tool values: {payload['building_id']}")
        metadata = {
            "requested_model": model,
            "temperature_requested": temperature,
            "temperature_transport": f"OpenClaw infer model run CLI {temperature_flag}",
            "tool_loop_mode": PROBE_VERSION,
            "mandatory_evidence_tools": MANDATORY_EVIDENCE_TOOLS,
            "actual_model": turn_metadata.get("actual_model"),
            "provider": turn_metadata.get("provider"),
            "transport": turn_metadata.get("transport"),
            "model_turns": model_turns,
            "tool_calls": tool_calls,
            "tool_call_count": len(tool_calls),
            "cited_tool_result_markers": markers,
        }
        return judgment, metadata
    raise ProbeRuntimeError(f"model did not produce a valid final judgment for {payload['building_id']}")


def trace_path_for(trace_dir: Path, payload: dict[str, Any]) -> Path:
    return trace_dir / f"blindspot_{payload['source_row_index']:03d}_{payload['building_id']}.json"


def write_trace(trace_dir: Path, payload: dict[str, Any], judgment: dict[str, Any], metadata: dict[str, Any]) -> Path:
    trace_dir.mkdir(parents=True, exist_ok=True)
    trace = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "probe_version": PROBE_VERSION,
        "building_id": payload["building_id"],
        "source_row_index": payload["source_row_index"],
        "input_fingerprint": payload["input_fingerprint"],
        "payload_visible_to_agent": _safe_agent_payload(payload),
        "payload_leakage_check": {
            "forbidden_payload_keys": find_forbidden_payload_keys(payload),
            "visible_payload_omits_precomputed_tool_outputs": "tool_outputs" not in _safe_agent_payload(payload),
        },
        "tools_called": [call["tool_name"] for call in metadata.get("tool_calls", [])],
        "tool_call_count": metadata.get("tool_call_count", 0),
        "tool_returns": metadata.get("tool_calls", []),
        "cited_tool_result_markers": metadata.get("cited_tool_result_markers", []),
        "final_judgment": judgment,
        "model_metadata": metadata,
    }
    path = trace_path_for(trace_dir, payload)
    path.write_text(_json_dumps(trace) + "\n", encoding="utf-8")
    return path.resolve()


def load_existing_trace(path: Path, payload: dict[str, Any], model: str) -> tuple[dict[str, Any], dict[str, Any]]:
    trace = json.loads(path.read_text(encoding="utf-8"))
    metadata = trace.get("model_metadata") or {}
    if trace.get("input_fingerprint") != payload["input_fingerprint"]:
        raise ProbeRuntimeError(f"stale trace fingerprint: {path}")
    if metadata.get("requested_model") != model:
        raise ProbeRuntimeError(f"stale trace model: {path}")
    if metadata.get("tool_loop_mode") != PROBE_VERSION:
        raise ProbeRuntimeError(f"stale trace probe version: {path}")
    if int(trace.get("tool_call_count", 0)) < len(MANDATORY_EVIDENCE_TOOLS):
        raise ProbeRuntimeError(f"incomplete tool trace: {path}")
    if not trace.get("cited_tool_result_markers"):
        raise ProbeRuntimeError(f"trace lacks cited tool markers: {path}")
    return trace["final_judgment"], metadata


def run_agent_probe(
    payloads: list[dict[str, Any]],
    toolkit: PhysicsToolkit,
    model: str,
    temperature: float,
    trace_dir: Path,
    resume: bool,
    temperature_flag: str,
    limit: int | None = None,
) -> tuple[list[dict[str, Any]], list[Path], dict[str, Any]]:
    judgments = []
    traces = []
    last_metadata: dict[str, Any] = {"requested_model": model, "temperature_requested": temperature}
    selected_payloads = payloads if limit is None else payloads[:limit]
    for idx, payload in enumerate(selected_payloads, start=1):
        existing = trace_path_for(trace_dir, payload)
        if resume and existing.exists():
            judgment, metadata = load_existing_trace(existing, payload, model)
            metadata = dict(metadata)
            metadata["resumed_existing_trace"] = True
            judgments.append(judgment)
            traces.append(existing.resolve())
            last_metadata = metadata
            continue
        judgment, metadata = run_one_agent(payload, toolkit, model, temperature, temperature_flag)
        path = write_trace(trace_dir, payload, judgment, metadata)
        judgments.append(judgment)
        traces.append(path)
        last_metadata = metadata
        print(f"BLIND_SPOT_AGENT_PROGRESS {idx}/{len(selected_payloads)} building={payload['building_id']} trace={path}", flush=True)
    return judgments, traces, last_metadata


def trace_manifest(trace_paths: list[Path]) -> list[dict[str, Any]]:
    return [
        {"path": _relative(path), "sha256": _sha256_file(path), "bytes": path.stat().st_size}
        for path in trace_paths
    ]


def evaluate_scores(sample: pd.DataFrame, judgments: list[dict[str, Any]]) -> dict[str, Any]:
    if len(sample) != len(judgments):
        raise ProbeRuntimeError("sample and judgment lengths differ")
    rows = []
    labels = []
    agent_scores = []
    severity_scores = []
    for row, judgment in zip(sample.to_dict(orient="records"), judgments, strict=True):
        label = int(row["probe_label_intermediate"])
        agent_score = float(judgment["exposed_probability"])
        severity_score = float(judgment["severity_score"])
        labels.append(label)
        agent_scores.append(agent_score)
        severity_scores.append(severity_score)
        rows.append(
            {
                "probe_sample_index": int(row["probe_sample_index"]),
                "working_set_index": int(row["working_set_index"]),
                "building_id": f"blindspot-{int(row['working_set_index'])}",
                "damage_class": row["damage_class"],
                "damage_ordinal": int(row["damage_ordinal"]),
                "is_intermediate": bool(row["is_intermediate"]),
                "distance_band": int(row["distance_band"]),
                "agent_exposed_probability": agent_score,
                "agent_exposed_call": judgment["exposed_call"],
                "agent_severity_score": severity_score,
                "engine_intensity_score": float(row["intensity_score"]),
                "distance_score": float(row["distance_score"]),
            }
        )
    scored = sample.copy()
    scored["agent_exposed_probability"] = agent_scores
    scored["agent_severity_score"] = severity_scores
    intermediate = scored[scored["is_intermediate"]].copy()
    return {
        "agent_intermediate_vs_no_damage_auc": auc_metric(
            pd.Series(agent_scores), pd.Series(labels)
        ),
        "engine_intermediate_vs_no_damage_auc": auc_metric(
            scored["intensity_score"], scored["probe_label_intermediate"]
        ),
        "distance_intermediate_vs_no_damage_auc": auc_metric(
            scored["distance_score"], scored["probe_label_intermediate"]
        ),
        "agent_spearman_intermediate_severity": spearman_metric(
            intermediate["agent_severity_score"], intermediate["damage_ordinal"]
        ),
        "engine_spearman_intermediate_severity": spearman_metric(
            intermediate["intensity_score"], intermediate["damage_ordinal"]
        ),
        "distance_spearman_intermediate_severity": spearman_metric(
            intermediate["distance_score"], intermediate["damage_ordinal"]
        ),
        "per_building": rows,
    }


def sample_baselines(sample: pd.DataFrame) -> dict[str, Any]:
    if sample.empty:
        return {}
    intermediate = sample[sample["is_intermediate"]].copy()
    return {
        "engine_intermediate_vs_no_damage_auc": auc_metric(
            sample["intensity_score"], sample["probe_label_intermediate"]
        ),
        "distance_intermediate_vs_no_damage_auc": auc_metric(
            sample["distance_score"], sample["probe_label_intermediate"]
        ),
        "engine_spearman_intermediate_severity": spearman_metric(
            intermediate["intensity_score"], intermediate["damage_ordinal"]
        ),
        "distance_spearman_intermediate_severity": spearman_metric(
            intermediate["distance_score"], intermediate["damage_ordinal"]
        ),
    }


def tool_signal_audit(sample: pd.DataFrame) -> list[dict[str, Any]]:
    candidates = {
        "engine_total_intensity": "intensity_score",
        "distance": "distance_score",
        "canopy": "canopy_cover_pct",
        "vegetation_dryness": "vegetation_dryness",
        "ember_exposure": "ember_exposure",
        "wind_exposure": "wind_exposure",
        "radiant_heat": "estimated_heat_flux_kw",
        "fireline_intensity": "fireline_intensity_kw_m",
        "cascade": "cascade_potential",
        "structure_spacing": "building_spacing_score",
    }
    intermediate = sample[sample["is_intermediate"]].copy()
    rows = []
    for name, col in candidates.items():
        if col not in sample:
            continue
        rows.append(
            {
                "signal": name,
                "source_column": col,
                "intermediate_vs_no_damage_auc": auc_metric(sample[col], sample["probe_label_intermediate"]),
                "spearman_intermediate_severity": spearman_metric(intermediate[col], intermediate["damage_ordinal"]),
            }
        )
    return rows


def write_tool_call_log(path: Path, trace_paths: list[Path]) -> None:
    records = []
    for trace_path in trace_paths:
        trace = json.loads(trace_path.read_text(encoding="utf-8"))
        for call in trace.get("tool_returns", []):
            records.append(
                {
                    "building_id": trace["building_id"],
                    "probe_sample_index": trace["source_row_index"],
                    "tool_name": call["tool_name"],
                    "tool_input": call["tool_input"],
                    "result": call["result"],
                }
            )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_json_dumps({"tool_calls": records}) + "\n", encoding="utf-8")


def write_receipt(
    path: Path,
    *,
    status: str,
    args: argparse.Namespace,
    sample_summary: dict[str, Any],
    sample: pd.DataFrame,
    metrics: dict[str, Any] | None,
    traces: list[Path],
    model_metadata: dict[str, Any] | None,
    blocker: str | None = None,
) -> None:
    data_dir = args.data_dir.resolve()
    receipt = {
        "schema_version": 1,
        "analysis": "blind_spot_r4_agent_probe",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "probe_version": PROBE_VERSION,
        "model": {
            "requested": args.model,
            "actual": (model_metadata or {}).get("actual_model"),
            "provider": (model_metadata or {}).get("provider"),
            "transport": (model_metadata or {}).get("transport"),
        },
        "temperature_requested": args.temperature,
        "temperature_note": (model_metadata or {}).get("temperature_transport"),
        "tool_loop": {
            "mode": "mandatory_evidence_pack_then_single_final_model_turn",
            "mandatory_tools": MANDATORY_EVIDENCE_TOOLS,
            "tool_choice": "harness_pre_executes_all_tools",
            "prompt_sha256": _sha256_text(prompt_text()),
        },
        "working_set": {
            "source": "PR #16 Camp Fire DINS non-destroyed survivors",
            "documented_exclusion": "29 non-Camp Fire rows excluded by Camp/Butte/BTU/bounds rule",
            "sample_summary": sample_summary,
        },
        "data_hashes": _data_hashes(
            data_dir,
            [
                "data/raw/camp_fire_full_with_addresses.csv",
                "data/processed/camp_fire_final.geojson",
                "data/external/dem/paradise_dem_3dep.tif",
                "data/external/landfire/fbfm40.tif",
                "data/external/nlcd/tree_canopy_cover.tif",
                "data/external/ndvi/camp_fire_ndvi_pre.tif",
            ],
        ),
        "sample_files": {
            "agent_input_csv": _relative(args.sample_csv),
            "sample_manifest": _relative(args.sample_manifest),
            "agent_input_csv_sha256": _sha256_file(args.sample_csv) if args.sample_csv.exists() else None,
            "sample_manifest_sha256": _sha256_file(args.sample_manifest) if args.sample_manifest.exists() else None,
        },
        "metrics": metrics,
        "sample_baselines": sample_baselines(sample),
        "tool_signal_audit": tool_signal_audit(sample) if len(sample) else [],
        "trace_manifest": trace_manifest(traces),
        "tool_call_log": {
            "path": _relative(args.tool_call_log),
            "sha256": _sha256_file(args.tool_call_log) if args.tool_call_log.exists() else None,
        },
        "leakage_attestation": {
            "labels_withheld_from_agent_payloads": True,
            "dins_damage_fields_evaluation_only": True,
            "post_fire_fields_as_inputs": False,
        },
        "interpretation_notes": [
            "Engine and distance baselines are recomputed on this exact matched sample.",
            "Severity is evaluated only within the selected intermediate-damage rows.",
            "If severity remains near-null, inspect tool_signal_audit to see whether any exposed tool carries ordinal severity signal.",
        ],
        "provenance": {
            "git_commit": _git(["rev-parse", "HEAD"]),
            "git_branch": _git(["branch", "--show-current"]),
            "git_dirty": bool(_git(["status", "--porcelain"])),
            "origin_main": _git(["rev-parse", "origin/main"]),
            "script_sha256": _sha256_file(Path(__file__).resolve()),
            "command": " ".join(shlex.quote(part) for part in sys.argv),
        },
        "blocker": blocker,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_json_dumps(receipt) + "\n", encoding="utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path(os.environ.get("DATA_DIR", DEFAULT_DATA_DIR)))
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--receipt", type=Path, default=PROJECT_ROOT / "receipts/blind_spot_agent_probe/receipt.json")
    parser.add_argument("--sample-csv", type=Path, default=PROJECT_ROOT / "receipts/blind_spot_agent_probe/sample_agent_input.csv")
    parser.add_argument("--sample-manifest", type=Path, default=PROJECT_ROOT / "receipts/blind_spot_agent_probe/sample_manifest.json")
    parser.add_argument("--tool-call-log", type=Path, default=PROJECT_ROOT / "receipts/blind_spot_agent_probe/tool_call_log.json")
    parser.add_argument("--trace-dir", type=Path, default=PROJECT_ROOT / "traces/blind_spot_agent_probe")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--sample-only", action="store_true")
    parser.add_argument("--limit", type=int, default=None, help="Debug limit; omit for claim runs.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    args.data_dir = args.data_dir.resolve()
    _configure_payload_data_root(args.data_dir)

    sample = pd.DataFrame()
    sample_summary: dict[str, Any] = {}
    traces: list[Path] = []
    model_metadata: dict[str, Any] | None = None
    metrics: dict[str, Any] | None = None
    try:
        os.environ["DATA_DIR"] = str(args.data_dir)
        paths = require_inputs()
        scored = load_scored_data(paths)
        sample, sample_summary = build_probe_sample(scored)
        write_sample_inputs(sample, args.sample_csv, args.sample_manifest)
        if args.sample_only:
            write_receipt(
                args.receipt,
                status="sample_built",
                args=args,
                sample_summary=sample_summary,
                sample=sample,
                metrics=None,
                traces=[],
                model_metadata=None,
            )
            print(f"Sample written: {args.sample_csv}")
            print(f"Receipt written: {args.receipt}")
            return 0

        temperature_flag = require_temperature_enforcement(args.temperature)

        payloads = build_payloads(args.sample_csv)
        offenders = [
            f"{payload.get('building_id')}:{path}"
            for payload in payloads
            for path in find_forbidden_payload_keys(payload)
        ]
        if offenders:
            raise ProbeRuntimeError("forbidden payload fields: " + ", ".join(offenders[:20]))
        toolkit = build_toolkit(args.sample_csv, payloads, args.data_dir)
        judgments, traces, model_metadata = run_agent_probe(
            payloads,
            toolkit,
            args.model,
            args.temperature,
            args.trace_dir,
            args.resume,
            temperature_flag,
            limit=args.limit,
        )
        evaluated_sample = sample if args.limit is None else sample.head(args.limit).copy()
        metrics = evaluate_scores(evaluated_sample, judgments)
        write_tool_call_log(args.tool_call_log, traces)
        write_receipt(
            args.receipt,
            status="complete" if args.limit is None else "debug_limited",
            args=args,
            sample_summary=sample_summary,
            sample=evaluated_sample,
            metrics=metrics,
            traces=traces,
            model_metadata=model_metadata,
        )
        print(_json_dumps({key: metrics[key] for key in metrics if key != "per_building"}))
        print(f"Receipt written: {args.receipt}")
        return 0
    except Exception as exc:
        write_receipt(
            args.receipt,
            status="blocked",
            args=args,
            sample_summary=sample_summary,
            sample=sample,
            metrics=metrics,
            traces=traces,
            model_metadata=model_metadata,
            blocker=str(exc),
        )
        print(f"BLIND_SPOT_AGENT_PROBE_BLOCKED: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
