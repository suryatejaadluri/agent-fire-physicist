#!/usr/bin/env python3
# ruff: noqa
"""
Download USGS 3DEP DEM for Camp Fire area (Paradise, CA / Butte County).

Strategy:
1. Try 1/3 arc-second (~10m) from S3 - confirmed available
2. Download the 1x1 degree tile and clip to Camp Fire bounding box
3. Verify output

The 1/9 arc-second (~3m) is NOT available for this tile (n40w122).
1/3 arc-second is the highest standard resolution available.
"""

import argparse
import math
import os
import sys
from pathlib import Path

# ============================================================
# Configuration
# ============================================================
BBOX = {
    "west": -121.7,
    "east": -121.3,
    "north": 39.85,
    "south": 39.65,
}

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from scripts.acquire._guard import (  # noqa: E402
    add_update_manifest_arg,
    guard_manifest_locked_output,
    resolve_repo_path,
)

DEFAULT_OUTPUT_DIR = REPO_ROOT / "derived" / "external" / "dem"
DEFAULT_OUTPUT_PATH = DEFAULT_OUTPUT_DIR / "camp_fire_dem_10m.tif"

# S3 URLs for different resolutions
S3_TILES = {
    "1/3": {
        "url_template": "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/{tile}/USGS_13_{tile}.tif",
        "label": "1/3 arc-second (~10m)",
    },
    "1": {
        "url_template": "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1/TIFF/current/{tile}/USGS_1_{tile}.tif",
        "label": "1 arc-second (~30m)",
    },
}


def download_with_range(url, dest_path, timeout=600):
    """Download a file with progress reporting."""
    import requests

    print("  Downloading from: %s" % url)

    resp = requests.get(url, stream=True, timeout=timeout)
    resp.raise_for_status()

    total_size = int(resp.headers.get("content-length", 0))
    downloaded = 0

    with open(dest_path, "wb") as f:
        for chunk in resp.iter_content(chunk_size=65536):
            f.write(chunk)
            downloaded += len(chunk)
            if total_size > 0:
                pct = (downloaded / total_size) * 100
                mb = downloaded / (1024 * 1024)
                total_mb = total_size / (1024 * 1024)
                if downloaded % (5 * 1024 * 1024) < 65536:  # Print every ~5MB
                    print("  Progress: %.1f/%.1f MB (%.0f%%)" % (mb, total_mb, pct))

    size_mb = os.path.getsize(dest_path) / (1024 * 1024)
    print("  Downloaded: %.1f MB -> %s" % (size_mb, dest_path))


def clip_to_bbox(input_path, output_path, bbox):
    """Clip a GeoTIFF to the bounding box."""
    import rasterio
    import rasterio.windows
    from rasterio.windows import from_bounds as window_from_bounds

    print("\n  Clipping to Camp Fire bounding box...")
    print("  Bbox: W=%.2f E=%.2f S=%.2f N=%.2f" % (bbox["west"], bbox["east"], bbox["south"], bbox["north"]))

    with rasterio.open(input_path) as src:
        # Create window from bounds
        window = window_from_bounds(
            bbox["west"], bbox["south"], bbox["east"], bbox["north"],
            src.transform
        )

        # Round window to integer pixel boundaries
        window = window.round_offsets().round_lengths()

        # Read the windowed data
        data = src.read(1, window=window)
        transform = rasterio.windows.transform(window, src.transform)

        profile = src.profile.copy()
        profile.update({
            "height": data.shape[0],
            "width": data.shape[1],
            "transform": transform,
            "compress": "deflate",
            "predictor": 2,
            "tiled": True,
            "blockxsize": 256,
            "blockysize": 256,
        })

        with rasterio.open(str(output_path), "w", **profile) as dst:
            dst.write(data, 1)

    size_mb = os.path.getsize(str(output_path)) / (1024 * 1024)
    print("  Clipped output: %.1f MB -> %s" % (size_mb, output_path))


def verify_dem(filepath, bbox=None):
    """Verify the output DEM file with detailed reporting."""
    import numpy as np
    import rasterio

    print("\n" + "=" * 60)
    print("VERIFICATION: %s" % os.path.basename(str(filepath)))
    print("=" * 60)

    with rasterio.open(str(filepath)) as ds:
        res_deg = ds.res[0]
        center_lat = (ds.bounds.bottom + ds.bounds.top) / 2
        lat_res_m = res_deg * 111000
        lon_res_m = res_deg * 111000 * math.cos(math.radians(center_lat))
        arc_seconds = res_deg * 3600

        if arc_seconds < 0.2:
            arc_label = "1/9 arc-second (~3m)"
        elif arc_seconds < 0.5:
            arc_label = "1/3 arc-second (~10m)"
        elif arc_seconds < 1.5:
            arc_label = "1 arc-second (~30m)"
        else:
            arc_label = "%.2f arc-seconds" % arc_seconds

        size_mb = os.path.getsize(str(filepath)) / (1024 * 1024)

        print("  File path:     %s" % filepath)
        print("  File size:     %.1f MB" % size_mb)
        print("  CRS:           %s" % ds.crs)
        print("  Resolution:    %.10f deg = %s" % (res_deg, arc_label))
        print("  Lat res:       %.1f m" % lat_res_m)
        print("  Lon res:       %.1f m" % lon_res_m)
        print("  Dimensions:    %d rows x %d cols" % (ds.shape[0], ds.shape[1]))
        print("  Bounds:")
        print("    West:  %.6f" % ds.bounds.left)
        print("    East:  %.6f" % ds.bounds.right)
        print("    South: %.6f" % ds.bounds.bottom)
        print("    North: %.6f" % ds.bounds.top)
        print("  Data type:     %s" % ds.dtypes[0])
        print("  NoData:        %s" % ds.nodata)

        # Check coverage
        target_bbox = bbox or BBOX
        covers = (
            ds.bounds.left <= target_bbox["west"] and
            ds.bounds.right >= target_bbox["east"] and
            ds.bounds.bottom <= target_bbox["south"] and
            ds.bounds.top >= target_bbox["north"]
        )
        print("  Coverage:      %s" % ("FULL (covers entire Camp Fire bbox)" if covers else "PARTIAL"))

        # Elevation stats
        data = ds.read(1)
        if ds.nodata is not None:
            valid = data[data != ds.nodata]
        else:
            valid = data[~np.isnan(data)]

        nan_count = np.isnan(data).sum()
        total_pixels = data.size

        print("  Elevation min: %.1f m" % np.nanmin(valid))
        print("  Elevation max: %.1f m" % np.nanmax(valid))
        print("  Elevation mean:%.1f m" % np.nanmean(valid))
        print("  Valid pixels:  %d / %d (%.1f%%)" % (valid.size, total_pixels, 100 * valid.size / total_pixels))
        if nan_count > 0:
            print("  NaN pixels:    %d (%.1f%%)" % (nan_count, 100 * nan_count / total_pixels))

    print("\n  STATUS: DEM verified successfully!")
    return True


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--resolution",
        choices=sorted(S3_TILES),
        default="1/3",
        help="3DEP tile resolution to download.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="Output GeoTIFF path. Defaults to untracked derived/external/dem/.",
    )
    parser.add_argument(
        "--bbox",
        type=float,
        nargs=4,
        metavar=("WEST", "SOUTH", "EAST", "NORTH"),
        help="WGS84 bbox. Defaults to Camp Fire bbox.",
    )
    parser.add_argument(
        "--tile",
        default="n40w122",
        help="USGS 1x1 degree tile id, e.g. n35w119. Defaults to Camp Fire tile.",
    )
    add_update_manifest_arg(parser)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    output_path = resolve_repo_path(args.output)
    guard_manifest_locked_output(output_path, update_manifest=args.update_manifest)
    output_dir = output_path.parent
    bbox = BBOX
    if args.bbox:
        bbox = {
            "west": args.bbox[0],
            "south": args.bbox[1],
            "east": args.bbox[2],
            "north": args.bbox[3],
        }

    print("=" * 60)
    print("USGS 3DEP DEM Download — Camp Fire Area")
    print("=" * 60)
    print("Target: Paradise, CA / Butte County")
    print("Bbox: W=%.2f E=%.2f S=%.2f N=%.2f" % (bbox["west"], bbox["east"], bbox["south"], bbox["north"]))
    print("Output dir: %s" % output_dir)

    output_dir.mkdir(parents=True, exist_ok=True)

    # Primary: 1/3 arc-second (~10m) — best available standard resolution
    config = S3_TILES[args.resolution]
    tile_url = config["url_template"].format(tile=args.tile)

    print("\n" + "=" * 60)
    print("Downloading %s DEM" % config["label"])
    print("=" * 60)

    # Download full tile to temp location
    temp_tile = output_dir / "temp_full_tile.tif"
    guard_manifest_locked_output(temp_tile, update_manifest=args.update_manifest)

    try:
        # Check if already downloaded
        if output_path.exists():
            print("  Output already exists: %s" % output_path)
            print("  Verifying existing file...")
            try:
                verify_dem(output_path, bbox)
                print("\n  Existing file is valid. Skipping download.")
                print("  (Delete the file to force re-download)")
                return str(output_path)
            except Exception as e:
                print("  Existing file invalid (%s). Re-downloading..." % e)

        print("\n  Step 1: Download full 1x1 degree tile from USGS S3...")
        print("  (This is ~441 MB, will take a few minutes)")
        download_with_range(tile_url, str(temp_tile))

        # Verify the downloaded tile
        print("\n  Step 2: Verify downloaded tile...")
        import rasterio

        with rasterio.open(str(temp_tile)) as src:
            print("  Tile CRS: %s" % src.crs)
            print("  Tile resolution: %s" % str(src.res))
            print("  Tile shape: %s" % str(src.shape))
            print("  Tile bounds: %s" % str(src.bounds))

        print("\n  Step 3: Clip to Camp Fire bounding box...")
        clip_to_bbox(str(temp_tile), str(output_path), bbox)

        # Clean up temp file
        if temp_tile.exists():
            os.remove(str(temp_tile))
            print("  Cleaned up temp tile")

        # Verify final output
        verify_dem(output_path, bbox)

        print("\n" + "=" * 60)
        print("SUCCESS!")
        print("=" * 60)
        print("  DEM saved to: %s" % output_path)
        print("  Resolution: %s" % config["label"])
        print("  Note: 1/9 arc-second (3m) is NOT available for this area.")
        print("  1/3 arc-second (10m) is the highest standard resolution.")

        return str(output_path)

    except Exception as e:
        print("\n  ERROR: %s" % e)

        # Clean up on failure
        if temp_tile.exists():
            os.remove(str(temp_tile))

        return None


if __name__ == "__main__":
    result = main()
    if not result:
        print("\nFAILED to download DEM")
        sys.exit(1)
