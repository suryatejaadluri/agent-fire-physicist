# agent-fire-physicist

## What this is

This repository is a **measurement lab**. Its durable asset is not a shipping
product but a *trustworthy way to measure catastrophe risk from data* — starting
with wildfire. That asset is three things kept together:

- **Locked per-event datasets.** For each fire (the 2018 Camp Fire, the 2025
  Palisades and Eaton fires, the 2021 Marshall Fire) every input file is hashed
  in a manifest, so a result can always be traced back to the exact bytes it was
  computed from.
- **A deterministic physics engine.** Plain calculations — no trained model —
  that score how a fire interacts with a building from terrain, fuel, vegetation,
  wind, and distance to the fire.
- **The apparatus that keeps measurement honest.** Receipts (a result shipped
  next to the exact command and data hashes that produce it), gates (automated
  checks that recompute every headline number and fail if it drifts), and
  guardrails that forbid the two ways a risk score can secretly cheat —
  *leakage* (learning from data recorded after the fire, which nobody would have
  during a live fire) and *fitting to the answer* (tuning the engine against the
  known outcome).

**Shape: spine and leaves** (defined in `docs/adr/ADR-001-spine-and-leaves.md`).
The **spine** is the shared, trusted capability every question reuses — the
engine, the data packs, the gates, the reference results. The **leaves** are
`experiments/<name>/` directories: one self-contained hypothesis each, added
cheaply, killed cheaply, and never allowed to rewrite the spine. The shape states
the business truth — the lab is the spine; every product idea is a lens onto it.

### The product thesis that closed

This repo began with a different goal: the **Fire Physicist**, an AI agent that
would reason about each building one at a time during a live fire and judge its
damage risk. That thesis **closed on 2026-07-05** by founder decision (receipt:
merged PR #18). The closing evidence: on a held-out set the per-building LLM
reasoning did **not** beat the plain physics — GPT-5.5 scored AUC 0.6446 and Qwen
0.6656 at roughly $0.012 per building, and the agents added no usable damage-
severity signal across three model-capability tiers. Per-building reasoning is
not the product. The physics engine it was built on **survives as the
measurement/tool layer** — which is exactly the spine described above.

("AUC" is used throughout: a 0.5-to-1.0 score for how well a ranking separates
buildings that burned from buildings that did not. 0.5 is a coin flip, 1.0 is
perfect.)

## What is proven so far

Every number here comes with where it came from. Nothing is quoted without a
receipt, and each receipt's headline is recomputed by a gate on every run.

**Two lanes, and it matters which one a number comes from.** The engine can score
a building two ways, and they are never mixed silently
(`reconstruct_fire_exposure` takes an explicit `mode`):

- **Forecast lane (the default, and the headline).** Scores from the ignition
  point, the event wind, and pre-event layers only — it never sees the final fire
  perimeter, so it is what the product could actually have said *during* the fire.
  **Any default capability claim quotes this number.**
- **Reconstruction lane (hindcast, post-event).** Conditions on the observed final
  perimeter. Useful for post-event analysis, but it is an after-the-fact estimate
  of where the fire burned, **not a forecast** — so its numbers always carry the
  hindcast label.

On the **Camp Fire 2018**:

- **Forecast — AUC 0.6708 overall, 0.7424 on the hard edge zone** (the buildings
  near the fire's edge, where the call is hardest). Perimeter-blind. Recomputed by
  the gate from `scripts/ablation_perimeter_blind.py`; receipt:
  `receipts/reference/forecast_receipt.json`.
- **Reconstruction (hindcast) — AUC 0.6890 overall, 0.8042 edge.** Conditions on
  the final perimeter; receipt: `receipts/reference/reconstruction_receipt.json`.
  This is the honest post-fix value: PR #30 removed a heat-flux boundary artifact
  that had propped the earlier 0.7104/0.8141, and the founder ratified the
  regression. An earlier pure-physics hindcast (0.739 / 0.827, a different March
  configuration) was reproduced exactly on 2026-07-02 and is documented in
  `REPRODUCTION.md`; it too is a hindcast reference, not a forecast.

## Repo map

The lab is built in layers, and each layer lands as its own reviewed pull
request. The order is deliberate — you can't trust a result until you trust the
engine that computed it, and you can't trust the engine until you trust the data.

```
src/                     the spine: shared, trusted capability
  ├── engine/            the deterministic physics engine (no trained model)
  ├── features/          per-building feature assembly
  ├── fetch/             acquisition promoted to receipt-producing, callable code
  ├── data/, data_paths  dataset loaders + the legacy→event-pack path resolver
  ├── validation/        scoring + evaluation helpers
  └── receipts.py        the shared receipt writer/verifier
scripts/                 gate entrypoints (benchmark_gate, ablation_perimeter_blind,
                         acquire_verify, gate_data_check) — a public API for review
data/events/<event>/     one locked pack per fire: MANIFEST.sha256 + PLAN.yaml
receipts/
  ├── reference/         small, committed, gate-enforced headline receipts
  ├── runs/              per-experiment run receipts (bulky traces hashed, not tracked)
  └── RELOCATIONS.md     pre-migration path → current location map
experiments/<name>/      the leaves: one hypothesis each, with a HYPOTHESIS.md
  └── LEDGER.md          the in-repo registry of live/killed hypotheses
attic/                   killed hypotheses + their postmortems
docs/
  ├── adr/               architecture decisions (ADR-001 spine-and-leaves, ADR-002)
  ├── DATA_STANDARD.md   field meanings + the post-fire leakage rules
  └── OPERATIONS.md      deterministic ops helpers (doctor, backup, canary)
ops/                     operational config (no model/scoring/physics logic)
tests/                   the guardrails and gate tests
```

- `docs/DATA_STANDARD.md` — how data is acquired, what each field means, and the
  leakage rules (which fields are post-fire and therefore forbidden as inputs).
- `REPRODUCTION.md` — the receipt for the physics number: exact command,
  environment, and data hashes.
- `CLAUDE.md` / `AGENTS.md` — the rules any agent (or human) follows in this repo.

## How to reproduce the physics result

The full, checked recipe lives in `REPRODUCTION.md`: the exact command, the pinned
Python environment, and the sha256 hash of every input file. It enters the repo
through the **first reviewed pull request** — like everything else, it does not
bypass the process by sitting in the root commit.

Short version: run the reconstruction script against the hashed Camp Fire data in
the pinned environment. If your inputs hash to the values listed in
`REPRODUCTION.md`, you should get the 0.739 / 0.827 pure-physics hindcast back.

Both lanes are frozen by one gate: `scripts/benchmark_gate.py` verifies the
forecast receipt (perimeter-blind, headline) **and** the reconstruction receipt
(hindcast) on every run and fails if either drifts. The forecast lane is the one
the product ships; the reconstruction lane is retained for post-event analysis.

## Engineering rules

- **Everything enters through a reviewed pull request.** No direct commits to main.
  Each PR goes through the review gate before it lands.
- **Changes that claim a result need the founder's sign-off.** Anything that moves
  or asserts a metric — a new AUC, a demoted reference number, a benchmark — is a
  result-claiming change and does not land on the review gate alone. It waits for
  a one-paragraph sign-off from Surya.
- **A claim without runnable evidence is not a claim.** If you state a number, the
  command and data that produce it must be in the PR.

See `CLAUDE.md` for the rules any AI agent must follow while working in this repo.
