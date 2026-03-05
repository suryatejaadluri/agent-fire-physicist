"""
Cascade risk module: post-event reconstruction of structure-to-structure spread.

Given known destruction outcomes, computes what fraction of each parcel's
K nearest neighbors were destroyed. This reconstructs the mechanism behind
NIST's finding: adjacent structure burning is the strongest predictor.

This is a post-event approach (recommended by the FBAN expert): we know the
outcome, we reconstruct the mechanism to understand and validate the spread
pattern.
"""

import numpy as np
import pandas as pd
from shapely.strtree import STRtree


def cascade_risk_score(
    neighborhood_features_df: pd.DataFrame,
    damage_labels_dict: dict,
    parcels_gdf=None,
    k_neighbors: int = 10,
) -> pd.DataFrame:
    """
    Compute cascade probability: fraction of K nearest neighbors destroyed.

    Args:
        neighborhood_features_df: DataFrame from compute_neighborhood_features
            (must have centroid_x, centroid_y).
        damage_labels_dict: Dict mapping parcel index -> is_destroyed (bool/int).
        parcels_gdf: Optional GeoDataFrame (unused, for interface compat).
        k_neighbors: Number of nearest neighbors to consider.

    Returns:
        DataFrame with columns:
          - cascade_k{k}_destroyed_frac: fraction of K nearest destroyed
          - cascade_k{k}_destroyed_count: count of K nearest destroyed
          - cascade_any_adjacent_10m: bool, any neighbor within 10m destroyed
          - cascade_mean_destroyed_dist: mean distance to destroyed neighbors
    """
    df = neighborhood_features_df.copy()
    # Only compute for parcels that have neighborhood features computed
    # (i.e., n_within_10m is not NaN - these are the ones near the fire)
    if "n_within_10m" in df.columns:
        valid_mask = df["centroid_x"].notna() & df["n_within_10m"].notna()
    else:
        valid_mask = df["centroid_x"].notna()
    valid_idx = df.index[valid_mask]

    coords = np.column_stack([
        df.loc[valid_idx, "centroid_x"].values,
        df.loc[valid_idx, "centroid_y"].values,
    ])

    # Map valid indices to their labels
    labels = np.array([
        1 if damage_labels_dict.get(idx, 0) else 0
        for idx in valid_idx
    ])

    # Build spatial index from valid centroids
    from shapely.geometry import Point
    points = [Point(x, y) for x, y in coords]
    tree = STRtree(points)

    # Pre-allocate
    n = len(df)
    cascade_frac = np.full(n, np.nan)
    cascade_count = np.full(n, np.nan)
    any_adjacent_10m = np.full(n, np.nan)
    mean_destroyed_dist = np.full(n, np.nan)

    # Map from valid_idx position to original df index
    pos_to_orig = {i: idx for i, idx in enumerate(valid_idx)}
    orig_to_pos = {idx: i for i, idx in enumerate(valid_idx)}

    total = len(valid_idx)
    print(f"  Computing cascade risk for {total} parcels (K={k_neighbors})...")

    for count, (pos, idx) in enumerate(zip(range(len(valid_idx)), valid_idx)):
        if (count + 1) % 5000 == 0:
            print(f"    {count + 1}/{total}...")

        pt = points[pos]
        cx, cy = coords[pos]

        # Query enough neighbors (use larger radius to ensure we get K)
        nearby_pos = tree.query(pt.buffer(200.0))
        if len(nearby_pos) == 0:
            continue

        # Compute distances
        nearby_coords = coords[nearby_pos]
        dists = np.sqrt(
            (nearby_coords[:, 0] - cx) ** 2 + (nearby_coords[:, 1] - cy) ** 2
        )

        # Exclude self
        not_self = dists > 0.1
        nearby_pos = nearby_pos[not_self]
        dists = dists[not_self]

        if len(dists) == 0:
            cascade_frac[df.index.get_loc(idx)] = 0.0
            cascade_count[df.index.get_loc(idx)] = 0
            any_adjacent_10m[df.index.get_loc(idx)] = 0
            mean_destroyed_dist[df.index.get_loc(idx)] = 999.0
            continue

        # Sort by distance and take K nearest
        sort_order = np.argsort(dists)
        k_actual = min(k_neighbors, len(sort_order))
        knn_pos = nearby_pos[sort_order[:k_actual]]
        knn_dists = dists[sort_order[:k_actual]]
        knn_labels = labels[knn_pos]

        iloc_idx = df.index.get_loc(idx)

        # Fraction of K nearest neighbors destroyed
        cascade_frac[iloc_idx] = np.mean(knn_labels)
        cascade_count[iloc_idx] = np.sum(knn_labels)

        # Any destroyed neighbor within 10m
        within_10m = dists[sort_order] <= 10.0
        if np.any(within_10m):
            labels_10m = labels[nearby_pos[sort_order[within_10m]]]
            any_adjacent_10m[iloc_idx] = 1 if np.any(labels_10m) else 0
        else:
            any_adjacent_10m[iloc_idx] = 0

        # Mean distance to destroyed neighbors (among K nearest)
        destroyed_mask = knn_labels == 1
        if np.any(destroyed_mask):
            mean_destroyed_dist[iloc_idx] = np.mean(knn_dists[destroyed_mask])
        else:
            mean_destroyed_dist[iloc_idx] = 999.0

    result = pd.DataFrame(
        {
            f"cascade_k{k_neighbors}_destroyed_frac": cascade_frac,
            f"cascade_k{k_neighbors}_destroyed_count": cascade_count,
            "cascade_any_adjacent_10m": any_adjacent_10m,
            "cascade_mean_destroyed_dist": mean_destroyed_dist,
        },
        index=df.index,
    )

    computed = np.sum(~np.isnan(cascade_frac))
    print(f"  Done. Cascade scores for {int(computed)} parcels.")
    return result
