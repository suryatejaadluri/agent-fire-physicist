# W5 receipt #2 — FHSZ dual-edition audit results (run 2026-07-07)

Pre-registration: PREREG-W5-02 (vault: `prereg-w1-fourth-fire-w5-next-receipt-2026-07-07.md`, Part 2).
Receipt: `receipts/runs/fhsz_audit/receipt.json` · Summary: `receipts/runs/fhsz_audit/RUN_SUMMARY.md` · Acquisition: `receipts/runs/fhsz_audit/acquisition_manifest.json`.

## What this is, in plain words

California publishes an official map called the **Fire Hazard Severity Zones (FHSZ)**. It is run by the Office of the State Fire Marshal, and it is not a suggestion: the zone a building sits in triggers real-estate disclosure duties, stricter building codes, and defensible-space enforcement. The map has three zone classes — Moderate, High, and Very High — and land that is not zoned at all. We encoded those ordinally: unzoned 0, Moderate 1, High 2, Very High 3.

This experiment asked one narrow question of that map: **within three real urban firestorms (the 2018 Camp Fire and the January 2025 Palisades and Eaton fires), does the FHSZ map separate the buildings that were destroyed from the buildings that survived?** The measurement is **AUC** — a number from 0 to 1 that says how well a ranking separates destroyed from surviving buildings. 0.5 is a coin flip, 1.0 is perfect, and below 0.5 means the ranking is backward (the buildings the map rated safer burned more).

The design feature that makes this receipt novel is the **dual edition**. For every fire we graded two versions of the map: **Edition A, the map legally in force the day before the fire started** — for Camp that is the 2007 state-land map plus the 2008–2011 Very High zones for local land (covering Paradise); for Palisades and Eaton it is the 2024 state-land map plus the **2011** local maps, because the updated local maps for Los Angeles were not released until February–March 2025, weeks **after** those fires. And **Edition B, the post-fire 2025 revision** (the March 24, 2025 local map plus the current state map). Edition A is honest by construction — it could not have known where the fires would burn. Edition B is the one that could be hindsight-informed. Nobody else publishes this side-by-side, graded building by building against what actually burned.

Everything ran under the pre-registration locked on 2026-07-07 before any FHSZ byte was downloaded: same locked evaluation buildings as the frozen WRC receipts (23,624 Camp / 12,081 Palisades / 18,428 Eaton), tie-aware AUC with 1,000-draw paired-bootstrap confidence intervals (seed 20260707), fixed verdict vocabulary, fixed kill criteria. Evaluation only; nothing was trained or tuned.

## The verdict, per the pre-registration

Per-fire Edition A (in force at ignition) verdicts, by the pre-registered numeric triggers:

| Fire | Edition A verdict | Overall AUC [95% CI] | Modal class (share) |
|---|---|---|---|
| Camp | **degenerate-coverage** | 0.6103 [0.6044, 0.6168] | Very High (92.2%) |
| Palisades | **degenerate-coverage** | 0.5011 [0.5004, 0.5018] | Very High (99.9%) |
| Eaton | **inverse** | 0.4365 [0.4302, 0.4427] | unzoned (76.5%) |

Map-level Edition A label under the pre-coded aggregation rule (deviation D5): **honest-but-blind** — no fire meets the honest-and-skillful trigger (confidence interval above 0.5 **and** non-degenerate coverage on at least 2 of 3 fires); the per-fire verdicts above are the substance.

- **Kill criterion K1 (apparatus exhausted): not fired.** Eaton is non-degenerate for both editions, so the audit did resolve something on a public target.
- **Kill criterion K2 (receipts show nothing the incumbents lack): not fired.** K2 requires Edition A to match or beat the engine's frozen forecast-mode leg on all three fires. The frozen leg exists only for Camp (deviation D4), and on Camp Edition A (CI 0.6044–0.6168) does **not** match or beat the engine's 0.6708 — the free regulatory map does not equal the differentiated layer on the one fire where the comparison is frozen.

## What the numbers say, fire by fire

**Camp 2018.** The in-force map had already painted almost the whole evaluation area Very High: 92.2% of all buildings, and 96.7% of the destroyed ones, sat in Very High. As zoning, that is a called shot — Paradise was officially a Very High hazard town for a decade before it burned. As a *ranking within the event* it is degenerate: with nearly everyone in one class, the map cannot say which houses inside Paradise were more at risk (AUC 0.6103 comes mostly from the state-land gradations at the edges; edge-zone AUC 0.7089 [0.6951, 0.7233]). The post-fire 2025 revision made the blanket *more* uniform (96.9% Very High) and within-event discrimination **fell** to 0.5552 — the B-minus-A delta is negative with the confidence interval entirely below zero ([-0.0602, -0.0497]).

**Palisades 2025.** Maximal degeneracy: 99.9% of the evaluation buildings — and 99.97% of the destroyed ones — were already Very High in the in-force map (the 2011 Los Angeles local map plus 2024 state map). Everyone in this data was warned, in the strongest class the law has, before the fire. And precisely because of that, the map carries no per-building discrimination at all: AUC 0.5011, pinned at the coin-flip line. The 2025 revision changed almost nothing here (0.3% of buildings reclassified).

**Eaton 2025 — the finding.** The in-force map left 76.5% of the evaluation buildings unzoned: Altadena's urban core, where the destruction concentrated, was not in any hazard zone (it is local-responsibility land, and the 2011 map only mapped Very High there). Only 17.3% of destroyed buildings sat in Very High versus 23.5% of all buildings — the zoned buildings burned *less* than the unzoned ones. That is an **inverse** ranking: AUC 0.4365, confidence interval entirely below 0.5. The two-point orientation probe is uninformative here (both probe points sample unzoned), so the inverse verdict rests on the class-share evidence just stated; the ordinal encoding itself is fixed by statute (Very High > unzoned) and cannot be flipped. Then the dual-edition punchline: the post-fire revision reclassified 20.3% of the evaluation buildings (17.9% upgraded — hindsight-uptake, reported as such) **and the revised map is still inverse on the fire's own outcome**: AUC 0.4613 [0.4542, 0.4686]. The revision issued weeks after the fire did not fix the blindness the fire exposed.

## Context columns (frozen comparators, never re-run)

| Fire | FHSZ Ed. A | WRC RPS | Distance-only (hindsight ceiling) | Engine forecast leg |
|---|---:|---:|---:|---:|
| Camp | 0.6103 | 0.3070 | 0.6758 | 0.6708 |
| Palisades | 0.5011 | 0.3462 | 0.7234 | (not frozen) |
| Eaton | 0.4365 | 0.5295 | 0.8520 | (not frozen) |

FHSZ Edition A is not a distance proxy (Spearman vs the distance shortcut: 0.280 Camp, -0.037 Palisades, -0.016 Eaton). The recomputed distance-only AUC reproduced the frozen enrichment receipt to within 1e-15 on every fire — the eval frames are byte-identical to the frozen benchmark.

## Honest auditor's read

FHSZ is a hazard-zoning tool with regulatory purposes — disclosure, Chapter 7A building standards, defensible space — and zoning nearly all of Paradise and Pacific Palisades as Very High before those fires is a form of being right that this audit's AUC metric structurally cannot reward. A blind or degenerate verdict is **not** an accusation of negligence against OSFM. What the receipt establishes, narrowly and reproducibly: the official map in force at ignition could not rank buildings *within* any of these three urban firestorms (blanket Very High on Camp and Palisades; inverse on Eaton), and the post-fire 2025 revision did not create that within-event skill (weaker on Camp, unchanged on Palisades, still inverse on Eaton). Per the pre-registration's explicit non-kill: a second independent blindness finding with a different mechanism than WRC's — regulatory zoning rather than simulated burn probability — plus the in-force-versus-revision contrast, strengthens the validation-receipts wedge rather than killing it.

## Deviations (full text in the receipt)

- **D1** — the prereg-named geoportal item returns 404 (the pre-registered hosting-move risk). Live official services substituted and fingerprinted: services.gis.ca.gov `Environment/Fire_Severity_Zones` layers 0–1 (2007 SRA, 2007–2011 LRA Very High) and CAL FIRE's ArcGIS Online `FHSZSRA_23_3` / `FHSZLRA25_v1_All`; CAL FIRE's `FHSZLRA0711_ByPhase` pulled as an independent cross-check of the legacy LRA surface (agreement at the eval points: 99.99% Camp, 100% Palisades/Eaton).
- **D2** — `experiments/` layout and `src/receipts.py` adopted from open PRs #37/#39 (identical blob); LEDGER entry deferred until #37 merges.
- **D3** — acquisition and result-claiming ride one PR as separate commits under the founder's blanket overnight authorization (Jul 7); the founder sign-off gate is preserved by leaving the PR unmerged.
- **D4** — K2 operationalized as: "matches" = frozen forecast-leg point AUC inside Edition A's 95% CI, "beats" = CI entirely above it; the frozen leg exists only for Camp, so K2's all-three-fires condition is not evaluable on this run.
- **D5** — map-level verdict aggregation for non-skillful outcomes (prereg triggers are per-fire): unanimous/majority per-fire verdict, ties resolved to the weaker claim.

## Reproduce

```
python experiments/fhsz-audit/audit_fhsz.py acquire --fire all   # staging/fhsz/, gitignored
python experiments/fhsz-audit/audit_fhsz.py audit --fire all     # receipts/runs/fhsz_audit/
```

Staged inputs are sha256-fingerprinted in the acquisition manifest; the audit refuses to claim over drifted bytes.
