# FHSZ Dual-Edition Audit — CAL FIRE/OSFM Fire Hazard Severity Zones

Pre-registration: PREREG-W5-02, vault prereg-w1-fourth-fire-w5-next-receipt-2026-07-07.md Part 2 (locked 2026-07-07 before any FHSZ download)  
Engine commit: `aba786968908c4bc2f21866e1cd18792f275e46b`

Edition A = the map legally in force the day before ignition. Edition B = the post-fire 2025 recommended maps + current SRA. Classes: unzoned 0 < Moderate 1 < High 2 < Very High 3.

## Overall AUC (locked eval sets; 95% paired-bootstrap CIs)

| Fire | n | Edition A | CI | Edition B | CI | B−A delta CI | Distance-only* |
|---|---:|---:|---|---:|---|---|---:|
| camp | 23624 | 0.6103 | [0.6044, 0.6168] | 0.5552 | [0.5505, 0.5599] | [-0.0602, -0.0497] | 0.6758 |
| palisades | 12081 | 0.5011 | [0.5004, 0.5018] | 0.4990 | [0.4978, 0.5001] | [-0.0030, -0.0012] | 0.7234 |
| eaton | 18428 | 0.4365 | [0.4302, 0.4427] | 0.4613 | [0.4542, 0.4686] | [0.0200, 0.0294] | 0.8520 |

## Edge-zone AUC (−1000 m .. +500 m from the final perimeter)

| Fire | n | Edition A | CI | Edition B | CI |
|---|---:|---:|---|---:|---|
| camp | 2695 | 0.7089 | [0.6951, 0.7233] | 0.6140 | [0.6019, 0.6261] |
| palisades | 11757 | 0.5003 | [0.4999, 0.5008] | 0.4981 | [0.4971, 0.4991] |
| eaton | 15992 | 0.4108 | [0.4051, 0.4171] | 0.4260 | [0.4193, 0.4337] |

## Coverage, degeneracy, Very-High capture, distance collinearity

| Fire | Ed. | Modal class (share) | Degenerate? | Destroyed in VH | Spearman vs distance |
|---|---|---|---|---:|---:|
| camp | A | 3 (0.922) | YES | 96.7% | 0.2796 |
| camp | B | 3 (0.969) | YES | 99.2% | 0.2347 |
| palisades | A | 3 (0.999) | YES | 100.0% | -0.0366 |
| palisades | B | 3 (0.996) | YES | 99.5% | 0.0198 |
| eaton | A | 0 (0.765) | no | 17.3% | -0.0160 |
| eaton | B | 0 (0.591) | no | 20.4% | 0.0939 |

\* Distance-only = distance to the FINAL perimeter, a hindsight-labeled reference ceiling (recomputed here and required to reproduce the frozen enrichment receipt within 0.005 on every fire).

## Verdicts

**Edition A map verdict: honest-but-blind**

K1 (apparatus exhausted): not fired. K2 (no differentiated edge): not fired — not evaluable on all three fires (frozen forecast-mode leg exists only for Camp).

## Honest auditor's read

verdict (edition A, the map in force at ignition): honest-but-blind. Per-fire edition-A verdicts: camp degenerate-coverage (AUC 0.6103, CI [0.6044, 0.6168], modal share 0.922), palisades degenerate-coverage (AUC 0.5011, CI [0.5004, 0.5018], modal share 0.999), eaton inverse (AUC 0.4365, CI [0.4302, 0.4427], modal share 0.765).

camp: edition A put 96.7% of the destroyed buildings in Very High (edition B: 99.2%); edition B reclassified 6.9% of the evaluation buildings (6.6% upgraded). Spearman vs the distance shortcut: edition A 0.2796.

palisades: edition A put 100.0% of the destroyed buildings in Very High (edition B: 99.5%); edition B reclassified 0.3% of the evaluation buildings (0.0% upgraded). Spearman vs the distance shortcut: edition A -0.0366.

eaton: edition A put 17.3% of the destroyed buildings in Very High (edition B: 20.4%); edition B reclassified 20.3% of the evaluation buildings (17.9% upgraded). Spearman vs the distance shortcut: edition A -0.0160.

kill criteria: K1 not fired; K2 not fired (not evaluable on all three fires: the frozen forecast-mode leg exists only for Camp).

honest auditor's read: FHSZ is a hazard-zoning tool with regulatory purposes (disclosure, Chapter 7A building standards, defensible space). This audit measures one narrow thing -- per-building discrimination within three urban firestorms -- and a blind or degenerate verdict is NOT an accusation of negligence against OSFM. The differentiated content of this receipt is the side-by-side of the map legally in force the day before ignition against the post-fire revision, graded building by building on locked, fingerprinted evaluation sets.
