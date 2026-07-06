# Feature Attribution Summary

Evaluation-only result-claiming analysis. No fitting, no learned weights, no optimization, and no post-fire fields are used as feature inputs.

Distance quantity for Spearman: scripts.validate_reconstruction.distance_baseline(result_df), derived from result_df['distance_to_edge_m']; higher means closer/deeper inside final perimeter.

Method: `AUC(rank-average blend(distance, feature_i)) - AUC(distance)` with fixed 50/50 average-rank blending.

## Plain-language read

Partially confirmed: Camp has positive orthogonal rank signal, but at least one LA fire also has a positive incremental feature.

| Fire | Positive feature increments | Best family | Best source | Best inc AUC | Best Spearman vs distance |
|---|---:|---|---|---:|---:|
| Camp Fire | 8 | ndvi / canopy / vegetation | `ndvi` | +0.060567 | -0.107677 |
| Palisades | 4 | spacing / cascade | `building_spacing_score` | +0.088263 | 0.131904 |
| Eaton | 1 | ember | `ember_exposure` | +0.000027 | 0.791085 |

Computed signal:

- Camp Fire: ndvi / canopy / vegetation `ndvi` (+0.060567); spacing / cascade `building_spacing_score` (+0.057824); spacing / cascade `cascade_potential` (+0.054311); spacing / cascade `n_within_30m` (+0.051721); ndvi / canopy / vegetation `canopy_cover_pct` (+0.049220); fuel `fuel_model` (+0.009042); fuel `raw_fuel_model` (+0.008497); ember `ember_exposure` (+0.000002).
- Palisades: spacing / cascade `building_spacing_score` (+0.088263); spacing / cascade `cascade_potential` (+0.083081); spacing / cascade `n_within_30m` (+0.080196); ember `ember_exposure` (+0.000028).
- Eaton: ember `ember_exposure` (+0.000027).

Interpretation: Camp's clearest orthogonal signal is vegetation/NDVI plus spacing/cascade. Palisades also has spacing/cascade signal, so the data do not support a simple 'Camp only, LA nowhere' explanation. Eaton is distance-dominated; its only positive increment is ember exposure at near-zero magnitude and high distance collinearity.

## Camp Fire

n=23624; destroyed=18804; AUC(distance)=0.675845.

| Feature family | Source column(s) | n | AUC(distance) | AUC(distance+feature) | Incremental AUC | Spearman(feature, distance score) | Notes |
|---|---|---:|---:|---:|---:|---:|---|
| ndvi / canopy / vegetation | `canopy_cover_pct` | 23624 | 0.675845 | 0.725065 | +0.049220 | -0.117082 |  |
| ndvi / canopy / vegetation | `ndvi` | 23624 | 0.675845 | 0.736411 | +0.060567 | -0.107677 |  |
| ndvi / canopy / vegetation | `vegetation_dryness` | 23624 | 0.675845 | 0.508901 | -0.166944 | 0.073309 |  |
| slope / terrain | `slope_deg` | 0 | 0.675845 | N/A | N/A | N/A | unavailable: column is not emitted by current deterministic engine output |
| slope / terrain | `terrain_wind_multiplier` | 23624 | 0.675845 | 0.600813 | -0.075032 | -0.096836 |  |
| slope / terrain | `effective_wind_speed` | 23624 | 0.675845 | 0.600813 | -0.075032 | -0.096836 |  |
| spacing / cascade | `n_within_10m` | 0 | 0.675845 | N/A | N/A | N/A | unavailable: column is not emitted by current deterministic engine output |
| spacing / cascade | `n_within_30m` | 23624 | 0.675845 | 0.727566 | +0.051721 | 0.063823 |  |
| spacing / cascade | `building_spacing_score` | 23624 | 0.675845 | 0.733668 | +0.057824 | 0.087578 |  |
| spacing / cascade | `cascade_potential` | 23624 | 0.675845 | 0.730155 | +0.054311 | 0.067290 |  |
| ember | `ember_exposure` | 23624 | 0.675845 | 0.675847 | +0.000002 | 0.304689 |  |
| wind exposure | `wind_exposure` | 23624 | 0.675845 | 0.618542 | -0.057302 | -0.110847 |  |
| fuel | `fuel_model` | 23624 | 0.675845 | 0.684887 | +0.009042 | -0.104621 |  |
| fuel | `raw_fuel_model` | 23624 | 0.675845 | 0.684341 | +0.008497 | -0.104699 |  |
| fuel | `fuel_load_kg_m2` | 23624 | 0.675845 | 0.651040 | -0.024805 | -0.148566 |  |
| fuel | `spread_rate_m_min` | 23624 | 0.675845 | 0.529068 | -0.146777 | -0.112463 |  |
| fuel | `fireline_intensity_kw_m` | 23624 | 0.675845 | 0.590031 | -0.085814 | -0.163195 |  |
| fire intensity / heat | `flame_length_m` | 23624 | 0.675845 | 0.590031 | -0.085814 | -0.163195 |  |
| fire intensity / heat | `estimated_heat_flux_kw` | 23624 | 0.675845 | 0.618239 | -0.057605 | -0.063108 |  |

## Palisades

n=12081; destroyed=6845; AUC(distance)=0.723429.

| Feature family | Source column(s) | n | AUC(distance) | AUC(distance+feature) | Incremental AUC | Spearman(feature, distance score) | Notes |
|---|---|---:|---:|---:|---:|---:|---|
| ndvi / canopy / vegetation | `canopy_cover_pct` | 12081 | 0.723429 | 0.494948 | -0.228481 | -0.309527 |  |
| ndvi / canopy / vegetation | `ndvi` | 12081 | 0.723429 | N/A | N/A | N/A | NDVI raster unavailable; engine fallback/default values analyzed; unavailable: feature has no non-missing variation |
| ndvi / canopy / vegetation | `vegetation_dryness` | 12081 | 0.723429 | N/A | N/A | N/A | NDVI raster unavailable; engine fallback/default values analyzed; unavailable: feature has no non-missing variation |
| slope / terrain | `slope_deg` | 0 | 0.723429 | N/A | N/A | N/A | unavailable: column is not emitted by current deterministic engine output |
| slope / terrain | `terrain_wind_multiplier` | 12081 | 0.723429 | 0.629000 | -0.094429 | -0.123979 |  |
| slope / terrain | `effective_wind_speed` | 12081 | 0.723429 | 0.629000 | -0.094429 | -0.123979 |  |
| spacing / cascade | `n_within_10m` | 0 | 0.723429 | N/A | N/A | N/A | unavailable: column is not emitted by current deterministic engine output |
| spacing / cascade | `n_within_30m` | 12081 | 0.723429 | 0.803625 | +0.080196 | 0.126031 |  |
| spacing / cascade | `building_spacing_score` | 12081 | 0.723429 | 0.811692 | +0.088263 | 0.131904 |  |
| spacing / cascade | `cascade_potential` | 12081 | 0.723429 | 0.806509 | +0.083081 | 0.122969 |  |
| ember | `ember_exposure` | 12081 | 0.723429 | 0.723456 | +0.000028 | 0.708528 |  |
| wind exposure | `wind_exposure` | 12081 | 0.723429 | 0.638911 | -0.084518 | -0.159517 |  |
| fuel | `fuel_model` | 12081 | 0.723429 | 0.677631 | -0.045798 | -0.032160 |  |
| fuel | `raw_fuel_model` | 12081 | 0.723429 | 0.678172 | -0.045256 | 0.000340 |  |
| fuel | `fuel_load_kg_m2` | 12081 | 0.723429 | 0.679078 | -0.044350 | -0.031765 |  |
| fuel | `spread_rate_m_min` | 12081 | 0.723429 | 0.572511 | -0.150917 | 0.008061 |  |
| fuel | `fireline_intensity_kw_m` | 12081 | 0.723429 | 0.560280 | -0.163149 | -0.020533 |  |
| fire intensity / heat | `flame_length_m` | 12081 | 0.723429 | 0.560280 | -0.163149 | -0.020533 |  |
| fire intensity / heat | `estimated_heat_flux_kw` | 12081 | 0.723429 | 0.633387 | -0.090042 | 0.404584 |  |

## Eaton

n=18428; destroyed=9419; AUC(distance)=0.852029.

| Feature family | Source column(s) | n | AUC(distance) | AUC(distance+feature) | Incremental AUC | Spearman(feature, distance score) | Notes |
|---|---|---:|---:|---:|---:|---:|---|
| ndvi / canopy / vegetation | `canopy_cover_pct` | 18428 | 0.852029 | 0.565837 | -0.286192 | -0.363295 |  |
| ndvi / canopy / vegetation | `ndvi` | 18428 | 0.852029 | N/A | N/A | N/A | NDVI raster unavailable; engine fallback/default values analyzed; unavailable: feature has no non-missing variation |
| ndvi / canopy / vegetation | `vegetation_dryness` | 18428 | 0.852029 | N/A | N/A | N/A | NDVI raster unavailable; engine fallback/default values analyzed; unavailable: feature has no non-missing variation |
| slope / terrain | `slope_deg` | 0 | 0.852029 | N/A | N/A | N/A | unavailable: column is not emitted by current deterministic engine output |
| slope / terrain | `terrain_wind_multiplier` | 18428 | 0.852029 | 0.782633 | -0.069396 | 0.053308 |  |
| slope / terrain | `effective_wind_speed` | 18428 | 0.852029 | 0.782633 | -0.069396 | 0.053308 |  |
| spacing / cascade | `n_within_10m` | 0 | 0.852029 | N/A | N/A | N/A | unavailable: column is not emitted by current deterministic engine output |
| spacing / cascade | `n_within_30m` | 18428 | 0.852029 | 0.804648 | -0.047381 | 0.019672 |  |
| spacing / cascade | `building_spacing_score` | 18428 | 0.852029 | 0.806778 | -0.045251 | 0.035715 |  |
| spacing / cascade | `cascade_potential` | 18428 | 0.852029 | 0.802617 | -0.049412 | 0.031926 |  |
| ember | `ember_exposure` | 18428 | 0.852029 | 0.852055 | +0.000027 | 0.791085 |  |
| wind exposure | `wind_exposure` | 18428 | 0.852029 | 0.683905 | -0.168124 | -0.498289 |  |
| fuel | `fuel_model` | 18428 | 0.852029 | 0.802023 | -0.050006 | 0.085667 |  |
| fuel | `raw_fuel_model` | 18428 | 0.852029 | 0.802009 | -0.050020 | 0.085370 |  |
| fuel | `fuel_load_kg_m2` | 18428 | 0.852029 | 0.802468 | -0.049560 | 0.087625 |  |
| fuel | `spread_rate_m_min` | 18428 | 0.852029 | 0.745319 | -0.106709 | 0.272074 |  |
| fuel | `fireline_intensity_kw_m` | 18428 | 0.852029 | 0.739578 | -0.112451 | 0.295703 |  |
| fire intensity / heat | `flame_length_m` | 18428 | 0.852029 | 0.739578 | -0.112451 | 0.295703 |  |
| fire intensity / heat | `estimated_heat_flux_kw` | 18428 | 0.852029 | 0.798435 | -0.053594 | 0.703748 |  |
