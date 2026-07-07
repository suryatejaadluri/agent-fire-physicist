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


def damage_points(
    raw_geojson: Path,
    output: Path,
    *,
    bbox: tuple[float, float, float, float],
    params: Mapping[str, Any],
) -> dict[str, Any]:
    """Generalized damage-label extraction for non-DINS assessment layers (P2).

    The Marshall drill's harvest: Boulder County (FID/damage points) and FEMA
    (BUILD_ID/DewDamageClass polygons) carry the same information as DINS
    under different schemas. The plan pins the field mapping and the exact
    destroyed/excluded vocabularies; nothing is inferred from the data. The
    output mirrors ``DINS_POINT_FIELDS`` so every damage-label CSV in a pack
    has one shape. Point features use their coordinates; polygon features use
    the shapely centroid — deterministic either way.
    """

    fire_key = params.get("fire")
    id_field = params.get("id_field")
    damage_field = params.get("damage_field")
    destroyed_values = params.get("destroyed_values")
    if not fire_key or not id_field or not damage_field or not destroyed_values:
        raise TransformError(
            "damage_points needs params.fire, params.id_field, params.damage_field, "
            "and params.destroyed_values"
        )
    globalid_field = params.get("globalid_field")
    excluded_values = {str(v) for v in params.get("exclude_values", [])}
    destroyed = {str(v) for v in destroyed_values}

    try:
        data = json.loads(raw_geojson.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise TransformError(f"cannot read damage raw geojson {raw_geojson}: {exc}") from exc

    rows: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    min_lon, min_lat, max_lon, max_lat = bbox
    for feature in data.get("features", []):
        props = feature.get("properties") or {}
        geom = feature.get("geometry") or {}
        source_id = props.get(id_field)
        lonlat = _feature_lonlat(geom)
        if lonlat is None:
            excluded.append({"id": source_id, "reason": "missing/unsupported geometry"})
            continue
        lon, lat = lonlat
        if not (min_lon <= lon <= max_lon and min_lat <= lat <= max_lat):
            excluded.append({"id": source_id, "reason": "outside bbox", "lon": lon, "lat": lat})
            continue
        raw_label = props.get(damage_field)
        label_text = "" if raw_label is None else str(raw_label).strip()
        if (
            not label_text
            or label_text.lower() in {"null", "unknown"}
            or label_text in excluded_values
        ):
            excluded.append({"id": source_id, "reason": "missing/excluded damage label"})
            continue
        rows.append(
            {
                "fire": fire_key,
                "source_objectid": source_id,
                "source_globalid": None if globalid_field is None else props.get(globalid_field),
                "lon": lon,
                "lat": lat,
                "damage_label": label_text,
                "is_destroyed": int(label_text in destroyed),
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
        "destroyed_count": sum(row["is_destroyed"] for row in rows),
        "excluded_count": len(excluded),
        "excluded_sample": excluded[:200],
        "bbox_wgs84": list(bbox),
        "field_mapping": {
            "id_field": id_field,
            "globalid_field": globalid_field,
            "damage_field": damage_field,
            "destroyed_values": sorted(destroyed),
            "exclude_values": sorted(excluded_values),
        },
        "leakage_rule": (
            "Damage classes are retained only as evaluation labels damage_label/"
            "is_destroyed; they are not passed to any scoring input path."
        ),
    }


def _feature_lonlat(geom: Mapping[str, Any]) -> tuple[float, float] | None:
    """Deterministic label point: Point coords, or the polygon centroid."""

    kind = geom.get("type")
    coords = geom.get("coordinates")
    if not coords:
        return None
    if kind == "Point":
        if len(coords) < 2:
            return None
        return float(coords[0]), float(coords[1])
    if kind in ("Polygon", "MultiPolygon"):
        from shapely.geometry import shape

        try:
            centroid = shape(geom).centroid
        except Exception:  # noqa: BLE001 - counted by the caller, not raised
            return None
        if centroid.is_empty:
            return None
        return float(centroid.x), float(centroid.y)
    return None


def geojson_zip_clip(
    raw_zip: Path,
    output: Path,
    *,
    bbox: tuple[float, float, float, float],
    params: Mapping[str, Any],
) -> dict[str, Any]:
    """Extract one GeoJSON member from a fetched zip and clip it to the bbox.

    P2 harvest for statewide building-footprint archives (Microsoft US
    Building Footprints ships one FeatureCollection per state). A feature is
    kept when its coordinate envelope intersects the request bbox — pure
    arithmetic, no simplification, features unmodified. Output is written
    deterministically (sorted keys, compact separators).
    """

    import zipfile

    member = params.get("member")
    if not member:
        raise TransformError("geojson_zip_clip needs params.member (zip member name)")
    try:
        with zipfile.ZipFile(raw_zip) as archive, archive.open(str(member)) as handle:
            data = json.load(handle)
    except (OSError, KeyError, zipfile.BadZipFile, json.JSONDecodeError) as exc:
        raise TransformError(f"cannot read {member!r} from {raw_zip}: {exc}") from exc

    features = data.get("features")
    if data.get("type") != "FeatureCollection" or not isinstance(features, list):
        raise TransformError(f"{member!r} is not a GeoJSON FeatureCollection")

    min_lon, min_lat, max_lon, max_lat = bbox
    kept = []
    for feature in features:
        envelope = _coords_envelope((feature.get("geometry") or {}).get("coordinates"))
        if envelope is None:
            continue
        if (
            envelope[0] <= max_lon
            and envelope[2] >= min_lon
            and envelope[1] <= max_lat
            and envelope[3] >= min_lat
        ):
            kept.append(feature)

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(
            {"type": "FeatureCollection", "features": kept},
            sort_keys=True,
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )
    return {
        "member": str(member),
        "input_features": len(features),
        "kept_features": len(kept),
        "bbox_wgs84": list(bbox),
    }


def _coords_envelope(coords: Any) -> tuple[float, float, float, float] | None:
    """(min_lon, min_lat, max_lon, max_lat) over any GeoJSON coordinate nesting."""

    if coords is None:
        return None
    if (
        isinstance(coords, (list, tuple))
        and len(coords) >= 2
        and all(isinstance(v, (int, float)) for v in coords[:2])
    ):
        lon, lat = float(coords[0]), float(coords[1])
        return lon, lat, lon, lat
    if isinstance(coords, (list, tuple)):
        envelopes = [e for e in (_coords_envelope(part) for part in coords) if e is not None]
        if not envelopes:
            return None
        return (
            min(e[0] for e in envelopes),
            min(e[1] for e in envelopes),
            max(e[2] for e in envelopes),
            max(e[3] for e in envelopes),
        )
    return None


TRANSFORMS = {
    "dins_points": dins_points,
    "damage_points": damage_points,
    "geojson_zip_clip": geojson_zip_clip,
}
