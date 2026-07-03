"""
Neighborhood topology module: structure-to-structure spread risk.

NIST found that whether ADJACENT structures burned was the single strongest
predictor of individual structure fate in dense WUI communities. At 3-10m
spacing, radiant heat from one burning structure ignites neighbors regardless
of their fire resistance. The community becomes the fuel.

This module computes spatial density and proximity features for each parcel
using Jack Cohen's Home Ignition Zone framework:
  - Immediate zone: 0-10m (radiant heat ignition)
  - Intermediate zone: 10-30m (embers + radiant heat)
  - Extended zone: 30-100m (ember shower zone)

Uses STRtree spatial index for performance on large parcel sets.
"""

import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.strtree import STRtree


def compute_neighborhood_features(
    parcels_gdf: gpd.GeoDataFrame,
    fire_perimeter_geom=None,
    buffer_m: float = 2000.0,
) -> pd.DataFrame:
    """
    Compute structure-to-structure spread risk features for each parcel.

    Args:
        parcels_gdf: GeoDataFrame of parcels (any CRS, will be projected).
        fire_perimeter_geom: Optional shapely geometry of fire perimeter
            (in EPSG:4326). If provided, only parcels inside or within
            buffer_m of the perimeter are computed.
        buffer_m: Buffer around fire perimeter to include parcels (meters).

    Returns:
        DataFrame indexed same as parcels_gdf with columns:
          - n_within_10m, n_within_30m, n_within_100m
          - mean_dist_5nn (mean distance to 5 nearest neighbors, meters)
          - cluster_density (parcels per hectare within 100m)
          - building_spacing_score (0-1, closer spacing = higher cascade risk)
          - centroid_x, centroid_y (projected coordinates)
    """
    # Project to UTM Zone 10N for distance calculations
    proj_gdf = parcels_gdf.to_crs(epsg=32610)

    # Compute centroids
    centroids = proj_gdf.geometry.centroid
    coords = np.column_stack([centroids.x, centroids.y])

    # Filter to parcels near fire perimeter if provided
    if fire_perimeter_geom is not None:
        from shapely.ops import transform
        import pyproj

        transformer = pyproj.Transformer.from_crs(
            "EPSG:4326", "EPSG:32610", always_xy=True
        )
        perim_proj = transform(transformer.transform, fire_perimeter_geom)
        perim_buffered = perim_proj.buffer(buffer_m)

        mask = np.array([perim_buffered.contains(c) for c in centroids])
        compute_indices = np.where(mask)[0]
        print(f"  Parcels near fire perimeter (within {buffer_m}m): {len(compute_indices)}")
    else:
        compute_indices = np.arange(len(parcels_gdf))
        print(f"  Computing for all {len(compute_indices)} parcels")

    # Build STRtree from ALL centroids (neighbors can be outside compute set)
    centroid_geoms = centroids.values
    tree = STRtree(centroid_geoms)

    # Pre-allocate output arrays
    n = len(parcels_gdf)
    n_within_10m = np.full(n, np.nan)
    n_within_30m = np.full(n, np.nan)
    n_within_100m = np.full(n, np.nan)
    mean_dist_5nn = np.full(n, np.nan)
    cluster_density = np.full(n, np.nan)
    spacing_score = np.full(n, np.nan)

    total = len(compute_indices)
    print(f"  Computing neighborhood features for {total} parcels...")

    for count, idx in enumerate(compute_indices):
        if (count + 1) % 5000 == 0:
            print(f"    {count + 1}/{total}...")

        pt = centroid_geoms[idx]
        cx, cy = coords[idx]

        # Query all neighbors within 100m
        nearby_indices = tree.query(pt.buffer(100.0))
        if len(nearby_indices) == 0:
            continue

        # Compute distances to all neighbors within 100m
        nearby_coords = coords[nearby_indices]
        dists = np.sqrt(
            (nearby_coords[:, 0] - cx) ** 2 + (nearby_coords[:, 1] - cy) ** 2
        )

        # Exclude self (distance ~0)
        not_self = dists > 0.1
        dists = dists[not_self]

        if len(dists) == 0:
            n_within_10m[idx] = 0
            n_within_30m[idx] = 0
            n_within_100m[idx] = 0
            mean_dist_5nn[idx] = 999.0
            cluster_density[idx] = 0.0
            spacing_score[idx] = 0.0
            continue

        # Count neighbors at HIZ radii
        n_within_10m[idx] = np.sum(dists <= 10.0)
        n_within_30m[idx] = np.sum(dists <= 30.0)
        n_100 = np.sum(dists <= 100.0)
        n_within_100m[idx] = n_100

        # Mean distance to 5 nearest neighbors
        sorted_dists = np.sort(dists)
        k = min(5, len(sorted_dists))
        mean_dist_5nn[idx] = np.mean(sorted_dists[:k])

        # Cluster density: parcels per hectare in 100m radius
        # Area of 100m radius circle = pi * 100^2 = 31416 m^2 = 3.14 hectares
        area_ha = np.pi * 100.0 ** 2 / 10000.0
        cluster_density[idx] = n_100 / area_ha

        # Building spacing score: inverse of mean nearest-neighbor distance
        # Closer spacing = higher cascade risk
        # Score = 1.0 at 0m, ~0.5 at 10m, ~0.1 at 100m (logistic-like)
        md = mean_dist_5nn[idx]
        spacing_score[idx] = 1.0 / (1.0 + md / 10.0)

    result = pd.DataFrame(
        {
            "n_within_10m": n_within_10m,
            "n_within_30m": n_within_30m,
            "n_within_100m": n_within_100m,
            "mean_dist_5nn": mean_dist_5nn,
            "cluster_density": cluster_density,
            "building_spacing_score": spacing_score,
            "centroid_x": coords[:, 0],
            "centroid_y": coords[:, 1],
        },
        index=parcels_gdf.index,
    )

    computed_count = np.sum(~np.isnan(n_within_10m))
    print(f"  Done. Features computed for {int(computed_count)} parcels.")
    return result
