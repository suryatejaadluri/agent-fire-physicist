# Experiment Ledger

Registry of product hypotheses (ADR-001 decisions 3 and 8). This table mirrors
the Notion Wedge Ledger; the Notion card is the living business record, this
file is the in-repo registry agents and reviewers read.

| Experiment | Wedge | Status | Decision date | Claim (one line) |
|---|---|---|---|---|
| [wrc-enrichment](wrc-enrichment/HYPOTHESIS.md) | W1 | LIVE | Jul 20 2026 bridge | Physics features rank-blended into an incumbent-class WRC score lift AUC on all tested events; sellable to score vendors/insurers. |
| [model-validation-receipts](model-validation-receipts/HYPOTHESIS.md) | W5 | LIVE | Jul 20 2026 bridge | Honest, blind, receipt-backed validation of public/vendor wildfire models is a credibility product insurers/reinsurers will engage with. |
| [fhsz-audit](fhsz-audit/HYPOTHESIS.md) | W5 (receipt #2) | RUN | Jul 20 2026 bridge | California's official FHSZ map, in the edition in force the day before each ignition, carries no within-event discrimination across three urban firestorms (Camp/Palisades degenerate, Eaton inverse); neither pre-registered kill criterion fired — strengthens W5. |
| [smoke-exposure](../attic/smoke-exposure/POSTMORTEM.md) | W2 | KILLED Jul 7 2026 | closed | Smoke concentration-hours predict intermediate damage classes — refuted at chance-level AUC on true HRRR smoke fields. |

Receipts behind these claims: wrc-enrichment deltas —
`receipts/runs/wrc_enrichment/receipt.json` (PR #32); model-validation-receipts
WRC AUCs — `receipts/runs/public_model_audit/receipt.json` (PR #25); fhsz-audit
FHSZ verdicts — `receipts/runs/fhsz_audit/receipt.json` (PR #44);
smoke-exposure kill — `receipts/runs/smoke_exposure_probe/` and
`receipts/runs/smoke_exposure_la2025/` (PRs #31/#33). Numbers are frozen,
founder-ratified receipts (PR #32 / PR #25 / PR #44); this document claims nothing
beyond the cited receipts.

Older artifacts (receipts, PR bodies, docstrings) that cite pre-migration paths
resolve through `receipts/RELOCATIONS.md`, the ADR-001 M1/M2/M3 relocation map;
receipt files themselves are never edited to chase a moved path.
