"""STAC connector (ADR-002 decision 8: lands in P2, alongside NDVI data).

Transport plus the exact deterministic NDVI derivation extracted from the
proven ``scripts/acquire/download_ndvi.py`` (extracted, never imported —
ADR-001 decision 4): search the Planetary Computer STAC API, pick the
lowest-cloud scene per MGRS tile, windowed-read the B04/B08 cloud-optimized
GeoTIFFs inside the request bbox, compute NDVI, mosaic, and reproject to
EPSG:4326. Band math rides in the connector because the harvested script's
output artifact IS the NDVI raster; the selection rule and the math are pure
functions pinned by offline tests.

Temporal proof: Sentinel-2 product ids bake the L2A production datetime into
their last component (``..._T13TDE_20211205T043411`` produced 2021-12-05).
The connector reports the LATEST production datetime across selected items
as ``version_published``; the executor feeds it to the temporal law. Where
an id does not parse, no date is invented — the class degrades to
``post_event_evaluation_only`` (honesty over convenience).
"""

from __future__ import annotations

import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from src.fetch.connectors import ConnectorError, SourceUnavailable
from src.fetch.types import SourceSpec

# The harvested script filtered at 20% cloud cover; plans may override.
DEFAULT_CLOUD_COVER_LT = 20.0

_PRODUCTION_STAMP = re.compile(r"_(\d{8}T\d{6})$")


def production_datetime_from_id(item_id: str) -> datetime | None:
    """L2A production datetime from the product id's trailing stamp, UTC.

    ``S2A_MSIL2A_20211204T174721_R098_T13TDE_20211205T043411`` ->
    2021-12-05T04:34:11+00:00. Returns None (never a guess) when the id does
    not carry the stamp.
    """

    match = _PRODUCTION_STAMP.search(item_id)
    if match is None:
        return None
    try:
        parsed = datetime.strptime(match.group(1), "%Y%m%dT%H%M%S")
    except ValueError:
        return None
    return parsed.replace(tzinfo=timezone.utc)


def select_best_per_tile(items: Sequence[Any]) -> list[Any]:
    """Lowest cloud cover per MGRS tile; ties break on the lexicographic id.

    The harvested script's grouping made deterministic: tiles are emitted in
    sorted order, and equal cloud covers cannot flap between runs.
    """

    tiles: dict[str, list[Any]] = {}
    for item in items:
        tile = str(item.properties.get("s2:mgrs_tile", "unknown"))
        tiles.setdefault(tile, []).append(item)
    selected = []
    for tile in sorted(tiles):
        candidates = sorted(
            tiles[tile],
            key=lambda it: (float(it.properties.get("eo:cloud_cover", 100.0)), it.id),
        )
        selected.append(candidates[0])
    return selected


def compute_ndvi(nir: Any, red: Any) -> Any:
    """(NIR - Red) / (NIR + Red) as float32; zero denominators become NaN."""

    import numpy as np

    nir32 = nir.astype(np.float32, copy=False)
    red32 = red.astype(np.float32, copy=False)
    denom = nir32 + red32
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(denom > 0, (nir32 - red32) / denom, np.nan).astype(np.float32)


def _read_band_window(href: str, bbox_wgs84: tuple[float, float, float, float]) -> tuple[Any, Any, Any] | None:
    """Windowed read of one COG inside the WGS84 bbox: (array, transform, crs)."""

    import rasterio
    from rasterio.warp import transform_bounds
    from rasterio.windows import from_bounds

    with rasterio.open(href) as src:
        left, bottom, right, top = transform_bounds(
            "EPSG:4326", src.crs, bbox_wgs84[0], bbox_wgs84[1], bbox_wgs84[2], bbox_wgs84[3]
        )
        bounds = src.bounds
        left, bottom = max(left, bounds.left), max(bottom, bounds.bottom)
        right, top = min(right, bounds.right), min(top, bounds.top)
        if left >= right or bottom >= top:
            return None
        window = from_bounds(left, bottom, right, top, transform=src.transform)
        data = src.read(1, window=window)
        return data, src.window_transform(window), src.crs


def _write_float32(path: Path, data: Any, *, crs: Any, transform: Any) -> None:
    import numpy as np
    import rasterio

    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=data.shape[0],
        width=data.shape[1],
        count=1,
        dtype="float32",
        crs=crs,
        transform=transform,
        nodata=np.nan,
    ) as dst:
        dst.write(data, 1)


def _reproject_to_wgs84(data: Any, *, src_crs: Any, src_transform: Any) -> tuple[Any, Any]:
    import numpy as np
    from rasterio.transform import array_bounds
    from rasterio.warp import Resampling, calculate_default_transform, reproject

    left, bottom, right, top = array_bounds(data.shape[0], data.shape[1], src_transform)
    dst_transform, width, height = calculate_default_transform(
        src_crs, "EPSG:4326", data.shape[1], data.shape[0], left, bottom, right, top
    )
    destination = np.full((height, width), np.nan, dtype=np.float32)
    reproject(
        source=data,
        destination=destination,
        src_transform=src_transform,
        src_crs=src_crs,
        dst_transform=dst_transform,
        dst_crs="EPSG:4326",
        resampling=Resampling.bilinear,
        src_nodata=np.nan,
        dst_nodata=np.nan,
    )
    return destination, dst_transform


def fetch_ndvi(
    spec: SourceSpec,
    *,
    bbox: tuple[float, float, float, float],
    fetch: Mapping[str, Any],
    out_path: Path,
) -> dict[str, Any]:
    """Search, select, derive, and write the NDVI raster; return provenance facts.

    The returned mapping carries the exact search+selection provenance an
    acquisition receipt needs, including ``version_published`` (latest L2A
    production datetime across selected items, or None when unparseable).
    """

    import planetary_computer
    import pystac_client
    import rasterio
    from rasterio.merge import merge

    collection = str(fetch["collection"])
    datetime_range = str(fetch["datetime"])
    cloud_lt = float(fetch.get("cloud_cover_lt", DEFAULT_CLOUD_COVER_LT))

    endpoint = spec.render_endpoint(None)
    try:
        catalog = pystac_client.Client.open(endpoint, modifier=planetary_computer.sign_inplace)
        search = catalog.search(
            collections=[collection],
            bbox=list(bbox),
            datetime=datetime_range,
            query={"eo:cloud_cover": {"lt": cloud_lt}},
        )
        items = list(search.items())
    except Exception as exc:  # noqa: BLE001 - typed refusal, executor records it
        raise SourceUnavailable(f"{endpoint}: {type(exc).__name__}: {exc}") from exc
    if not items:
        raise ConnectorError(
            f"{endpoint}: zero {collection} items for {datetime_range} "
            f"cloud<{cloud_lt} over bbox {bbox}"
        )

    selected = select_best_per_tile(items)
    production_dates = [production_datetime_from_id(item.id) for item in selected]
    version_published = (
        max(d for d in production_dates if d is not None)
        if any(d is not None for d in production_dates)
        else None
    )

    tile_rasters: list[Path] = []
    with tempfile.TemporaryDirectory() as tmpdir:
        for item in selected:
            try:
                nir_read = _read_band_window(item.assets["B08"].href, bbox)
                red_read = _read_band_window(item.assets["B04"].href, bbox)
            except Exception as exc:  # noqa: BLE001 - typed refusal
                raise SourceUnavailable(f"{item.id}: {type(exc).__name__}: {exc}") from exc
            if nir_read is None or red_read is None:
                continue
            nir, transform, crs = nir_read
            red = red_read[0]
            if nir.shape != red.shape:
                raise ConnectorError(
                    f"{item.id}: B08 window {nir.shape} != B04 window {red.shape}; "
                    "refusing to resample bands against each other"
                )
            tile_path = Path(tmpdir) / f"ndvi_{item.id}.tif"
            _write_float32(tile_path, compute_ndvi(nir, red), crs=crs, transform=transform)
            tile_rasters.append(tile_path)

        if not tile_rasters:
            raise ConnectorError(f"{endpoint}: no selected item overlaps bbox {bbox}")

        if len(tile_rasters) == 1:
            with rasterio.open(tile_rasters[0]) as src:
                mosaic, mosaic_transform, mosaic_crs = src.read(1), src.transform, src.crs
        else:
            import numpy as np

            datasets = [rasterio.open(path) for path in tile_rasters]
            try:
                stacked, mosaic_transform = merge(datasets, nodata=np.nan)
                mosaic = stacked[0]
                mosaic_crs = datasets[0].crs
            finally:
                for dataset in datasets:
                    dataset.close()

        wgs84, wgs84_transform = _reproject_to_wgs84(
            mosaic, src_crs=mosaic_crs, src_transform=mosaic_transform
        )
        _write_float32(out_path, wgs84, crs="EPSG:4326", transform=wgs84_transform)

    return {
        "endpoint": endpoint,
        "collection": collection,
        "datetime": datetime_range,
        "cloud_cover_lt": cloud_lt,
        "items_found": len(items),
        "items_selected": [item.id for item in selected],
        "cloud_cover_selected": [
            float(item.properties.get("eo:cloud_cover", -1.0)) for item in selected
        ],
        "mgrs_tiles": [str(item.properties.get("s2:mgrs_tile", "unknown")) for item in selected],
        "version_published": None if version_published is None else version_published.isoformat(),
        "service_wkid": 4326,
    }
