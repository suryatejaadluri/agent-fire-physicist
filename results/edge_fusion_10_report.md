# Step 6: Feature Fusion of NAIP Vision Cues + Tabular Features

Generated: 2026-06-26T02:41:11.954148+00:00

## Scope

Built a deterministic feature-fusion layer for the same B001-B010 hard edge-case buildings. This step creates reusable feature rows and an illustrative fused risk component; it does not run the full 150-building validation and does not claim a final AUC improvement.

## No-Leakage Guard

Feature construction uses only Step 4 tabular/physics columns (location, distance-to-edge, physics score) and Step 5 pre-fire NAIP extraction fields. Label/outcome columns are rejected by `fuse_tabular_vision`; labels are joined only in this report after feature construction for offline inspection.

## Vision Cues Converted to Numeric Components

- Defensible space: low clearance -> 1.0 risk, moderate -> 0.5, high -> 0.0.
- Vegetation near structure: dense vegetation or high proximity -> 1.0 risk; sparse/moderate -> partial risk.
- Overhanging canopy: explicit yes -> 1.0 risk; unknown is neutral.
- Structure separation: <10m or low separation -> high risk; 10-30m/moderate -> partial risk.
- Access: low visible access -> high difficulty risk; moderate -> partial risk; high -> neutral.
- Roof complexity: complex visible roof -> risk; unknown/not-inferable roof details are neutral.

## Conservative Strategy

Unknown and not-inferable vision values map to neutral rather than penalty values. The weighted vision adjustment is multiplied by model confidence and image quality, then capped at 0.20. Component weights are fixed, transparent constants rather than learned from 10 examples.

### Component Weights

- vision_defensible_space_risk: 0.09
- vision_vegetation_proximity_risk: 0.08
- vision_overhanging_canopy_risk: 0.04
- vision_structure_separation_risk: 0.05
- vision_access_difficulty_risk: 0.03
- vision_roof_complexity_risk: 0.02

## Output Artifact for Step 7

Step 7 should use `results/edge_fusion_10_features.csv` as the label-free fused feature/profile input. Validation labels should be joined only inside the Step 7 evaluator.

## Per-Building Offline Summary

| Building | Physics score | Vision adjustment | Fused risk | Main photo clues | Offline ground truth | Step 4 error type |
|---|---:|---:|---:|---|---:|---|
| B001 | 0.481 | 0.150 | 0.631 | defensible_space=low; vegetation=high; overhang=yes; structure_separation=moderate; access=high | True | false_negative |
| B002 | 0.200 | 0.096 | 0.296 | defensible_space=unknown; vegetation=high; overhang=yes; structure_separation=unknown; access=low | True | false_negative |
| B003 | 0.284 | 0.159 | 0.443 | defensible_space=low; vegetation=high; overhang=yes; structure_separation=moderate; access=moderate | True | false_negative |
| B004 | 0.481 | 0.140 | 0.621 | defensible_space=low; vegetation=high; overhang=unknown; structure_separation=low; access=high | True | false_negative |
| B005 | 0.499 | 0.080 | 0.579 | defensible_space=moderate; vegetation=moderate; overhang=unknown; structure_separation=moderate; access=moderate | True | false_negative |
| B006 | 0.604 | 0.150 | 0.754 | defensible_space=low; vegetation=high; overhang=yes; structure_separation=moderate; access=high | False | false_positive |
| B007 | 0.354 | 0.121 | 0.475 | defensible_space=moderate; vegetation=high; overhang=yes; structure_separation=moderate; access=high | False | false_positive |
| B008 | 0.604 | 0.053 | 0.657 | defensible_space=low; vegetation=high; overhang=yes; structure_separation=unknown; access=low | False | false_positive |
| B009 | 0.604 | 0.166 | 0.770 | defensible_space=low; vegetation=high; overhang=yes; structure_separation=low; access=high | False | false_positive |
| B010 | 0.604 | 0.070 | 0.674 | defensible_space=moderate; vegetation=moderate; overhang=unknown; structure_separation=moderate; access=high | False | false_positive |
