# LA 2025 Generalization Backtest Summary

> STALENESS NOTE (pre-#30): generated before the M2 heat-flux boundary fix; the Camp hindcast reference shown as 0.7104/0.8141 is now 0.6890/0.8042 (see `receipts/reference/reconstruction_receipt.json`). Kept as the historical run record, not regenerated.

Run condition: HINDCAST. Final public fire perimeter is supplied as an input, matching the Camp Fire frozen benchmark condition. The perimeter-blind ablation runs separately on Camp Fire.

Leakage rule: DINS damage and post-fire fields are evaluation-only labels, never physics-engine inputs.

| Fire | Buildings | Destroyed | Physics AUC | Distance-only AUC | Delta vs Camp | Physics edge AUC | Distance-only edge AUC | Edge delta vs Camp |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Camp Fire | 23624 | 18804 | 0.710391 | 0.675845 | +0.000000 | 0.814105 | 0.785415 | +0.000000 |
| Palisades Fire | 12081 | 6845 | 0.644070 | 0.723429 | -0.066321 | 0.652379 | 0.736606 | -0.161727 |
| Eaton Fire | 18428 | 9419 | 0.769026 | 0.852029 | +0.058635 | 0.774916 | 0.861205 | -0.039190 |

Camp frozen-receipt check: PASS (overall delta 0.000000, edge delta 0.000000, tolerance 0.005000).

Receipt sources:
- Camp Fire: `results/camp_fire_config_d_receipt.json`
- Palisades Fire: `results/la2025_palisades_receipt.json`
- Eaton Fire: `results/la2025_eaton_receipt.json`
