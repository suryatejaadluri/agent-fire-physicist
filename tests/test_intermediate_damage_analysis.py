from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "analyze_intermediate_damage.py"


def locked_data_dir() -> Path:
    return Path(os.environ.get("DATA_DIR", ROOT / "data"))


def full_intermediate_inputs_available() -> bool:
    data_dir = locked_data_dir()
    required = [
        data_dir / "raw" / "camp_fire_full_with_addresses.csv",
        data_dir / "processed" / "camp_fire_final.geojson",
        data_dir / "external" / "dem" / "paradise_dem_3dep.tif",
        data_dir / "external" / "landfire" / "fbfm40.tif",
        data_dir / "external" / "nlcd" / "tree_canopy_cover.tif",
        data_dir / "external" / "ndvi" / "camp_fire_ndvi_pre.tif",
    ]
    return all(path.exists() for path in required)


@pytest.mark.skipif(
    not full_intermediate_inputs_available(),
    reason="locked Camp Fire data and rasters are absent",
)
def test_intermediate_damage_analysis_smoke_receipt_schema(tmp_path: Path) -> None:
    receipt = tmp_path / "intermediate_damage_receipt.json"
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--data-dir",
            str(locked_data_dir()),
            "--max-records",
            "50",
            "--receipt",
            str(receipt),
        ],
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )

    assert result.returncode == 0, result.stdout
    data = json.loads(receipt.read_text(encoding="utf-8"))

    assert data["schema_version"] == 1
    assert data["analysis"] == "satellite_blind_spot_intermediate_damage"
    assert data["inputs"]["dins"]["manifest_path"] == "data/raw/camp_fire_full_with_addresses.csv"
    assert data["exclusion"]["expected_documented_count"] == 29
    assert isinstance(data["class_distribution"], list)
    assert data["metrics"]["score_column"] == "intensity_score"
    assert "intermediate_vs_no_damage_non_destroyed_auc" in data["metrics"]
    assert "spearman_intermediate_classes_only" in data["metrics"]
    assert isinstance(data["component_metrics"], list)
    assert {"distance", "vegetation_canopy"} <= {
        row["component"] for row in data["component_metrics"]
    }
