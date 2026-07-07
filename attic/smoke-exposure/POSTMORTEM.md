# Postmortem: smoke exposure (wedge W2) — KILLED

Claim was: smoke-exposure concentration-hours predict intermediate damage classes.
Killed Jul 7 2026 on a 3-fire receipt (Camp: HMS fallback ties engine ~0.566;
LA 2025: true 3km HRRR MASSDEN, 600 verified hours, AUC 0.49/0.45 = chance).
Kill receipts live in `receipts/runs/smoke_exposure_probe/` and
`receipts/runs/smoke_exposure_la2025/` (guard tests stay in `tests/`); archive
tags `archive/analysis/smoke-exposure-*-20260707` preserve the branches.

## Harvest (ADR-001 decision 10)

- HRRR fetch experience (`fetch_hrrr_smoke_la2025.py`: GRIB-index probe,
  hash-manifested fragments, availability windows) is noted as a candidate for
  the `src/fetch/` spine package in ADR-002.
