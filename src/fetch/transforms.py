"""Deterministic post-fetch transforms declared by plans (ADR-002 decision 1).

A transform derives a pack artifact from an already-fetched file — pure code,
no network, no AI. The only P1 kind is ``dins_points``: the DINS damage-label
extraction harvested from ``scripts/acquire/la_fires.py`` (``damage_to_label``
+ ``extract_dins_points``), extracted, never imported (ADR-001 decision 4).
Byte-for-byte output equivalence with the script is pinned by test.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Mapping


class TransformError(RuntimeError):
    """The transform's input or params violate its contract."""


def damage_to_label(value: Any) -> bool | None:
    """DINS DAMAGE text -> destroyed flag; None means unlabeled (excluded)."""

    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() == "unknown":
        return None
    return "destroyed" in text.lower()


DINS_POINT_FIELDS = [
    "fire",
    "source_objectid",
    "source_globalid",
    "lon",
    "lat",
    "damage_label",
    "is_destroyed",
]


def dins_points(
    raw_geojson: Path,
    output: Path,
    *,
    bbox: tuple[float, float, float, float],
    params: Mapping[str, Any],
) -> dict[str, Any]:
    """Extract labeled DINS points inside the per-fire bbox into a CSV.

    Row construction, exclusion reasons, field order, and CSV dialect mirror
    ``la_fires.py::extract_dins_points`` exactly, so an unchanged upstream
    reproduces the locked CSV byte-for-byte.
    """

    fire_key = params.get("fire")
    if not fire_key:
        raise TransformError("dins_points needs params.fire (the fire key column value)")
    try:
        data = json.loads(raw_geojson.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise TransformError(f"cannot read DINS raw geojson {raw_geojson}: {exc}") from exc

    rows: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    min_lon, min_lat, max_lon, max_lat = bbox
    for feature in data.get("features", []):
        props = feature.get("properties") or {}
        geom = feature.get("geometry") or {}
        coords = geom.get("coordinates") or []
        if len(coords) < 2:
            excluded.append({"objectid": props.get("OBJECTID"), "reason": "missing point geometry"})
            continue
        lon, lat = float(coords[0]), float(coords[1])
        if not (min_lon <= lon <= max_lon and min_lat <= lat <= max_lat):
            excluded.append(
                {
                    "objectid": props.get("OBJECTID"),
                    "reason": "outside per-fire bbox",
                    "lon": lon,
                    "lat": lat,
                }
            )
            continue
        label = damage_to_label(props.get("DAMAGE"))
        if label is None:
            excluded.append({"objectid": props.get("OBJECTID"), "reason": "missing damage label"})
            continue
        rows.append(
            {
                "fire": fire_key,
                "source_objectid": props.get("OBJECTID"),
                "source_globalid": props.get("GLOBALID"),
                "lon": lon,
                "lat": lat,
                "damage_label": props.get("DAMAGE"),
                "is_destroyed": int(label),
            }
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=DINS_POINT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    return {
        "fire": fire_key,
        "input_features": len(data.get("features", [])),
        "written_points": len(rows),
        "excluded_count": len(excluded),
        "excluded_sample": excluded[:200],
        "bbox_wgs84": list(bbox),
        "leakage_rule": (
            "DINS DAMAGE is retained only as evaluation label damage_label/is_destroyed; "
            "it is not passed to the engine scoring input."
        ),
    }


TRANSFORMS = {"dins_points": dins_points}
