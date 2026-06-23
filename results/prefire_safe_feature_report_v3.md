# Pre-Fire Safe Feature Filter Report

Source: `data/test_buildings_10_features_v3.json`
Records: 10

## Field Classification Counts

- pre_fire_safe: 244
- event_operational_only: 90
- post_fire_leakage: 165
- uncertain: 281
- evaluation_only: 20

## Baseline Comparison on Edge Cases

These scores are transparent sanity checks, not production models.

- Pre-fire-safe baseline AUC: 0.875
- Pre-fire-safe baseline accuracy @ 0.5: 0.800
- Leaky reference baseline AUC: 0.875
- Leaky reference baseline accuracy @ 0.5: 0.800

## Per-Building Scores

| building_id | label_destroyed | prefire_score | leaky_reference_score |
| --- | --- | --- | --- |
| 1 | True | 0.560 | 0.836 |
| 2 | True | 0.444 | 0.497 |
| 3 | True | 0.699 | 0.806 |
| 4 | False | 0.356 | 0.233 |
| 5 | False | 0.475 | 0.343 |
| 6 | False | 0.491 | 0.579 |
| 7 | True | 0.494 | 0.501 |
| 8 | True | 0.635 | 0.833 |
| 9 | False | 0.470 | 0.494 |
| 10 | True | 0.601 | 0.576 |

## Notes

- `evaluation.damage` and `evaluation.is_destroyed` are retained only for scoring.
- `removed_feature_paths.post_fire_leakage` lists fields that should not be supplied to a pre-fire model or agent.
- Final perimeter exposure is classified as `event_operational_only`, not pure pre-fire-safe.
