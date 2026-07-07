"""Shared evaluation substrate — the spine home for frozen eval sets and math.

Extraction, not a rewrite (ADR-001 decision 4 + harvest rule 10: anything two
experiments need is spine and lands via its own PR). Bodies moved verbatim from
scripts/validate_reconstruction.py, scripts/validate_la_fires.py,
scripts/acquire/la_fires.py, and the wrc-enrichment / model-validation-receipts
experiments; the scripts keep their public paths and re-export from here, and
experiments import from here — never from each other.

Modules:
  fires  — per-event registry: FireSpec/FIRES, LA 2025 data roots, the
           post-fire leakage tokens, orientation-probe points.
  stats  — deterministic scoring math: AUCs, edge-zone metrics, the paired
           bootstrap, Spearman, distance baseline. Evaluation-only, no fitting
           (covered by the benchmark gate's src/** no-fit scan).
  frames — frozen eval-set construction: the Camp and LA 2025 loaders and the
           per-fire FRAME_BUILDERS every result-claiming audit grades on.
"""
