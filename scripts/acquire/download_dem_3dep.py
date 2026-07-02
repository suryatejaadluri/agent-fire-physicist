#!/usr/bin/env python3
"""Download and clip the USGS 3DEP DEM tile for the Camp Fire area."""

from __future__ import annotations

import math
import os
from pathlib import Path

import numpy as np
import rasterio
import rasterio.windows
import requests
from rasterio.windows import from_bounds as window_from_bounds


REPO_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = REPO_ROOT / "data" / "external" / "dem"
BBOX = {
    "west": -121.7,
    "east": -121.3,
    "north": 39.85,
    "south": 39.65,
}
S3_TILE_URL = (
    "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/"
    "n40w122/USGS_13_n40w122.tif"
)
OUTPUT_PATH = OUTPUT_DIR / "camp_fire_dem_10m.tif"


def download(url: str, destination: Path) -> None:
    with requests.get(url, stream=True, timeout=600) as response:
        response.raise_for_status()
        with destination.open("wb") as handle:
            for chunk in response.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    handle.write(chunk)


def clip_to_bbox(input_path: Path, output_path: Path) -> None:
    with rasterio.open(input_path) as src:
        window = window_from_bounds(
            BBOX["west"],
            BBOX["south"],
            BBOX["east"],
            BBOX["north"],
            src.transform,
        )
        window = window.round_offsets().round_lengths()
        data = src.read(1, window=window)
        transform = rasterio.windows.transform(window, src.transform)
        profile = src.profile.copy()
        profile.update(
            {
                "height": data.shape[0],
                "width": data.shape[1],
                "transform": transform,
                "compress": "deflate",
                "predictor": 2,
                "tiled": True,
                "blockxsize": 256,
                "blockysize": 256,
            }
        )
        with rasterio.open(output_path, "w", **profile) as dst:
            dst.write(data, 1)


def verify(path: Path) -> None:
    with rasterio.open(path) as dataset:
        data = dataset.read(1)
        valid = data[data != dataset.nodata] if dataset.nodata is not None else data[~np.isnan(data)]
        center_lat = (dataset.bounds.bottom + dataset.bounds.top) / 2
        lon_res_m = dataset.res[0] * 111000 * math.cos(math.radians(center_lat))
        print(f"path={path}")
        print(f"crs={dataset.crs}")
        print(f"shape={dataset.shape}")
        print(f"lon_resolution_m={lon_res_m:.1f}")
        print(f"min_m={np.nanmin(valid):.1f}")
        print(f"max_m={np.nanmax(valid):.1f}")


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if OUTPUT_PATH.exists():
        verify(OUTPUT_PATH)
        return 0

    temp_tile = OUTPUT_DIR / "temp_full_tile.tif"
    try:
        download(S3_TILE_URL, temp_tile)
        clip_to_bbox(temp_tile, OUTPUT_PATH)
    finally:
        if temp_tile.exists():
            os.remove(temp_tile)

    verify(OUTPUT_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
