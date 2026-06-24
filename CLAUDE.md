# agent-fire-physicist — project context

You are a coding agent working inside this repo (usually in an isolated git worktree, launched to run one experiment or task). This file is your orientation. Plain voice, no persona.

## What this project is
**Pre-imagery wildfire claims triage.** Given a wildfire, predict building-level damage/survival fast, from pre-fire + early-signal data (not post-fire high-res imagery). The wedge is **speed + integration**, not max accuracy. Flagship result: **Camp Fire 2018 ≈ 0.739 AUC** at the building level. The engine is an agent harness of ~20 GIS/fire-physics tools over a building footprint set.

## Repo layout
- `src/` — the triage model / engine code.
- `scripts/` — data fetch + processing (VIIRS perimeters, DEM/3DEP, NDVI, OSM, IRWIN, building compaction, data-quality audit).
- `data/` — datasets. **gitignored** (~1.1G). In a worktree it's a **symlink** to the main repo's `data/` — read from `./data` normally; never commit it.
- `tests/`, `results/` — tests and experiment outputs.
- `docs/` — project docs. Deep domain knowledge is under `docs/cat-agent-archive/` (wildfire science, GIS, fire physics, data-source inventory, prior session logs). `docs/PHASE0_ARCHITECTURE.md` for the harness design.
- `AGENT_EXPERIMENT_LOG.md` (if present) — the running log of experiment versions and scores.

## Data sources (what the model draws on)
CAL FIRE **DINS** (ground-truth damage), NIFC/IRWIN (fire perimeters/progression), **VIIRS** (active-fire / early signal), **NAIP** (aerial imagery), **DEM/3DEP** (terrain), **NDVI / Sentinel-2 / LANDFIRE / NLCD** (vegetation/fuel), **OSM / Microsoft / Overture** building footprints, **NSI** (structure attributes), RAWS (weather).

## Experiment rules (non-negotiable)
- **No data leakage** — use only pre-fire / early-signal features available at decision time. Never use post-fire information to predict damage.
- **Report AUC honestly per event**, including when it drops. Document failure modes (which property types misclassify, behavior under cloud cover, where false negatives cluster).
- Ground truth from recognizable sources (CAL FIRE DINS).
- Validation goal: prove Camp Fire's result **generalizes** to 2–3 independent fires (Tubbs, Woolsey, etc.).

## How to work
- Stay in this worktree. Make your changes here, commit to the branch you're on, and report results (metrics + what you did) clearly.
- If you need broader context (prior experiments, decisions, data details), read `docs/` and `AGENT_EXPERIMENT_LOG.md` — don't guess.
- Don't fabricate metrics. If something can't be validated, say so.

## Deeper / live context — the vault
Beyond this repo, the founder's live knowledge vault is on this machine at `~/vault-live` (fresh, iCloud-synced). When you need domain or strategy context, read the RELEVANT slice — NOT the whole vault (it also holds unrelated personal/content notes):
- `~/vault-live/domains/insurance_cat/` — wildfire / GIS / fire-physics domain knowledge, customer discovery, competitive intel.
- `~/vault-live/projects/virtual-ai-cat/` — project context, research docs, data-source inventory, experiment notes.
- `~/vault-live/personal-os/90-day-roadmap-jun-sep-2026.md` — strategy frame (read before any strategy call).
(Files are markdown; iCloud may briefly download a file on first read.)

## Data access in worktrees — READ THIS BEFORE ANY RUN
You may be running inside a git worktree where `data/` is ABSENT — the data
(NAIP crops, test CSVs, rasters) lives only in the main checkout and is
gitignored, so it does not travel into worktrees. If `data/` is missing or
empty, create the symlink first, then proceed:

    [ -e data ] || ln -s ~/agent-fire-physicist/data data

All crops live at `data/external/naip/crops_2018_150/` and the test sets at
`data/processed/`. A "file not found" on a data path almost always means this
symlink is missing — fix it, do not abandon the task.
