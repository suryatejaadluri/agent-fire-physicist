# CLAUDE.md — orientation for any agent working in this repo

## What this repo is

This is a **measurement lab**, not a product codebase. Its durable asset is a
trustworthy way to measure catastrophe risk from data: locked per-event datasets,
a deterministic physics engine, and the apparatus that keeps measurement honest
(receipts, gates, sealed replay, no-fit guardrails). Its shape is spine-and-leaves
and follows **ADR-001 (`docs/adr/ADR-001-spine-and-leaves.md`) — read it before
changing structure.** The original product thesis, the Fire Physicist per-building
reasoning agent, closed at PR #18; its physics engine survives as a
tool/measurement layer, not the product. `README.md` is the human-facing overview.

## Spine and leaves

**Spine** — the shared, trusted capability. It is `src/`; the gate-entrypoint
scripts (`scripts/benchmark_gate.py`, `scripts/ablation_perimeter_blind.py`,
`scripts/acquire_verify.py`, `scripts/gate_data_check.sh`) — these paths are a
public API the external review protocol calls, so they never move without a shim;
`data/` event packs with their `MANIFEST.sha256`; and the committed reference
receipts in `receipts/reference/`. The spine changes only through the **heavy gate
lane with founder sign-off** — `src/**`, manifests, and reference receipts get the
full benchmark re-run.

**Leaves** — `experiments/<name>/`, as defined by ADR-001. (A separate migration
PR is landing this directory; do not create `experiments/` content here.) Each is
an additive hypothesis directory carrying a `HYPOTHESIS.md`: claim, buyer,
pre-registered kill criteria, decision date, status. Experiments merge EARLY
through the **light gate lane** (no full benchmark re-run). Branches are PR
vehicles only, never registries. The gate lane is derived from the files a PR
touches, **never from its label**.

## The laws

1. **One-way dependency law:** `experiments/ → src/ → nothing`. Experiments may
   import the spine; the spine imports no experiment; experiments never import each
   other. Anything two experiments need becomes spine and lands via its own PR
   first.
2. **The harvest rule:** an experiment is not DONE (killed or merged) until every
   reusable thing it built — a connector, a cleaning routine, an analysis op — is
   promoted into `src/` by its own PR. This is what makes the repo compound instead
   of accumulate; capability buried in a dead analysis is the failure mode it
   prevents.
3. **Business-shape guard:** the spine is **internal capability — the factory,
   never the product.** Any proposal to externalize a spine layer (an API, a
   platform, a multi-industry offering) is a dated-bridge Decision Gate item, never
   an incremental PR.

## Builder rules (hard — these override convenience)

1. **Never bend the model, physics, or data to make a test pass.** If a test and
   the physics disagree, the **test is the suspect**. A PR that turns a test green
   by weakening the engine gets closed on sight.
2. **Never hard-code a metric — compute it.** No AUC, precision, or score is ever
   a literal; it is computed at run time from hashed data, or it does not exist.
3. **Never train on outcome labels as part of the product; no post-fire fields as
   inputs — ever.** A trained model may exist only as a frozen measuring stick,
   never as a part the product depends on. Post-fire fields are leakage; the
   forbidden list is in `docs/DATA_STANDARD.md`.
4. **All work enters through a reviewed PR** cut from fresh `origin/main` and
   opened `--base main` (see `AGENTS.md`). No direct commits to main.
5. **Every claim carries runnable evidence** — its exact command and hashed data.
   Result-claiming PRs (anything that moves or asserts a metric) also need the
   founder's one-paragraph sign-off.

## Current honest numbers

Always quote which lane a number came from; the two are never mixed silently.

- **Forecast lane — the PRIMARY headline.** Perimeter-blind (ignition point, event
  wind, and pre-event layers only) — what the product could have said *during* the
  fire. Camp Fire 2018: **AUC 0.6708 overall, 0.7424 on the hard edge zone**
  (= `expected.overall_auc` / `expected.edge_auc` in
  `receipts/reference/forecast_receipt.json`). Any default capability
  claim quotes this number.
- **Reconstruction lane — explicit opt-in only (hindcast).** Conditions on the
  observed final perimeter — an after-the-fact estimate, not a forecast, so it
  always carries the hindcast label. Current value and receipt:
  `receipts/reference/reconstruction_receipt.json` (and `README.md`). Never quote a
  reconstruction number as a capability claim.

Numbers are frozen, founder-ratified receipts (PR #29 baseline, regenerated in
PR #30); this document claims nothing beyond the cited receipts. The benchmark
gate re-derives them from hashed data against each receipt's `expected` block —
this text is a pointer, never the source of truth.

## Where to look

- `docs/adr/ADR-001-spine-and-leaves.md` — the structural authority (this file
  summarizes it; the ADR governs).
- `AGENTS.md` — branch/base hygiene and the completion contract for opening a PR.
- `docs/DATA_STANDARD.md` — field meanings and the post-fire leakage rules.
- `README.md` / `REPRODUCTION.md` — overview and the physics receipt.
