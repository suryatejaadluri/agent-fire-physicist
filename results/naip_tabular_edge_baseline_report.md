# NAIP Tabular Edge Baseline

Notion sub-task: `388a5e2a-0c40-81b9-b00c-d9d8ecf7c440`

## Scope

Deterministic tabular/physics baseline on the 10 NAIP proof-test edge-case buildings. This run used only numeric pre-fire/early-signal inputs consumed by the existing engine scorer: building latitude/longitude, Camp Fire perimeter geometry, and configured Camp Fire wind/origin constants. It did not use NAIP imagery, post-fire imagery, or target-derived features as scorer inputs.

## Data

- Processed data confirmation: `ls data/processed | head` succeeded after restoring the repo-documented `data -> /Users/jarvis-ops/agent-fire-physicist/data` symlink; first entries included `camp_fire_2018_perimeter.geojson`, `camp_fire_area_buildings.geojson`, and `camp_fire_clean.csv`.
- Fire perimeter: `/Users/jarvis-ops/agent-fire-physicist/.worktrees/openclaw-worktree-naip-tabular-edge-baseline/data/processed/camp_fire_final.geojson`
- 10-building edge-case set: `/Users/jarvis-ops/agent-fire-physicist/results/phase0_edge_cases.json`
- Evidence for edge-case set choice: this JSON is the generated output path from `scripts/select_edge_cases_v2.py` and contains B001-B010, matching `results/phase0_report_final.txt` with 5 false negatives and 5 false positives from the prior proof test.

## Scorer

- Scorer: `src/engine/scorer.py::score_buildings`
- Physics implementation: `src/engine/physics.py::calculate_exposure`
- Score evaluated: `physics_score`
- Precision/recall decision rule: `physics_score >= 0.5` predicts destroyed; otherwise survived.

## Metrics

- AUC: `0.120`
- Precision: `0.000`
- Recall: `0.000`
- Confusion at threshold 0.5: TP=0, FP=4, TN=1, FN=5

## Per-Building Scores

| Building | Ground truth | Error type | Lat | Lon | Physics score | Predicted destroyed | Distance to edge m |
|---|---:|---|---:|---:|---:|---:|---:|
| B001 | True | false_negative | 39.669547 | -121.584746 | 0.481 | False | -14.2 |
| B002 | True | false_negative | 39.677267 | -121.634780 | 0.200 | False | 155.6 |
| B003 | True | false_negative | 39.669452 | -121.584489 | 0.284 | False | 16.2 |
| B004 | True | false_negative | 39.785772 | -121.656743 | 0.481 | False | -11.4 |
| B005 | True | false_negative | 39.694041 | -121.472041 | 0.499 | False | -155.6 |
| B006 | False | false_positive | 39.772068 | -121.578178 | 0.604 | True | -6342.3 |
| B007 | False | false_positive | 39.825002 | -121.604023 | 0.354 | False | 0.0 |
| B008 | False | false_positive | 39.753792 | -121.633712 | 0.604 | True | -4333.7 |
| B009 | False | false_positive | 39.756600 | -121.628228 | 0.604 | True | -4492.6 |
| B010 | False | false_positive | 39.736904 | -121.636096 | 0.604 | True | -4654.9 |

## Caveats

- The edge-case JSON was present in the main checkout results directory, not this worktree at start. The worktree selector path currently fails because `src.engine.reconstructor` imports a missing `src.data` package; no alternate scorer was invented.
- This is an intentionally adversarial 10-building edge-case slice, not a representative event validation set.
- The optional `adjusted_score` was not used because vulnerability was not supplied as a scorer input for this tabular-only physics baseline.
