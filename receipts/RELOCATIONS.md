# RELOCATIONS — pre-migration paths → current locations

The ADR-001 spine-and-leaves migration (M1 receipts re-home, M2 data event packs,
M3 hypotheses to `experiments/`) moved many files. Older committed artifacts —
receipts, PR bodies, docstrings, and vault notes written before those PRs — cite
the pre-migration paths. Those historical files are **not rewritten**: a receipt
is an immutable record of what was true when it was produced, and editing one to
chase a moved path would break the very provenance it exists to preserve. This
file is the lookup instead — the `receipt_history`-style supersession map that
lets an agent or reviewer resolve any pre-migration path to where the bytes live
now, without touching a single receipt.

**Authoritative resolver for data paths:** `src/data_paths.py`
(`event_pack_relpath` / `legacy_relpath`) is the single source of truth for the
data mapping below; the tables here are its human-readable shadow. Manifest
consumers resolve dual-layout at run time (event-pack first, legacy fallback), so
code keeps working on both layouts.

## M1 — receipts re-home (PRs, commits `9517f28` + `3efff25`)

Gate-enforced reference receipts moved under `receipts/reference/`; unbound
experiment runs moved under `receipts/runs/`.

| Superseded path | Current path | Reason |
|---|---|---|
| `forecast_receipt.json` (repo root) | `receipts/reference/forecast_receipt.json` | M1: gate-enforced reference receipt, pulled into `receipts/reference/`. |
| `reconstruction_receipt.json` (repo root) | `receipts/reference/reconstruction_receipt.json` | M1: gate-enforced reference receipt. |
| `results/perimeter_blind_ablation_receipt.json` | `receipts/reference/perimeter_blind_ablation_receipt.json` | M1: gate-enforced reference receipt. |
| `receipts/public_model_audit/` | `receipts/runs/public_model_audit/` | M1: unbound experiment run re-homed under `receipts/runs/`. |
| `receipts/wrc_enrichment/` | `receipts/runs/wrc_enrichment/` | M1: unbound experiment run. |
| `receipts/smoke_exposure_probe/` | `receipts/runs/smoke_exposure_probe/` | M1: unbound experiment run. |
| `receipts/smoke_exposure_la2025/` | `receipts/runs/smoke_exposure_la2025/` | M1: unbound experiment run. |

Receipts still at the repo root (`agent_validation_receipt.json`,
`intermediate_damage_receipt.json`) were **not** re-homed by M1 and remain at the
root; they are listed here only so their absence from `receipts/` is not read as a
missing relocation.

## M2 — data becomes event packs (PR, commit `8307329`)

Data is indexed by event under `data/events/<event>/`. The transformation is
mechanical and is owned by `src/data_paths.py`:

- **camp2018** — any legacy `data/<rest>` (the catch-all rule) →
  `data/events/camp2018/<rest>`. Examples:
  `data/processed/camp_fire_final.geojson` →
  `data/events/camp2018/processed/camp_fire_final.geojson`;
  `data/raw/camp_fire_full_with_addresses.csv` →
  `data/events/camp2018/raw/camp_fire_full_with_addresses.csv`;
  `data/external/landfire/fbfm40.tif` →
  `data/events/camp2018/external/landfire/fbfm40.tif`.
- **la2025** — legacy `data/external/la2025/<rest>` →
  `data/events/la2025/<rest>` (la2025 was already the event-pack template).

| Superseded path | Current path | Reason |
|---|---|---|
| `data/MANIFEST.sha256` | `data/events/camp2018/MANIFEST.sha256` | M2: per-event pack manifest; entry paths remapped under `data/events/camp2018/`, all 97 file hashes unchanged. |
| `data/MANIFEST-la2025.sha256` | `data/events/la2025/MANIFEST.sha256` | M2: la2025 pack manifest. |
| `data/external/la2025/…` | `data/events/la2025/…` | M2: la2025 subtree is the pack root. |
| `data/<any camp file>` | `data/events/camp2018/<same rest>` | M2: catch-all camp2018 rule (`src/data_paths.py`). |
| `data/MANIFEST-r4.sha256` | `data/MANIFEST-r4.sha256` (unchanged) | M2: curated cross-cutting subset — kept at the top level, its **entries** remapped to event-pack form in place. |

## M3 — hypotheses to `experiments/`, killed wedge to `attic/` (PR #37, commit `d4b9a4b`)

Analysis scripts that belonged to a live hypothesis moved into that hypothesis's
`experiments/<name>/` directory; the killed smoke-exposure wedge moved to
`attic/`.

| Superseded path | Current path | Reason |
|---|---|---|
| `scripts/audit_public_wildfire_models.py` | `experiments/model-validation-receipts/audit_public_wildfire_models.py` | M3: W5 hypothesis code. |
| `scripts/analyze_wrc_enrichment.py` | `experiments/wrc-enrichment/analyze_wrc_enrichment.py` | M3: W1 hypothesis code. |
| `scripts/analyze_smoke_exposure.py` | `attic/smoke-exposure/analyze_smoke_exposure.py` | M3: killed wedge (W2). |
| `scripts/analyze_smoke_exposure_la2025.py` | `attic/smoke-exposure/analyze_smoke_exposure_la2025.py` | M3: killed wedge (W2). |
| `scripts/acquire/fetch_hms_smoke.py` | `attic/smoke-exposure/fetch_hms_smoke.py` | M3: killed wedge (W2). |
| `scripts/acquire/fetch_hrrr_smoke_la2025.py` | `attic/smoke-exposure/fetch_hrrr_smoke_la2025.py` | M3: killed wedge (W2). |

## Harvest into `src/evaluation` (PR #50, commit `07116d4`)

The shared evaluation substrate several experiments reused — the eval-frame
builders, the frozen edge-zone definition, and the bootstrap/AUC stats — was
harvested into the spine (ADR-001 decision 10). The symbols moved out of the
experiment scripts M3 had placed them in and into `src/evaluation`; every consumer
now imports them from there rather than from another experiment's script (one-way
dependency law, ADR-001 decision 4, enforced by `tests/test_dependency_law.py`).

| Superseded import (pre-M3, then post-M3 location) | Current import | Reason |
|---|---|---|
| `scripts.audit_public_wildfire_models` → `experiments/model-validation-receipts/audit_public_wildfire_models.py` | `src.evaluation.frames`, `src.evaluation.fires` | PR #50 harvest of the shared frame builders / probes (`FRAME_BUILDERS`, `point_extent`, `ORIENTATION_PROBES`, `ALL_FIRES`). |
| `scripts.analyze_wrc_enrichment` → `experiments/wrc-enrichment/analyze_wrc_enrichment.py` | `src.evaluation.stats` | PR #50 harvest of the shared stats (`fast_auc`, `bootstrap_zone`, `percentile_ci`, `EDGE_MIN_M`/`EDGE_MAX_M`). |

On current main, `experiments/fhsz-audit/audit_fhsz.py` and both sibling
experiment scripts import these helpers from `src.evaluation`.
