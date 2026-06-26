# Step 7: 150-Building NAIP Fusion Validation

Generated: 2026-06-26T03:28:53.021032+00:00

## No-Leakage Guard

Scoring and vision prompting use only building id, object id, latitude, longitude, the pre-fire NAIP crop, the Camp Fire perimeter, and fixed Camp Fire physics constants. Damage labels/text are split out before scoring and joined only for evaluation.

## Vision Cache Status

- Cached schema-valid records: 150/150
- Vision JSONL: `/Users/jarvis-ops/agent-fire-physicist/.worktrees/openclaw-worktree-naip-vuln-07-150-validation/results/naip_fusion_150_vision.jsonl`

## Metrics

- Rows evaluated: 150 (100 destroyed, 50 survived)
- Threshold: 0.50
- Baseline AUC on same rows: 0.668
- Fused AUC: 0.817
- Baseline precision/recall: 0.714/1.000
- Fused precision/recall: 0.704/1.000
- Beats flagship 0.739 Camp Fire baseline: yes
- Predictions CSV: `/Users/jarvis-ops/agent-fire-physicist/.worktrees/openclaw-worktree-naip-vuln-07-150-validation/results/naip_fusion_150_predictions.csv`

## Caveats

- The existing scorer emitted its optional DEM import warning in this worktree (`No module named 'src.data'`), so this run used the same lat/lon physics path with default row terrain handling.
- The fusion mapping is an upward-only deterministic adjustment. It improved ranking AUC, but at threshold 0.50 precision was slightly lower than baseline because more buildings crossed the decision cutoff.
