# Hypothesis: Model Validation Receipts (wedge W5)

**Status:** LIVE

**Claim:** Honest, blind, receipt-backed validation of public/vendor wildfire
models (USFS WRC = honest-but-blind: no hindcast flattery, but 0.32-0.53 event
AUC, blind to urban conflagration — per-fire `overall_auc` for WRC BP/RPS in
`receipts/runs/public_model_audit/receipt.json`, rendered in
`receipts/runs/public_model_audit/RUN_SUMMARY.md`) is a credibility product
insurers/reinsurers will engage with.

Numbers are frozen, founder-ratified receipts (PR #25); this document claims
nothing beyond the cited receipts.

**Buyer:** Reinsurers, carriers, regulators.

**Kill criteria (pre-registered):** No design-partner engagement by
Aug 17 2026, or receipts show no information incumbents lack.

**Decision date:** Jul 20 2026 bridge.

**Method:** `audit_public_wildfire_models.py` — evaluation-only, no fitting
(enforced by the no-fit AST scan in `tests/test_benchmark_gate.py`, which
covers this file at its new path). Eval sets and edge zones are imported from
the frozen benchmark scripts so every scorer is graded on the same buildings.
Receipts: `receipts/runs/public_model_audit/`. Guard tests:
`tests/test_audit_public_wildfire_models.py`.

## Harvest (ADR-001 decision 10)

Not DONE until reusable capability is promoted to spine:

- DONE: the WRC raster helpers (`sample_raster_at_points`, `wrc_raster_path`,
  acquisition-hash verification) consumed by both this audit and the
  `wrc-enrichment` experiment were promoted to the spine as
  `src/validation/wrc_rasters.py` — anything two experiments need is spine
  (ADR-001 decision 4, enforced by `tests/test_dependency_law.py`).
- The windowed `exportImage` acquisition path (mirrors `scripts/acquire`)
  is a candidate for the `src/fetch/` spine package reserved by ADR-001
  decision 9 / ADR-002.
- The hand-rolled receipt schema here is one of the four to be replaced by the
  shared `src/receipts.py` writer/verifier (ADR-001 decision 7, M5).
