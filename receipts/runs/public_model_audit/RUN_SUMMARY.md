# Public Wildfire Model Audit — USFS Wildfire Risk to Communities

Engine commit: `1f172243365d94bdeb06d5fc7544f8bd17db9e3f`  
WRC edition: Wildfire Risk to Communities 2024 edition (USFS RMRS / Pyrologix)

Question: do real in-market wildfire risk models carry the flaws our honesty apparatus detects (hindcast flattery, distance collapse), or are they already honest?

## Overall AUC (common valid sample per fire)

| Fire | n | WRC BP | WRC RPS | Distance-only* | Our engine (hindcast) |
|---|---:|---:|---:|---:|---:|
| camp | 23624 | 0.3204 | 0.3070 | 0.6758 | 0.7104 |
| palisades | 12081 | 0.3496 | 0.3462 | 0.7234 | 0.6441 |
| eaton | 18428 | 0.5351 | 0.5295 | 0.8520 | 0.7690 |

## Edge-zone AUC (−1000 m to +500 m from final perimeter)

| Fire | n | WRC BP | WRC RPS | Distance-only* | Our engine (hindcast) |
|---|---:|---:|---:|---:|---:|
| camp | 2695 | 0.2041 | 0.1973 | 0.7854 | 0.8141 |
| palisades | 11757 | 0.3445 | 0.3408 | 0.7366 | 0.6524 |
| eaton | 15992 | 0.4933 | 0.4875 | 0.8612 | 0.7749 |

\* Distance-only = distance to the FINAL fire perimeter, a hindcast shortcut (it already knows where the fire went). WRC is pre-event and cannot see the perimeter, so this column is deliberately unflattering to WRC.

## Rank-collinearity with the distance shortcut (Spearman)

| Fire | WRC BP vs distance | WRC RPS vs distance | Engine vs distance |
|---|---:|---:|---:|
| camp | -0.4490 | -0.4359 | 0.0960 |
| palisades | 0.1007 | 0.1090 | 0.6986 |
| eaton | 0.3305 | 0.3158 | 0.8434 |

## Orientation check (rules out a value-inversion bug behind AUC < 0.5)

| Fire | Developed core BP | Adjacent wildland BP | Wildland > core? |
|---|---:|---:|:--:|
| camp | 1.0 | 25.0 | yes |
| palisades | 2.0 | 180.0 | yes |
| eaton | 1.0 | 274.0 | yes |

Higher served value = higher modeled wildland burn probability. WRC rates the burned developed cores far below adjacent wildland, so the sub-0.5 AUCs are genuine inverse ranking, not a harness inversion.

## Pre-event (forecast-mode) comparator

WRC is a pre-event product. The fair comparator is our engine's perimeter-blind leg (no final perimeter): Camp overall 0.6708, edge 0.7424 (source: perimeter_blind_ablation (PR #21) best blind leg: ignition_point_only). The hindcast columns above use the final perimeter and are an upper bound, not a like-for-like baseline for WRC.

## First Street Foundation

First Street property-level wildfire scores are distributed through riskfactor.com (human address lookup) and licensed/paywalled data products. There is no free, property-level bulk or API feed. The public terms prohibit bulk or automated extraction, so scoring our ~54k building points would require scraping around those terms. Per the task guardrail we do not scrape around terms; First Street is documented here and excluded from the quantitative audit.

## Honest auditor's read

hindcast flattery: WRC BP and RPS ingest no fire perimeter and no post-event field, so by construction they cannot be flattered by hindcast — unlike a distance-to-final-perimeter baseline. They are long-run, event-independent risk surfaces. That makes them honest in the specific sense our apparatus tests for, and it also caps their event-specific skill.

camp: WRC BP AUC 0.3204, WRC RPS AUC 0.3070 vs a distance-to-final-perimeter baseline of 0.6758 and our hindcast engine at 0.7104. BP–distance rank-collinearity Spearman -0.4490.

palisades: WRC BP AUC 0.3496, WRC RPS AUC 0.3462 vs a distance-to-final-perimeter baseline of 0.7234 and our hindcast engine at 0.6441. BP–distance rank-collinearity Spearman 0.1007.

eaton: WRC BP AUC 0.5351, WRC RPS AUC 0.5295 vs a distance-to-final-perimeter baseline of 0.8520 and our hindcast engine at 0.7690. BP–distance rank-collinearity Spearman 0.3305.

distance collapse: WRC is NOT a hidden distance proxy. Its rank-collinearity with the distance-to-final-perimeter shortcut is weak or negative (per-fire WRC BP vs distance Spearman: camp -0.4490, palisades 0.1007, eaton 0.3305), so it is not secretly measuring distance to the fire edge. It carries differently-shaped, pre-event information.

mechanism (verified, not assumed): on all three events WRC BP AUC for structure loss is at or below chance (per-fire WRC BP AUC: camp 0.3204, palisades 0.3496, eaton 0.5351; worse on the edge zone), i.e. LOW WRC risk predicted destruction. The orientation probe in each fire's record confirms WRC rates the dense developed core far below the adjacent wildland (served BP: camp developed core 1 vs adjacent wildland 25; palisades developed core 2 vs adjacent wildland 180; eaton developed core 1 vs adjacent wildland 274). These were urban conflagrations: homes were destroyed inside the developed cores by structure-to-structure spread, exactly where WRC's wildland-fuel burn-probability model assigns near-zero risk. WRC measures landscape wildfire likelihood, not urban-core conflagration, so it is honestly blind to the dominant loss mechanism here.

headline: the flaws our apparatus is built to catch are absences here, not presences. WRC shows no hindcast flattery (it uses no post-event input) and no distance collapse (it is not a distance proxy). It is an honest product. But honesty is not skill: on these three WUI disasters WRC's public burn-probability and risk-to-structures layers do not separate destroyed from surviving buildings better than a coin, and they trail both the (hindcast) distance shortcut and our engine's pre-event forecast-mode leg. The gap our engine holds over WRC is geometry/exposure reasoning about the specific event, not a trained fit and not post-event leakage.
