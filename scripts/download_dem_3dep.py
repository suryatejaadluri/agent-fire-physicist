#!/usr/bin/env python3
"""
Download USGS 3DEP DEM for Camp Fire area (Paradise, CA / Butte County).

Strategy:
1. Try 1/3 arc-second (~10m) from S3 - confirmed available
2. Download the 1x1 degree tile and clip to Camp Fire bounding box
3. Verify output

The 1/9 arc-second (~3m) is NOT available for this tile (n40w122).
1/3 arc-second is the highest standard resolution available.
"""

import os
import sys
import math
import shutil
import tempfile
from pathlib import Path

try:
    import requests
except ImportError:
    print("ERROR: requests not installed")
    sys.exit(1)

try:
    import rasterio
    from rasterio.windows import from_bounds as window_from_bounds
    import rasterio.windows
except ImportError:
    print("ERROR: rasterio not installed. Run: pip3 install rasterio")
    sys.exit(1)

try:
    import numpy as np
except ImportError:
    print("ERROR: numpy not installed. Run: pip3 install numpy")
    sys.exit(1)

# ============================================================
# Configuration
# ============================================================
BBOX = {
    "west": -121.7,
    "east": -121.3,
    "north": 39.85,
    "south": 39.65,
}

REPO_ROOT = Path("/Users/jarvis-ops/geoai-triage")
OUTPUT_DIR = REPO_ROOT / "data" / "external" / "dem"

# S3 URLs for different resolutions
S3_TILES = {
    "1/3": {
        "url": "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/n40w122/USGS_13_n40w122.tif",
        "label": "1/3 arc-second (~10m)",
        "output": OUTPUT_DIR / "camp_fire_dem_10m.tif",
    },
    "1": {
        "url": "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1/TIFF/current/n40w122/USGS_1_n40w122.tif",
        "label": "1 arc-second (~30m)",
        "output": OUTPUT_DIR / "camp_fire_dem_30m.tif",
    },
}


def download_with_range(url, dest_path, timeout=600):
    """Download a file with progress reporting."""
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


def verify_dem(filepath):
    """Verify the output DEM file with detailed reporting."""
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
        covers = (
            ds.bounds.left <= BBOX["west"] and
            ds.bounds.right >= BBOX["east"] and
            ds.bounds.bottom <= BBOX["south"] and
            ds.bounds.top >= BBOX["north"]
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


def main():
    print("=" * 60)
    print("USGS 3DEP DEM Download — Camp Fire Area")
    print("=" * 60)
    print("Target: Paradise, CA / Butte County")
    print("Bbox: W=%.2f E=%.2f S=%.2f N=%.2f" % (BBOX["west"], BBOX["east"], BBOX["south"], BBOX["north"]))
    print("Output dir: %s" % OUTPUT_DIR)
    
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    # Primary: 1/3 arc-second (~10m) — best available standard resolution
    config = S3_TILES["1/3"]
    output_path = config["output"]
    
    print("\n" + "=" * 60)
    print("Downloading %s DEM" % config["label"])
    print("=" * 60)
    
    # Download full tile to temp location
    temp_tile = OUTPUT_DIR / "temp_full_tile.tif"
    
    try:
        # Check if already downloaded
        if output_path.exists():
            print("  Output already exists: %s" % output_path)
            print("  Verifying existing file...")
            try:
                verify_dem(output_path)
                print("\n  Existing file is valid. Skipping download.")
                print("  (Delete the file to force re-download)")
                return str(output_path)
            except Exception as e:
                print("  Existing file invalid (%s). Re-downloading..." % e)
        
        print("\n  Step 1: Download full 1x1 degree tile from USGS S3...")
        print("  (This is ~441 MB, will take a few minutes)")
        download_with_range(config["url"], str(temp_tile))
        
        # Verify the downloaded tile
        print("\n  Step 2: Verify downloaded tile...")
        with rasterio.open(str(temp_tile)) as src:
            print("  Tile CRS: %s" % src.crs)
            print("  Tile resolution: %s" % str(src.res))
            print("  Tile shape: %s" % str(src.shape))
            print("  Tile bounds: %s" % str(src.bounds))
        
        print("\n  Step 3: Clip to Camp Fire bounding box...")
        clip_to_bbox(str(temp_tile), str(output_path), BBOX)
        
        # Clean up temp file
        if temp_tile.exists():
            os.remove(str(temp_tile))
            print("  Cleaned up temp tile")
        
        # Verify final output
        verify_dem(output_path)
        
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
        import traceback
        traceback.print_exc()
        
        # Clean up on failure
        if temp_tile.exists():
            os.remove(str(temp_tile))
        
        return None


if __name__ == "__main__":
    result = main()
    if not result:
        print("\nFAILED to download DEM")
        sys.exit(1)
