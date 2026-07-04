from __future__ import annotations

from pathlib import Path

import pytest

from scripts.validate_la_fires import forbidden_engine_columns, load_points


def test_la_forbidden_engine_columns_detect_post_fire_fields() -> None:
    offenders = forbidden_engine_columns(
        [
            "lon",
            "lat",
            "DAMAGE",
            "inspection_status",
            "burn_severity",
            "STRUCTURETYPE",
        ]
    )

    assert "DAMAGE" in offenders
    assert "inspection_status" in offenders
    assert "burn_severity" in offenders
    assert "STRUCTURETYPE" in offenders


def test_la_loader_rejects_mixed_fire_records(tmp_path: Path) -> None:
    points = tmp_path / "points.csv"
    points.write_text(
        "\n".join(
            [
                "fire,source_objectid,source_globalid,lon,lat,damage_label,is_destroyed",
                "palisades,1,a,-118.60,34.04,Destroyed (>50%),1",
                "eaton,2,b,-118.59,34.04,No Damage,0",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="not labeled palisades"):
        load_points(points, "palisades")


def test_la_loader_excludes_out_of_scope_records(tmp_path: Path) -> None:
    points = tmp_path / "points.csv"
    points.write_text(
        "\n".join(
            [
                "fire,source_objectid,source_globalid,lon,lat,damage_label,is_destroyed",
                "palisades,1,a,-118.60,34.04,Destroyed (>50%),1",
                "palisades,2,b,-121.00,39.00,No Damage,0",
                "palisades,3,c,-118.61,34.05,No Damage,0",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    parcels, labels, exclusions = load_points(points, "palisades")

    assert len(parcels) == 2
    assert labels.tolist() == [1.0, 0.0]
    assert len(exclusions) == 1
    assert exclusions[0]["source_objectid"] == 2
