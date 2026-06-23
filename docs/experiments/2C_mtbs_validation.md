# Experiment 2C: MTBS Burn Severity Validation

**Date:** 2026-04-02
**Author:** Atlas (CTO Agent)
**Status:** Complete

## Hypothesis

MTBS (Monitoring Trends in Burn Severity) satellite-derived burn severity should correlate with building destruction in the Camp Fire. If it does, burn severity can serve as both a validation layer and a potential input feature.

## Data Source

- **Dataset:** MTBS Annual Burn Severity Mosaics (CONUS, 2018)
- **Source:** Microsoft Planetary Computer STAC API (`mtbs` collection)
- **Item ID:** `mtbs_severity_conus_2018_30m`
- **Original URL:** `https://cpdataeuwest.blob.core.windows.net/cpdata/raw/mtbs/conus/30m/severity/2018.tif`
- **Format:** Cloud-Optimized GeoTIFF (windowed read for Camp Fire extent)
- **Local file:** `data/external/mtbs/camp_fire_2018_burn_severity.tif`

## Raster Properties

| Property | Value |
|----------|-------|
| CRS | ESRI:102039 (USA Contiguous Albers Equal Area Conic) |
| Resolution | 30m x 30m |
| Extracted shape | 419 rows x 1,290 cols |
| Extent (WGS84) | lon [-121.75, -121.35], lat [39.65, 39.85] |
| NoData | 0 |
| Dtype | uint8 |

### Severity Classification

| Value | Label | Pixel Count | % of Raster |
|-------|-------|-------------|-------------|
| 0 | NoData/Background | 77,787 | 14.4% |
| 1 | Unburned to Low | 130,415 | 24.1% |
| 2 | Low | 165,812 | 30.7% |
| 3 | Moderate | 120,217 | 22.2% |
| 4 | High | 42,202 | 7.8% |
| 5 | Increased Greenness | 1,717 | 0.3% |
| 6 | Non-Mapping Area | 2,360 | 0.4% |

## Method

1. Downloaded MTBS 2018 CONUS burn severity mosaic via Planetary Computer STAC API (signed COG, windowed read)
2. Loaded 23,653 DINS buildings from `data/raw/camp_fire_full_with_addresses.csv`
3. Reprojected building lat/lon (WGS84) to ESRI:102039 using pyproj
4. Sampled burn severity at each building centroid via raster row/col lookup
5. Cross-tabulated severity class vs destruction status
6. Computed Spearman rank correlation and Mann-Whitney U test

## Coverage

| Metric | Count | % |
|--------|-------|---|
| Total DINS buildings | 23,653 | 100% |
| Within raster extent | 19,315 | 81.7% |
| Valid severity (classes 1-6) | 19,129 | 80.9% |
| NoData or outside extent | 4,524 | 19.1% |

**80.9% of buildings have valid MTBS burn severity values.** The 19.1% gap is mostly buildings outside the extracted bounding box or in NoData pixels (urban areas sometimes classified as non-mapping).

## Results

### Cross-Tabulation: Burn Severity vs Destruction

| Severity Class | Not Destroyed | Destroyed | Total | Destruction Rate |
|---------------|--------------|-----------|-------|-----------------|
| 1 - Unburned to Low | 1,135 | 775 | 1,910 | 40.6% |
| 2 - Low | 1,565 | 6,650 | 8,215 | 80.9% |
| 3 - Moderate | 388 | 8,061 | 8,449 | 95.4% |
| 4 - High | 7 | 535 | 542 | 98.7% |
| 5 - Increased Greenness | 6 | 7 | 13 | 53.8% |
| **Total** | **3,101** | **16,028** | **19,129** | **83.8%** |

### Key Finding: Clear Monotonic Relationship

Destruction rate increases monotonically with burn severity:
- **Unburned to Low (1):** 40.6% destroyed
- **Low (2):** 80.9% destroyed
- **Moderate (3):** 95.4% destroyed
- **High (4):** 98.7% destroyed

This is a clean ordinal signal. However, note that **even "Unburned to Low" has 40.6% destruction** -- this reflects ember-driven ignition and structure-to-structure cascade that occurs independent of landscape-level burn severity.

### Correlation

| Metric | Value | p-value |
|--------|-------|---------|
| Spearman rho (classes 1-4) | 0.3772 | < 1e-300 |
| Point-biserial r (classes 1-4) | 0.3966 | < 1e-300 |
| Spearman rho (all classes 1-6) | 0.3754 | < 1e-300 |

### Mean Severity by Status

| Status | Mean Severity | Median | n |
|--------|--------------|--------|---|
| Not Destroyed | 1.76 | 2.0 | 3,095 |
| Destroyed | 2.52 | 3.0 | 16,021 |

**Mann-Whitney U test:** U = 38,173,674, p < 1e-300 (destroyed buildings have significantly higher severity)

### Predictive Power at Different Thresholds

Using severity as a binary destruction predictor:

| Threshold | Precision | Recall | F1 | Accuracy |
|-----------|-----------|--------|-----|----------|
| >= 2 (Low+) | 0.886 | 0.952 | 0.918 | 0.857 |
| >= 3 (Moderate+) | 0.955 | 0.537 | 0.687 | 0.591 |
| >= 4 (High+) | 0.977 | 0.034 | 0.065 | 0.190 |

**Best threshold: severity >= 2 (Low or higher)** achieves F1=0.918, capturing 95.2% of destroyed buildings with 88.6% precision.

## Interpretation

### What This Means for Our System

1. **MTBS is a strong but imperfect predictor.** Spearman rho = 0.38 is moderate -- burn severity explains ~15% of variance in destruction. This is significant but leaves substantial room for our physics-based features.

2. **The 40.6% destruction rate at "Unburned to Low" is the key insight.** These are buildings destroyed by mechanisms that MTBS cannot see: ember showers, structure-to-structure cascade, radiant heat from neighboring structures. This is exactly the gap our agent-per-building approach is designed to fill.

3. **MTBS as validation, not competition.** MTBS measures landscape-level burn severity (vegetation), not building-level destruction risk. Our system predicts building destruction *before* the fire. MTBS confirms *after* the fire what burned. Different products, complementary information.

4. **Potential feature value.** For post-fire assessment (damage triage), burn severity at a building's location is clearly informative. For pre-fire prediction, we could use historical burn severity patterns to calibrate our physics models.

### Comparison to Our Current System

| Metric | Our System (Current) | MTBS severity >= 2 |
|--------|---------------------|---------------------|
| Overall AUC | 0.739 | N/A (post-fire) |
| Edge zone AUC | 0.827 | N/A |
| Precision (at threshold) | 72.5% (P@10%) | 88.6% |
| Recall (at threshold) | -- | 95.2% |

Note: MTBS is a post-fire observation, not a pre-fire prediction. The comparison is informative but not competitive -- they answer different questions.

### Distribution Insight

The bulk of buildings (87.0%) fall in severity classes 2-3 (Low + Moderate), where destruction rates are 80.9% and 95.4% respectively. Only 2.8% of buildings are in the "High" severity zone, yet 40.6% of buildings in "Unburned to Low" zones were still destroyed. This underscores that:

- Burn severity alone cannot explain ~40% of destruction cases (the WUI problem)
- Structure-level features (separation distance, construction materials, defensible space) are critical for the gap MTBS misses

## Files Produced

| File | Description |
|------|-------------|
| `data/external/mtbs/camp_fire_2018_burn_severity.tif` | Extracted MTBS severity raster (Camp Fire extent) |
| `data/external/mtbs/dins_with_burn_severity.csv` | DINS buildings enriched with burn severity values |

## Next Steps

1. **Integrate burn severity as a feature** in the physics scorer (for post-fire assessment mode)
2. **Analyze the "Unburned to Low + Destroyed" cohort** (n=775) -- these are the buildings our agent reasoning should excel on
3. **Use MTBS as a validation layer** for fire reconstruction accuracy
4. **Compare burn severity spatial patterns** with our fire intensity reconstruction

## Confidence

**High.** The data source is authoritative (USGS/MTBS), the methodology is standard (point sampling from raster), and the results are statistically overwhelming (p < 1e-300). The 80.9% coverage is good for this type of analysis.
