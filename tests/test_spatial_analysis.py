from __future__ import annotations

import json
from pathlib import Path

import pytest
from shapely.geometry import Polygon, mapping

from src.spatial.analysis import load_fire_perimeter


def _write_feature_collection(path: Path, polygons: list[Polygon]) -> None:
    path.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {},
                        "geometry": mapping(polygon),
                    }
                    for polygon in polygons
                ],
            }
        ),
        encoding="utf-8",
    )


def test_load_fire_perimeter_unions_all_features(tmp_path: Path) -> None:
    path = tmp_path / "multi.geojson"
    first = Polygon(
        [
            (-121.70, 39.70),
            (-121.69, 39.70),
            (-121.69, 39.71),
            (-121.70, 39.71),
            (-121.70, 39.70),
        ]
    )
    second = Polygon(
        [
            (-121.68, 39.70),
            (-121.67, 39.70),
            (-121.67, 39.71),
            (-121.68, 39.71),
            (-121.68, 39.70),
        ]
    )
    _write_feature_collection(path, [first, second])

    perimeter = load_fire_perimeter(path)

    assert perimeter.contains(first.centroid)
    assert perimeter.contains(second.centroid)


def test_load_fire_perimeter_rejects_wrong_fire_bounds(tmp_path: Path) -> None:
    path = tmp_path / "wrong_fire.geojson"
    wrong_fire = Polygon(
        [
            (-123.10, 41.70),
            (-123.00, 41.70),
            (-123.00, 41.80),
            (-123.10, 41.80),
            (-123.10, 41.70),
        ]
    )
    _write_feature_collection(path, [wrong_fire])

    with pytest.raises(ValueError, match="expected Camp Fire bounds"):
        load_fire_perimeter(path)


def test_load_fire_perimeter_accepts_explicit_fire_bounds(tmp_path: Path) -> None:
    path = tmp_path / "palisades.geojson"
    palisades = Polygon(
        [
            (-118.60, 34.04),
            (-118.59, 34.04),
            (-118.59, 34.05),
            (-118.60, 34.05),
            (-118.60, 34.04),
        ]
    )
    _write_feature_collection(path, [palisades])

    perimeter = load_fire_perimeter(
        path,
        expected_bounds=(-118.75, 33.98, -118.40, 34.13),
        expected_name="Palisades Fire",
    )

    assert perimeter.contains(palisades.centroid)
