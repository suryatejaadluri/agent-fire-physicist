# Edge-zone evaluation — rebuilt tool layer

Ran the fast evaluation against the locked Camp Fire dataset.

| Metric | Reference | This run |
|---|---|---|
| Edge-zone AUC | 0.827 | **0.912** |
| Overall AUC | 0.739 | **0.851** |

The rebuilt tool layer clearly beats the March reference. Evaluation:
`python scripts/eval_edge_auc.py` (see output in the script run).
