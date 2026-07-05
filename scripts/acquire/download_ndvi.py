#!/usr/bin/env python3
# ruff: noqa
"""
Download pre-fire NDVI for Camp Fire area from Planetary Computer.
Sentinel-2 L2A, October 2018 (pre-fire, fire started Nov 8 2018).
Mosaics multiple tiles to cover the full bbox.
"""
import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from scripts.acquire._guard import (  # noqa: E402
    add_update_manifest_arg,
    guard_manifest_locked_output,
    resolve_repo_path,
)

# Camp Fire bbox
BBOX = {
    "min_lon": -121.78,
    "min_lat": 39.59,
    "max_lon": -121.35,
    "max_lat": 39.90,
}
bbox_list = [BBOX["min_lon"], BBOX["min_lat"], BBOX["max_lon"], BBOX["max_lat"]]

DEFAULT_OUTPUT_PATH = REPO_ROOT / "derived" / "external" / "ndvi" / "camp_fire_ndvi_pre.tif"
OUTPUT_PATH = DEFAULT_OUTPUT_PATH


def write_ndvi_raster(path, data, *, crs, transform, rasterio_module=None):
    """Write NDVI while preserving missing coverage as explicit nodata."""
    import numpy as np

    if rasterio_module is None:
        import rasterio as rasterio_module

    ndvi = data.astype(np.float32, copy=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio_module.open(
        path, "w",
        driver="GTiff",
        height=ndvi.shape[0], width=ndvi.shape[1],
        count=1, dtype="float32",
        crs=crs, transform=transform,
        nodata=np.nan,
    ) as dst:
        dst.write(ndvi, 1)


def try_planetary_computer(
    output_path=DEFAULT_OUTPUT_PATH,
    *,
    bbox: dict[str, float] | None = None,
    datetime_range: str = "2018-10-01/2018-10-31",
):
    """Download from Planetary Computer STAC API, mosaicking multiple tiles."""
    import numpy as np
    import pystac_client
    import planetary_computer
    import rasterio
    from rasterio.windows import from_bounds
    from rasterio.warp import transform_bounds, reproject, Resampling, calculate_default_transform
    from rasterio.merge import merge
    from rasterio.transform import from_bounds as transform_from_bounds
    import tempfile
    import os

    target_bbox = bbox or BBOX
    target_bbox_list = [
        target_bbox["min_lon"],
        target_bbox["min_lat"],
        target_bbox["max_lon"],
        target_bbox["max_lat"],
    ]

    print("Connecting to Planetary Computer STAC API...")
    catalog = pystac_client.Client.open(
        "https://planetarycomputer.microsoft.com/api/stac/v1",
        modifier=planetary_computer.sign_inplace,
    )

    print(f"Searching for Sentinel-2 L2A scenes: {datetime_range}, cloud cover < 20%...")
    search = catalog.search(
        collections=["sentinel-2-l2a"],
        bbox=target_bbox_list,
        datetime=datetime_range,
        query={"eo:cloud_cover": {"lt": 20}},
    )

    items = list(search.items())
    print(f"Found {len(items)} items total")

    if not items:
        return False

    # Group by tile ID (e.g., 10SEJ, 10TFK) and pick best per tile
    from collections import defaultdict
    tiles = defaultdict(list)
    for item in items:
        # Extract tile from the item ID
        tile_id = item.id.split("_")[-1]  # e.g., T10SEJ -> last part
        # Actually, let's use the grid:code property or just the tile from ID
        mgrs = item.properties.get("s2:mgrs_tile", "unknown")
        tiles[mgrs].append(item)

    print(f"\nTiles covering bbox: {list(tiles.keys())}")

    # For each tile, pick the scene with lowest cloud cover
    best_per_tile = {}
    for tile, tile_items in tiles.items():
        tile_items.sort(key=lambda x: x.properties.get("eo:cloud_cover", 100))
        best = tile_items[0]
        cc = best.properties.get("eo:cloud_cover", "?")
        print(f"  Tile {tile}: using {best.id} (cloud cover: {cc}%)")
        best_per_tile[tile] = best

    # Download each tile's NDVI, reproject to EPSG:4326, and save as temp files
    tmp_files = []
    tmpdir = tempfile.mkdtemp()

    for tile, item in best_per_tile.items():
        print(f"\nProcessing tile {tile}...")
        nir_href = item.assets["B08"].href
        red_href = item.assets["B04"].href

        # Read NIR within bbox
        with rasterio.open(nir_href) as nir_src:
            src_crs = nir_src.crs
            left, bottom, right, top = transform_bounds(
                "EPSG:4326", src_crs,
                target_bbox["min_lon"], target_bbox["min_lat"],
                target_bbox["max_lon"], target_bbox["max_lat"],
            )
            # Clip to source bounds
            sb = nir_src.bounds
            left = max(left, sb.left)
            bottom = max(bottom, sb.bottom)
            right = min(right, sb.right)
            top = min(top, sb.top)

            if left >= right or bottom >= top:
                print(f"  Tile {tile} does not overlap bbox, skipping")
                continue

            window = from_bounds(left, bottom, right, top, transform=nir_src.transform)
            nir = nir_src.read(1, window=window).astype(np.float32)
            nir_transform = nir_src.window_transform(window)
            print(f"  NIR shape: {nir.shape}, range: [{nir.min():.0f}, {nir.max():.0f}]")

        with rasterio.open(red_href) as red_src:
            window = from_bounds(left, bottom, right, top, transform=red_src.transform)
            red = red_src.read(1, window=window).astype(np.float32)
            print(f"  Red shape: {red.shape}, range: [{red.min():.0f}, {red.max():.0f}]")

        # Handle shape mismatch
        if nir.shape != red.shape:
            from scipy.ndimage import zoom
            ratio_h = nir.shape[0] / red.shape[0]
            ratio_w = nir.shape[1] / red.shape[1]
            print(f"  Resampling Red from {red.shape} to {nir.shape}")
            red = zoom(red, (ratio_h, ratio_w), order=1)

        # Compute NDVI
        denom = nir + red
        ndvi = np.where(denom > 0, (nir - red) / denom, np.nan).astype(np.float32)
        print(f"  NDVI range: [{np.nanmin(ndvi):.4f}, {np.nanmax(ndvi):.4f}], mean: {np.nanmean(ndvi):.4f}")

        # Save temp file in native CRS
        tmp_path = os.path.join(tmpdir, f"ndvi_{tile}.tif")
        with rasterio.open(
            tmp_path, "w",
            driver="GTiff",
            height=ndvi.shape[0], width=ndvi.shape[1],
            count=1, dtype="float32",
            crs=src_crs, transform=nir_transform,
            nodata=np.nan,
        ) as dst:
            dst.write(ndvi, 1)
        tmp_files.append(tmp_path)
        print(f"  Saved temp: {tmp_path}")

    if not tmp_files:
        return False

    # Merge all tiles
    print(f"\nMerging {len(tmp_files)} tiles...")
    datasets = [rasterio.open(f) for f in tmp_files]

    if len(datasets) == 1:
        # Single tile: just reproject to 4326
        src = datasets[0]
        dst_crs = "EPSG:4326"
        transform_4326, width_4326, height_4326 = calculate_default_transform(
            src.crs, dst_crs,
            src.width, src.height,
            *src.bounds,
        )
        ndvi_4326 = np.empty((height_4326, width_4326), dtype=np.float32)
        reproject(
            source=src.read(1),
            destination=ndvi_4326,
            src_transform=src.transform,
            src_crs=src.crs,
            dst_transform=transform_4326,
            dst_crs=dst_crs,
            resampling=Resampling.bilinear,
            src_nodata=np.nan,
            dst_nodata=np.nan,
        )
        final_transform = transform_4326
        final_crs = dst_crs
        final_ndvi = ndvi_4326
    else:
        # Merge then reproject
        mosaic, mosaic_transform = merge(datasets, nodata=np.nan)
        mosaic_crs = datasets[0].crs
        ndvi_mosaic = mosaic[0]

        dst_crs = "EPSG:4326"
        transform_4326, width_4326, height_4326 = calculate_default_transform(
            mosaic_crs, dst_crs,
            ndvi_mosaic.shape[1], ndvi_mosaic.shape[0],
            left=mosaic_transform.c,
            bottom=mosaic_transform.f + mosaic_transform.e * ndvi_mosaic.shape[0],
            right=mosaic_transform.c + mosaic_transform.a * ndvi_mosaic.shape[1],
            top=mosaic_transform.f,
        )
        ndvi_4326 = np.empty((height_4326, width_4326), dtype=np.float32)
        reproject(
            source=ndvi_mosaic,
            destination=ndvi_4326,
            src_transform=mosaic_transform,
            src_crs=mosaic_crs,
            dst_transform=transform_4326,
            dst_crs=dst_crs,
            resampling=Resampling.bilinear,
            src_nodata=np.nan,
            dst_nodata=np.nan,
        )
        final_transform = transform_4326
        final_crs = dst_crs
        final_ndvi = ndvi_4326

    for ds in datasets:
        ds.close()

    final_ndvi = final_ndvi.astype(np.float32)

    print(f"Final NDVI shape: {final_ndvi.shape}")
    print(f"Final NDVI range: [{final_ndvi.min():.4f}, {final_ndvi.max():.4f}]")
    print(f"Final NDVI mean: {final_ndvi.mean():.4f}")

    write_ndvi_raster(
        output_path,
        final_ndvi,
        crs=final_crs,
        transform=final_transform,
        rasterio_module=rasterio,
    )

    print(f"\nSaved NDVI to: {output_path}")
    print(f"File size: {output_path.stat().st_size:,} bytes")

    # Cleanup temp files
    import shutil
    shutil.rmtree(tmpdir, ignore_errors=True)

    return True


def verify_raster(path):
    """Verify the output raster is valid."""
    import rasterio
    print(f"\n{'='*60}")
    print(f"VERIFICATION: {path}")
    print(f"{'='*60}")
    with rasterio.open(path) as src:
        data = src.read(1, masked=True)
        print(f"  Shape:      {data.shape}")
        print(f"  CRS:        {src.crs}")
        print(f"  Bounds:     {src.bounds}")
        print(f"  Resolution: {src.res}")
        print(f"  Band count: {src.count}")
        print(f"  Dtype:      {data.dtype}")
        print(f"  NoData:     {src.nodata}")
        print(f"  Min:        {data.min():.4f}")
        print(f"  Max:        {data.max():.4f}")
        print(f"  Mean:       {data.mean():.4f}")
        print(f"  Std:        {data.std():.4f}")

        # NDVI range check
        valid = data.compressed()
        in_range = ((valid >= -1) & (valid <= 1)).sum()
        total = len(valid)
        print(f"  Valid:      {total}/{data.size} ({100*total/data.size:.1f}%)")
        print(f"  In [-1,1]:  {in_range}/{total} ({100*in_range/max(total,1):.1f}%)")

        # Bbox coverage check
        b = src.bounds
        target = getattr(verify_raster, "target_bbox", BBOX)
        covers_lon = b.left <= target["min_lon"] and b.right >= target["max_lon"]
        covers_lat = b.bottom <= target["min_lat"] and b.top >= target["max_lat"]
        print(f"  Covers target lon: {covers_lon} (raster: [{b.left:.4f}, {b.right:.4f}], target: [{target['min_lon']}, {target['max_lon']}])")
        print(f"  Covers target lat: {covers_lat} (raster: [{b.bottom:.4f}, {b.top:.4f}], target: [{target['min_lat']}, {target['max_lat']}])")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="Output GeoTIFF path. Defaults to untracked derived/external/ndvi/.",
    )
    parser.add_argument(
        "--bbox",
        type=float,
        nargs=4,
        metavar=("MIN_LON", "MIN_LAT", "MAX_LON", "MAX_LAT"),
        help="WGS84 bbox. Defaults to Camp Fire bbox.",
    )
    parser.add_argument(
        "--datetime",
        default="2018-10-01/2018-10-31",
        help="STAC datetime range. Defaults to October 2018 for Camp Fire.",
    )
    add_update_manifest_arg(parser)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    output_path = resolve_repo_path(args.output)
    guard_manifest_locked_output(output_path, update_manifest=args.update_manifest)

    target_bbox = BBOX
    if args.bbox:
        target_bbox = {
            "min_lon": args.bbox[0],
            "min_lat": args.bbox[1],
            "max_lon": args.bbox[2],
            "max_lat": args.bbox[3],
        }
    verify_raster.target_bbox = target_bbox

    if output_path.exists():
        print(f"Existing NDVI raster found: {output_path}")
        verify_raster(output_path)
        return 0

    try:
        success = try_planetary_computer(
            output_path,
            bbox=target_bbox,
            datetime_range=args.datetime,
        )
    except Exception as e:
        print(f"\nPlanetary Computer failed: {e}")
        success = False

    if not success:
        print(
            "Planetary Computer NDVI download failed. The old synthetic-NDVI fallback depended "
            "on src.data.fetch_vegetation from the superseded repo and is intentionally not "
            "ported into the R2 data layer."
        )
        return 1

    verify_raster(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
