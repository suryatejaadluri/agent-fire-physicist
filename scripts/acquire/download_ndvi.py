#!/usr/bin/env python3
"""Download pre-fire Sentinel-2 NDVI for the Camp Fire area."""

from __future__ import annotations

import shutil
import tempfile
from collections import defaultdict
from pathlib import Path

import numpy as np


REPO_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_PATH = REPO_ROOT / "data" / "external" / "ndvi" / "camp_fire_ndvi_pre.tif"
BBOX = {
    "min_lon": -121.78,
    "min_lat": 39.59,
    "max_lon": -121.35,
    "max_lat": 39.90,
}
BBOX_LIST = [BBOX["min_lon"], BBOX["min_lat"], BBOX["max_lon"], BBOX["max_lat"]]


def search_items():
    import planetary_computer
    import pystac_client

    catalog = pystac_client.Client.open(
        "https://planetarycomputer.microsoft.com/api/stac/v1",
        modifier=planetary_computer.sign_inplace,
    )
    search = catalog.search(
        collections=["sentinel-2-l2a"],
        bbox=BBOX_LIST,
        datetime="2018-10-01/2018-10-31",
        query={"eo:cloud_cover": {"lt": 20}},
    )
    return list(search.items())


def best_item_per_tile(items):
    tiles = defaultdict(list)
    for item in items:
        tiles[item.properties.get("s2:mgrs_tile", "unknown")].append(item)
    best = {}
    for tile, tile_items in tiles.items():
        tile_items.sort(key=lambda item: item.properties.get("eo:cloud_cover", 100))
        best[tile] = tile_items[0]
    return best


def write_tile_ndvi(item, tile: str, tmpdir: Path) -> Path | None:
    import rasterio
    from rasterio.windows import from_bounds
    from rasterio.warp import transform_bounds

    nir_href = item.assets["B08"].href
    red_href = item.assets["B04"].href
    with rasterio.open(nir_href) as nir_src:
        left, bottom, right, top = transform_bounds("EPSG:4326", nir_src.crs, *BBOX_LIST)
        left = max(left, nir_src.bounds.left)
        bottom = max(bottom, nir_src.bounds.bottom)
        right = min(right, nir_src.bounds.right)
        top = min(top, nir_src.bounds.top)
        if left >= right or bottom >= top:
            return None
        window = from_bounds(left, bottom, right, top, transform=nir_src.transform)
        nir = nir_src.read(1, window=window).astype(np.float32)
        transform = nir_src.window_transform(window)
        src_crs = nir_src.crs

    with rasterio.open(red_href) as red_src:
        window = from_bounds(left, bottom, right, top, transform=red_src.transform)
        red = red_src.read(1, window=window).astype(np.float32)

    if nir.shape != red.shape:
        from scipy.ndimage import zoom

        red = zoom(red, (nir.shape[0] / red.shape[0], nir.shape[1] / red.shape[1]), order=1)

    denominator = nir + red
    ndvi = np.where(denominator > 0, (nir - red) / denominator, np.nan).astype(np.float32)
    output = tmpdir / f"ndvi_{tile}.tif"
    with rasterio.open(
        output,
        "w",
        driver="GTiff",
        height=ndvi.shape[0],
        width=ndvi.shape[1],
        count=1,
        dtype="float32",
        crs=src_crs,
        transform=transform,
        nodata=np.nan,
    ) as dst:
        dst.write(ndvi, 1)
    return output


def merge_and_write(paths: list[Path]) -> None:
    import rasterio
    from rasterio.merge import merge
    from rasterio.warp import Resampling, calculate_default_transform, reproject

    datasets = [rasterio.open(path) for path in paths]
    try:
        mosaic, mosaic_transform = merge(datasets, nodata=np.nan)
        source = datasets[0]
        destination_crs = "EPSG:4326"
        transform, width, height = calculate_default_transform(
            source.crs,
            destination_crs,
            mosaic.shape[2],
            mosaic.shape[1],
            left=mosaic_transform.c,
            bottom=mosaic_transform.f + mosaic_transform.e * mosaic.shape[1],
            right=mosaic_transform.c + mosaic_transform.a * mosaic.shape[2],
            top=mosaic_transform.f,
        )
        output_data = np.empty((height, width), dtype=np.float32)
        reproject(
            source=mosaic[0],
            destination=output_data,
            src_transform=mosaic_transform,
            src_crs=source.crs,
            dst_transform=transform,
            dst_crs=destination_crs,
            resampling=Resampling.bilinear,
            src_nodata=np.nan,
            dst_nodata=np.nan,
        )
    finally:
        for dataset in datasets:
            dataset.close()

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    output_data = np.where(np.isnan(output_data), 0.0, output_data).astype(np.float32)
    with rasterio.open(
        OUTPUT_PATH,
        "w",
        driver="GTiff",
        height=output_data.shape[0],
        width=output_data.shape[1],
        count=1,
        dtype="float32",
        crs=destination_crs,
        transform=transform,
    ) as dst:
        dst.write(output_data, 1)


def main() -> int:
    items = search_items()
    if not items:
        raise RuntimeError("No Sentinel-2 L2A items found for October 2018")

    tmpdir = Path(tempfile.mkdtemp())
    try:
        tile_paths = [
            path
            for tile, item in best_item_per_tile(items).items()
            if (path := write_tile_ndvi(item, tile, tmpdir)) is not None
        ]
        if not tile_paths:
            raise RuntimeError("No Sentinel-2 tiles overlapped the Camp Fire bbox")
        merge_and_write(tile_paths)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    print(f"saved {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
