# Perimeter-Blind Ablation

This result reframes the frozen Camp Fire benchmark as a hindcast conditional on the final fire perimeter. It does not invalidate the hindcast receipt.

| Leg | Overall AUC | Edge AUC | Overall Delta | Edge Delta | Edge n |
|---|---:|---:|---:|---:|---:|
| hindcast_final_perimeter | 0.7104 | 0.8141 | +0.0000 | +0.0000 | 2695 |
| ignition_point_only | 0.6708 | 0.7424 | -0.0396 | -0.0717 | 2695 |
| ignition_wind_cone | 0.6315 | 0.6295 | -0.0789 | -0.1847 | 2695 |

The ignition-only and wind-cone legs use no final perimeter for scoring. The final perimeter is used only for the hindcast reference and the benchmark edge-zone evaluation subset.

Data root used for this run: `/Users/jarvis-ops/agent-fire-physicist/data`.
