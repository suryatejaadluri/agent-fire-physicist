"""
Agent Fire Physicist — Orchestrator
Runs the LLM agent on buildings using GIS tool outputs.

Usage:
    python3 orchestrator.py --buildings data/test_buildings_10.csv --output results/
    python3 orchestrator.py --buildings data/test_buildings_10.csv --output results/ --limit 3
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import pandas as pd

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src" / "tools"))

from gis_tools import compute_all_features
from system_prompt import SYSTEM_PROMPT, TOOL_DESCRIPTIONS

# --- Configuration ---
DEFAULT_MODEL = "claude-sonnet-4-20250514"
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

# Data paths (Mac Mini)
DATA_PATHS = {
    "fire_perimeter": str(PROJECT_ROOT / "data/processed/camp_fire_final.geojson"),
    "dem": str(PROJECT_ROOT / "data/external/dem/camp_fire_dem_10m.tif"),
    "landfire": str(PROJECT_ROOT / "data/external/landfire/fbfm40.tif"),
    "ndvi": str(PROJECT_ROOT / "data/external/ndvi/camp_fire_ndvi_pre.tif"),
    "nlcd": str(PROJECT_ROOT / "data/external/nlcd/tree_canopy_cover.tif"),
    "weather": str(PROJECT_ROOT / "data/raw/camp_fire_weather/"),
    "dins": str(PROJECT_ROOT / "data/processed/camp_fire_clean.csv"),
}


def format_building_context(building_row: dict, gis_features: dict) -> str:
    """Format GIS tool outputs into a structured context block for the LLM."""

    context = f"""## Building Under Assessment

**Location:** {building_row.get('address', 'Unknown')}
**Coordinates:** ({building_row.get('latitude', 'N/A')}, {building_row.get('longitude', 'N/A')})

## Tool Results

"""

    tool_sections = {
        "fire_exposure": "### 1. Fire Exposure",
        "terrain_risk": "### 2. Terrain Risk",
        "vegetation_fuel": "### 3. Vegetation & Fuel",
        "wind_exposure": "### 4. Wind Exposure",
        "building_vulnerability": "### 5. Building Vulnerability",
        "neighborhood_cascade": "### 6. Neighborhood Cascade",
    }

    for tool_key, header in tool_sections.items():
        context += f"{header}\n"
        tool_data = gis_features.get(tool_key, {})
        if tool_data and isinstance(tool_data, dict):
            for k, v in tool_data.items():
                if v is not None:
                    context += f"- **{k}:** {v}\n"
                else:
                    context += f"- **{k}:** *Data not available*\n"
        else:
            context += "- *Tool returned no data for this location*\n"
        context += "\n"

    return context


def call_agent(building_context: str, model: str = DEFAULT_MODEL) -> dict:
    """Call the LLM agent with building context and return parsed response."""

    try:
        import anthropic
    except ImportError:
        print("ERROR: anthropic package not installed. Run: pip3 install anthropic")
        sys.exit(1)

    if not ANTHROPIC_API_KEY:
        print("ERROR: ANTHROPIC_API_KEY environment variable not set")
        sys.exit(1)

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    full_system = SYSTEM_PROMPT + "\n\n" + TOOL_DESCRIPTIONS

    message = client.messages.create(
        model=model,
        max_tokens=2000,
        system=full_system,
        messages=[
            {
                "role": "user",
                "content": f"Assess this building for wildfire damage probability:\n\n{building_context}"
            }
        ],
    )

    response_text = message.content[0].text

    # Parse JSON from response
    try:
        # Try to extract JSON from the response
        json_start = response_text.find("{")
        json_end = response_text.rfind("}") + 1
        if json_start >= 0 and json_end > json_start:
            result = json.loads(response_text[json_start:json_end])
        else:
            result = {
                "damage_probability": None,
                "confidence": "low",
                "reasoning": response_text,
                "key_factors": [],
                "contrarian_case": "",
                "parse_error": "Could not extract JSON from response",
            }
    except json.JSONDecodeError as e:
        result = {
            "damage_probability": None,
            "confidence": "low",
            "reasoning": response_text,
            "key_factors": [],
            "contrarian_case": "",
            "parse_error": f"JSON decode error: {e}",
        }

    # Add metadata
    result["model"] = model
    result["input_tokens"] = message.usage.input_tokens
    result["output_tokens"] = message.usage.output_tokens

    return result


def run_orchestrator(buildings_path: str, output_dir: str, limit: int = None, model: str = DEFAULT_MODEL):
    """Run the agent on a set of buildings."""

    # Load buildings
    df = pd.read_csv(buildings_path)
    if limit:
        df = df.head(limit)

    print(f"=" * 70)
    print(f"  AGENT FIRE PHYSICIST — Orchestrator")
    print(f"  Buildings: {len(df)} | Model: {model}")
    print(f"=" * 70)

    # Create output directory
    os.makedirs(output_dir, exist_ok=True)

    results = []

    for idx, row in df.iterrows():
        building = row.to_dict()

        # Find lat/lon columns (handle different naming conventions)
        lat = building.get("latitude") or building.get("lat") or building.get("Latitude")
        lon = building.get("longitude") or building.get("lon") or building.get("Longitude")

        if lat is None or lon is None:
            print(f"\n[{idx+1}/{len(df)}] SKIP — no coordinates")
            continue

        address = building.get("address", building.get("Address", f"Building {idx+1}"))
        damage_actual = building.get("damage", building.get("Damage", building.get("damage_level", "Unknown")))

        print(f"\n[{idx+1}/{len(df)}] {address}")
        print(f"  Actual damage: {damage_actual}")
        print(f"  Coordinates: ({lat}, {lon})")

        # Step 1: Run GIS tools
        print(f"  Running GIS tools...", end=" ", flush=True)
        t0 = time.time()
        gis_features = compute_all_features(lat, lon)
        t_gis = time.time() - t0
        print(f"done ({t_gis:.1f}s)")

        # Step 2: Format context
        building_context = format_building_context(building, gis_features)

        # Step 3: Call agent
        print(f"  Calling agent ({model})...", end=" ", flush=True)
        t0 = time.time()
        agent_result = call_agent(building_context, model=model)
        t_agent = time.time() - t0
        print(f"done ({t_agent:.1f}s)")

        # Step 4: Collect result
        result = {
            "building_index": idx,
            "address": address,
            "latitude": lat,
            "longitude": lon,
            "damage_actual": damage_actual,
            "damage_probability": agent_result.get("damage_probability"),
            "confidence": agent_result.get("confidence"),
            "reasoning": agent_result.get("reasoning"),
            "key_factors": agent_result.get("key_factors", []),
            "contrarian_case": agent_result.get("contrarian_case", ""),
            "gis_features": gis_features,
            "model": model,
            "input_tokens": agent_result.get("input_tokens", 0),
            "output_tokens": agent_result.get("output_tokens", 0),
            "time_gis_s": round(t_gis, 2),
            "time_agent_s": round(t_agent, 2),
        }

        if "parse_error" in agent_result:
            result["parse_error"] = agent_result["parse_error"]

        results.append(result)

        prob = agent_result.get("damage_probability", "?")
        conf = agent_result.get("confidence", "?")
        print(f"  → Predicted: {prob} ({conf} confidence)")

        # Save individual result
        individual_path = os.path.join(output_dir, f"building_{idx+1:03d}.json")
        with open(individual_path, "w") as f:
            json.dump(result, f, indent=2, default=str)

    # Save all results
    all_results_path = os.path.join(output_dir, "all_results.json")
    with open(all_results_path, "w") as f:
        json.dump(results, f, indent=2, default=str)

    # Summary
    print(f"\n{'=' * 70}")
    print(f"  RESULTS SUMMARY")
    print(f"{'=' * 70}")

    for r in results:
        actual = r["damage_actual"]
        predicted = r.get("damage_probability", "?")
        conf = r.get("confidence", "?")
        is_destroyed = "destroy" in str(actual).lower()

        # Simple accuracy check
        if predicted is not None and isinstance(predicted, (int, float)):
            pred_destroyed = predicted > 0.5
            correct = "✅" if pred_destroyed == is_destroyed else "❌"
        else:
            correct = "⚠️"

        print(f"  {correct} {r['address'][:40]:<40} Actual: {actual:<15} Pred: {predicted} ({conf})")

    # Compute metrics
    actuals = []
    predictions = []
    for r in results:
        if r.get("damage_probability") is not None:
            is_destroyed = 1 if "destroy" in str(r["damage_actual"]).lower() else 0
            actuals.append(is_destroyed)
            predictions.append(r["damage_probability"])

    if len(actuals) >= 2:
        try:
            from sklearn.metrics import roc_auc_score
            auc = roc_auc_score(actuals, predictions)
            print(f"\n  AUC-ROC: {auc:.3f}")
        except Exception as e:
            print(f"\n  AUC-ROC: could not compute ({e})")

        # Accuracy at 0.5 threshold
        correct_count = sum(1 for a, p in zip(actuals, predictions) if (p > 0.5) == (a == 1))
        accuracy = correct_count / len(actuals)
        print(f"  Accuracy (0.5 threshold): {accuracy:.1%} ({correct_count}/{len(actuals)})")

    total_tokens = sum(r.get("input_tokens", 0) + r.get("output_tokens", 0) for r in results)
    total_time = sum(r.get("time_agent_s", 0) for r in results)
    print(f"\n  Total tokens: {total_tokens:,}")
    print(f"  Total agent time: {total_time:.1f}s")
    print(f"  Results saved to: {output_dir}")
    print(f"{'=' * 70}")

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Agent Fire Physicist — Orchestrator")
    parser.add_argument("--buildings", required=True, help="Path to buildings CSV")
    parser.add_argument("--output", default="results/", help="Output directory")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of buildings")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Claude model to use")

    args = parser.parse_args()
    run_orchestrator(args.buildings, args.output, args.limit, args.model)
