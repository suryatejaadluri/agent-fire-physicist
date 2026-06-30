#!/usr/bin/env python3
"""Run the GIS Specialist cross-check audit for repository geospatial data."""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path


REPO_AUDIT_SCRIPT = Path(__file__).resolve().with_name("gis_cross_check_audit.py")
WORKSPACE_AUDIT_SCRIPT = (
    Path.home()
    / ".openclaw"
    / "workspace-gis-specialist"
    / "skills"
    / "cross-check-audit"
    / "scripts"
    / "cross_check_audit.py"
)
GEOSPATIAL_EXTS = {".geojson", ".gpkg", ".shp", ".parquet", ".fgb", ".tif", ".tiff", ".img", ".vrt"}


def has_geospatial_inputs(path: Path) -> bool:
    if path.is_file():
        return path.suffix.lower() in GEOSPATIAL_EXTS or path.suffix.lower() == ".json"
    if not path.exists():
        return False
    return any(child.suffix.lower() in GEOSPATIAL_EXTS or child.suffix.lower() == ".json" for child in path.rglob("*"))


def write_smoke_fixture(root: Path) -> tuple[Path, Path]:
    import geopandas as gpd
    import numpy as np
    import rasterio
    from pyproj import Transformer
    from rasterio.transform import from_bounds
    from shapely.geometry import box

    vector_dir = root / "processed"
    raster_dir = root / "external" / "landfire"
    vector_dir.mkdir(parents=True)
    raster_dir.mkdir(parents=True)

    vector_path = vector_dir / "audit_smoke_area.geojson"
    raster_path = raster_dir / "fbfm40.tif"
    lonlat_bounds = (-121.64, 39.74, -121.60, 39.78)
    gdf = gpd.GeoDataFrame({"name": ["audit-smoke"]}, geometry=[box(*lonlat_bounds)], crs="EPSG:4326")
    gdf.to_file(vector_path, driver="GeoJSON")

    transformer = Transformer.from_crs("EPSG:4326", "EPSG:5070", always_xy=True)
    xs = []
    ys = []
    for lon in (lonlat_bounds[0], lonlat_bounds[2]):
        for lat in (lonlat_bounds[1], lonlat_bounds[3]):
            x, y = transformer.transform(lon, lat)
            xs.append(x)
            ys.append(y)
    margin = 2_000
    raster_bounds = (min(xs) - margin, min(ys) - margin, max(xs) + margin, max(ys) + margin)
    data = np.ones((1, 32, 32), dtype=np.uint8)
    with rasterio.open(
        raster_path,
        "w",
        driver="GTiff",
        width=data.shape[2],
        height=data.shape[1],
        count=1,
        dtype=data.dtype,
        crs="EPSG:5070",
        transform=from_bounds(*raster_bounds, width=data.shape[2], height=data.shape[1]),
        nodata=0,
    ) as dst:
        dst.write(data)
    return vector_dir, raster_path


def run_audit(
    audit_script: Path,
    input_path: Path,
    rasters: list[Path],
    output: Path,
    json_output: Path,
    expected_crs: str | None,
) -> int:
    cmd = [
        sys.executable,
        str(audit_script),
        "--input",
        str(input_path),
        "--output",
        str(output),
        "--json-output",
        str(json_output),
    ]
    if expected_crs:
        cmd.extend(["--expected-crs", expected_crs])
    for raster in rasters:
        cmd.extend(["--raster", str(raster)])
    return subprocess.call(cmd)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="data/processed")
    parser.add_argument("--raster", action="append", default=None)
    parser.add_argument("--expected-crs")
    parser.add_argument("--output", default="results/gis_cross_check_audit.md")
    parser.add_argument("--json-output", default="results/gis_cross_check_audit.json")
    parser.add_argument(
        "--no-smoke-fallback",
        action="store_true",
        help="Fail instead of generating a tiny CI fixture when large local GIS data is unavailable.",
    )
    args = parser.parse_args()

    repo = Path(__file__).resolve().parents[1]
    audit_script = REPO_AUDIT_SCRIPT if REPO_AUDIT_SCRIPT.exists() else WORKSPACE_AUDIT_SCRIPT
    input_path = repo / args.input
    raster_args = args.raster or ["data/external/landfire/fbfm40.tif"]
    rasters = [repo / raster for raster in raster_args]
    output = repo / args.output
    json_output = repo / args.json_output

    if has_geospatial_inputs(input_path) and all(raster.exists() for raster in rasters):
        return run_audit(audit_script, input_path, rasters, output, json_output, args.expected_crs)

    if args.no_smoke_fallback:
        missing = [str(path) for path in [input_path, *rasters] if not path.exists()]
        print(f"GIS audit data unavailable: {missing}", file=sys.stderr)
        return 1

    print("Large GIS data unavailable; running generated GIS audit smoke fixture.", file=sys.stderr)
    with tempfile.TemporaryDirectory(prefix="gis-audit-") as temp_dir:
        smoke_input, smoke_raster = write_smoke_fixture(Path(temp_dir))
        return run_audit(audit_script, smoke_input, [smoke_raster], output, json_output, args.expected_crs)


if __name__ == "__main__":
    raise SystemExit(main())
