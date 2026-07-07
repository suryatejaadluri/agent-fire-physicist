# Hypothesis: WRC enrichment (wedge W1)

**Status:** LIVE

**Claim:** Spacing/cascade physics features rank-blended into an incumbent-class
WRC score lift AUC on all tested events (Camp +0.205/+0.395, Palisades
+0.231/+0.240, Eaton +0.080/+0.097, CIs exclude zero); this enrichment is
sellable to property-score vendors/insurers.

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
- This script imports WRC raster helpers (`sample_raster_at_points`,
  `wrc_raster_path`, acquisition-hash verification) from the sibling
  `experiments/model-validation-receipts/` dir — a cross-experiment import
  that violates the one-way dependency law's spirit (ADR-001 decision 4).
  Those helpers are shared by two experiments and therefore spine candidates;
  promote them via their own PR (M5 window) and drop the sibling import.
