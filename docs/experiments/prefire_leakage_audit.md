# Pre-Fire Leakage Audit for Camp Fire Edge-Case Features

**Date:** 2026-06-23
**Scope:** `data/test_buildings_10_features_v3.json` with fallback to v2
**Goal:** identify which current agent/features are usable in a pre-fire or pre-inspection setting, which leak post-fire outcomes, and which should be retained only for validation.

---

## Summary

The current 10-edge-case feature JSON mixes four different kinds of information:

1. Static or pre-event features, such as terrain, fuel, canopy, location, year built, and structure type when sourced from pre-event parcel or assessor data.
2. Event exposure features, such as final fire-perimeter distance and exposure duration. These are useful for post-event triage or after an observed perimeter exists, but are not strictly pre-fire-safe.
3. Post-fire leakage features, especially DINS field-inspected construction details, defense actions, and neighbor destruction statistics.
4. Evaluation labels, such as `damage` and scenario names that encode outcomes.

The safest baseline for the new vision experiment should avoid DINS post-fire inspection fields, NSI-derived construction as a primary dependency, and all neighbor outcome fields. If DINS/CAL FIRE labels are used, they should live in an evaluation block only.

---

## Pre-Fire Safe

These fields are safe only when their source data existed before the Camp Fire and was not joined from post-fire inspection results.

| Field path | Rationale |
| --- | --- |
| `building_id` | Row identifier; safe as metadata, not a predictive feature. |
| `address`, `lat`, `lon` | Location metadata needed to query rasters and footprints. Use carefully because location can proxy historical labels in random splits. |
| `features.terrain.*` | DEM-derived elevation, slope, aspect, and terrain class are pre-existing physical features. |
| `features.vegetation.fuel_model_code` | LANDFIRE fuel class is pre-event/static if the raster date predates the fire. |
| `features.vegetation.fuel_model_name` | Same condition as fuel code. |
| `features.vegetation.spread_rate_m_per_min` | Derived from fuel/weather assumptions; pre-fire-safe if not fitted to DINS outcomes. |
| `features.vegetation.flame_length_m` | Derived from fuel/weather assumptions; pre-fire-safe if not fitted to DINS outcomes. |
| `features.vegetation.ember_generation` | Fuel-derived categorical feature; safe if from pre-fire fuel data. |
| `features.vegetation.ndvi` | Safe if computed from pre-fire imagery. Unsafe if post-fire imagery or cloud-masked composites include burn effects. |
| `features.vegetation.canopy_cover_pct` | Safe if from pre-fire canopy data. |
| `features.defensible_space.ndvi_zone*_m` | Safe only if the NDVI source is pre-fire. |
| `features.defensible_space.clearance_score` | Safe only if derived from pre-fire vegetation/imagery. |
| `features.wind.wind_speed_kmh` | Event weather or forecast input; safe for forecast/operational modeling if available before outcome labels. |
| `features.wind.wind_direction_deg` | Same condition as wind speed. |
| `features.building.year_built` | Safe when sourced from pre-fire assessor/parcel records, not DINS inspection. |
| `features.building.code_era` | Derived from `year_built`; safe under the same source condition. |
| `features.building.structure_type` | Safe when sourced from pre-fire assessor/parcel/footprint inventory. |
| `features.building.num_stories`, `features.building.sqft`, `features.building.replacement_value` | Safe only if from pre-fire assessor/NSI records; avoid making them required. |

---

## Event/Operational Only

These fields may be legitimate for post-event triage or active-fire forecasting once a perimeter/forecast exists, but they are not pure pre-fire features.

| Field path | Rationale |
| --- | --- |
| `features.fire_exposure.inside_perimeter` | Requires the event perimeter used for scoring. Final perimeter is post-event. |
| `features.fire_exposure.distance_to_edge_m` | Same perimeter dependence; safe only with an observed/interim/forecast perimeter at prediction time. |
| `features.fire_exposure.nearest_perimeter_bearing_deg` | Same perimeter dependence. |
| `features.fire_exposure.estimated_exposure_duration_hours` | Derived from final/event geometry and spread assumptions; not pre-fire. |
| `features.fire_exposure.exposure_class` | Derived from exposure duration/depth. |
| `features.fire_exposure.exposure_note` | Narrative derived from final exposure. |
| `features.wind.is_downwind` | Often depends on geometry relative to fire/perimeter; safe only if computed from a prediction-time ignition/perimeter scenario. |
| `features.wind.wind_alignment_score` | Same condition as `is_downwind`. |
| `features.wind.ember_reach_estimate_m` | Event-weather estimate; safe only as a prediction-time scenario feature. |
| `features.wildland_exposure.*` | Useful operational feature when derived from fuel/footprint geometry, but needs provenance checks. |

---

## Post-Fire Only / Leakage

These fields should not enter a pre-fire or pre-inspection model. They either directly encode post-fire inspection, suppression response, or neighboring outcomes.

| Field path | Rationale |
| --- | --- |
| `scenario` | Human-readable edge-case label often includes outcome and explanatory target. |
| `features.dins_construction.field_inspected` | Post-fire DINS inspection state; strongly correlated with destroyed/survived status. |
| `features.dins_construction.details.*` | DINS field inspection values are collected after the event and are missing non-randomly. |
| `features.dins_construction.vulnerability_score_raw` | Derived from DINS inspection details; post-fire and missingness-biased. |
| `features.dins_construction.note` | Encodes inspection provenance and sometimes outcome-related missingness. |
| `features.defense_actions.*` | Suppression/defense action is a during-fire/post-event response variable, not a pre-fire property. |
| `features.neighborhood.neighbors_destroyed_within_100m` | Directly uses neighboring damage labels. |
| `features.neighborhood.destruction_fraction_100m` | Directly uses neighboring damage labels; high leakage risk. |
| `features.neighborhood.any_adjacent_destroyed` | Directly uses neighboring damage labels. |
| `features.neighbor_quality.survived_neighbors_mean_year` | Conditions on neighbor outcomes. |
| `features.neighbor_quality.destroyed_neighbors_mean_year` | Conditions on neighbor outcomes. |
| `features.construction_quality.*` | Derived from construction/foundation details; current payload source is NSI/DINS-enriched and should not be required for the vision baseline. |

---

## Uncertain / Needs Provenance

These may be usable, but only after confirming their timestamp and source. The runnable filter excludes them unless they are explicitly listed as safe.

| Field path | Rationale |
| --- | --- |
| `features.building.vulnerability_score` | Current code computes this from DINS-nearest structure type/year. Use only if recomputed from pre-fire assessor/footprint inputs. |
| `features.building.match_distance_m` | Match quality is safe metadata, but it reveals use of DINS as the source in the current payload. |
| `features.building.construction_material`, `foundation_type` | Current values are NSI-enriched or null; usable only as optional pre-fire inventory signals with provenance. |
| `features.building.nsi_*` | NSI values are modeled, noisy, and biased in prior validation. Optional only; do not make the baseline depend on them. |
| `features.nsi_enrichment.*` | Same NSI provenance and match-bias concerns. |
| `features.neighborhood.neighbors_within_*` | Density/spacing is pre-fire-safe if computed from pre-fire footprints, not DINS damage points. |
| `features.neighborhood.mean_distance_5nn_m` | Safe if computed from pre-fire footprints. |
| `features.neighborhood.min_separation_m` | Safe if computed from pre-fire footprints. |
| `features.neighborhood.position` | Safe if derived from pre-fire neighbor geometry. |
| `features.neighbor_quality.neighbors_*` | Safe only if computed from pre-fire neighbor attributes without conditioning on damage outcomes. |

---

## Evaluation Only

These should be kept outside the feature object and used only for scoring.

| Field path | Rationale |
| --- | --- |
| `damage` | Ground-truth label. |
| Derived `is_destroyed` | Ground-truth binary label. |
| CAL FIRE/DINS labels | Validation target only. |

---

## Recommended Baseline Policy

For the new vision experiment:

1. Keep labels in an `evaluation` block, not in the feature payload given to a model or agent.
2. Default to static/pre-fire rasters and parcel/footprint fields: terrain, pre-fire vegetation, canopy, fuel, year built, broad structure type, and optional area/stories if pre-fire sourced.
3. Exclude DINS construction details, DINS raw vulnerability, defense actions, and all neighbor outcome fields.
4. Treat final-perimeter exposure as a separate operational baseline. Report it separately from a pure pre-fire baseline.
5. Treat NSI as optional weak context, not as a required feature source, because prior validation found match bias and noisy construction/year fields.

The companion script `scripts/filter_prefire_safe_features.py` implements this conservative default and writes both a filtered JSON and a comparison report.
