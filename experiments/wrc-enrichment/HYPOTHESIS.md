# Hypothesis: WRC enrichment (wedge W1)

**Status:** LIVE

**Claim:** Spacing/cascade physics features rank-blended into an incumbent-class
WRC score lift AUC on all tested events (Camp +0.205/+0.395, Palisades
+0.231/+0.240, Eaton +0.080/+0.097, CIs exclude zero — overall/edge
`delta_vs_incumbent_alone` for the `+spacing_cascade` blends in
`receipts/runs/wrc_enrichment/receipt.json`, rendered in
`receipts/runs/wrc_enrichment/RUN_SUMMARY.md`); this enrichment is
sellable to property-score vendors/insurers.

Numbers are frozen, founder-ratified receipts (PR #32); this document claims
nothing beyond the cited receipts.

**Buyer:** Incumbent score vendors and P&C insurers.

**Kill criteria (pre-registered):** Enrichment delta CI includes zero on the
next held-out event, or a design-partner dataset shows no lift.

**Decision date:** Jul 20 2026 bridge.

**Method:** `analyze_wrc_enrichment.py` — fixed 50/50 rank-blends, no fitting,
forecast-mode family features only (H7 temporal validity). Receipt:
`receipts/runs/wrc_enrichment/receipt.json`. Guard tests:
`tests/test_wrc_enrichment.py`.

## Harvest (ADR-001 decision 10)

Not DONE until reusable capability is promoted to spine:

- Per-building feature assembly (currently entangled with the closed agent
  runtime) is scheduled for extraction into `src/features/` as migration M5
  (ADR-001 decision 7) — it is this experiment's deliverable.
- DONE: the WRC raster helpers (`sample_raster_at_points`, `wrc_raster_path`,
  acquisition-hash verification) this script consumes were promoted to the
  spine as `src/validation/wrc_rasters.py` — they were shared with the
  `model-validation-receipts` experiment, and anything two experiments need is
  spine (ADR-001 decision 4, enforced by `tests/test_dependency_law.py`).
