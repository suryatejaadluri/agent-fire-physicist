# Hypothesis: FHSZ Dual-Edition Audit (wedge W5, receipt #2)

**Status:** RUN — the audit executed and produced a committed receipt; neither
pre-registered kill criterion fired. This is the second receipt in the W5
[model-validation-receipts](../model-validation-receipts/HYPOTHESIS.md) family
(honest, blind, receipt-backed validation of public wildfire-hazard models), not
a separate wedge.

**Claim:** California's official Fire Hazard Severity Zone (FHSZ) map — the
edition legally in force the day before each ignition — carries no within-event
discrimination inside three real urban firestorms (2018 Camp, 2025 Palisades,
2025 Eaton): it cannot rank the buildings that were destroyed above the buildings
that survived. Per-fire Edition A verdicts by the pre-registered numeric triggers:
Camp **degenerate-coverage** (overall AUC 0.6103, 92.2% of buildings already Very
High), Palisades **degenerate-coverage** (0.5011, 99.9% Very High), Eaton
**inverse** (0.4365, CI entirely below 0.5 — zoned buildings burned less than the
unzoned Altadena core). Map-level Edition A label under the pre-coded aggregation
rule: **honest-but-blind**. The post-fire 2025 revision (Edition B) did not create
within-event skill (weaker on Camp, unchanged on Palisades, still inverse on
Eaton).

Numbers are frozen, founder-ratified receipts; this document claims nothing
beyond the cited receipt. Results narrative: [RESULTS.md](RESULTS.md). Receipt:
`receipts/runs/fhsz_audit/receipt.json`; summary:
`receipts/runs/fhsz_audit/RUN_SUMMARY.md`; acquisition manifest:
`receipts/runs/fhsz_audit/acquisition_manifest.json`.

**Buyer:** Reinsurers, carriers, regulators (the W5 family buyer).

**Kill criteria (pre-registered, PREREG-W5-02):**

- **K1 — apparatus exhausted: NOT FIRED.** K1 would fire only if the audit
  resolved nothing on a public target (degenerate coverage on all three fires for
  both editions). Eaton is non-degenerate for both editions, so the audit did
  resolve a real finding (an inverse ranking) on a public map.
- **K2 — receipts show nothing the incumbents lack: NOT FIRED.** K2 requires
  Edition A to match or beat the engine's frozen forecast-mode leg on all three
  fires. That frozen leg exists only for Camp (deviation D4), and on Camp Edition A
  (CI 0.6044–0.6168) does not reach the engine's 0.6708 — the free regulatory map
  does not equal the differentiated layer on the one fire where the comparison is
  frozen.

Per the pre-registration's explicit non-kill: a second independent blindness
finding with a different mechanism than WRC's — regulatory zoning rather than
simulated burn probability — plus the in-force-versus-revision contrast,
strengthens the validation-receipts wedge rather than killing it.

**Decision date:** Jul 20 2026 bridge.

**Method:** `audit_fhsz.py` — evaluation-only, no fitting. It samples the official
FHSZ polygon layers at the three locked evaluation sets and grades two map
editions per fire: Edition A (legally in force the day before ignition, honest by
construction) versus Edition B (the post-fire 2025 revision, the edition that can
be hindsight-informed). Eval sets and the edge zone come from the shared
evaluation substrate (`src/evaluation` frame builders and stats), so FHSZ is
graded on exactly the same buildings as the frozen WRC receipts; a recomputed
distance-only column reproduces the frozen enrichment receipt within 0.005 on
every fire as a drift guard. Tie-aware AUC with 1,000-draw paired-bootstrap CIs
(seed 20260707), all locked in the pre-registration before any FHSZ byte was
downloaded. Comparators (WRC BP/RPS, distance-only, the engine forecast leg) are
read from frozen receipts, never re-run.

## Harvest (ADR-001 decision 10)

Not DONE until reusable capability is promoted to spine:

- DONE (PR #50): the shared evaluation-frame builders, edge-zone definition, and
  bootstrap/AUC stats this audit needs were harvested into the spine as
  `src/evaluation` (`fires.py`, `frames.py`, `stats.py`). The audit now imports
  them from `src.evaluation`, not from another experiment's script — anything two
  experiments need is spine (ADR-001 decisions 4 and 10, enforced by
  `tests/test_dependency_law.py`).
- The receipt is written through the shared `src/receipts.py` writer/verifier
  (ADR-001 decision 7), so no new hand-rolled receipt schema was added here.
- The windowed ArcGIS `query`/`exportImage` acquisition path mirrors the WRC and
  `scripts/acquire` pattern and is a candidate for the `src/fetch/` spine package
  reserved by ADR-001 decision 9 / ADR-002.
