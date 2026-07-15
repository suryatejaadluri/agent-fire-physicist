# Hypothesis: a live, pre-outcome building-exposure forecast is a credible artifact

## What this is, in plain words

This experiment is a live drill, run on 2026-07-15 while the Summit Fire (Los
Angeles County, California) is still burning. It uses the repository's existing
acquisition spine and deterministic physics engine to produce a ranked list of
which buildings near the fire are most exposed — and it commits that list, with
data fingerprints and a timestamp, *before anyone knows which buildings actually
burned*. It writes no new spine code: the acquisition goes through the committed
`data/events/summit2026/PLAN.yaml`, and the scoring goes through the frozen
`src.engine.forecast.score_forecast_exposure`. The only new code here is a thin
driver that pre-stages one very large public file over a faster transport and a
runner that points the engine at the new event.

## Claim

The measurement lab can, on demand and within a live event, produce a
temporal-admission-clean (`forecast_clean` only) building-exposure ranking whose
existence-before-outcomes is provable from the git history and the pack hashes.

## Buyer

Property-catastrophe underwriters and reinsurers who need a defensible,
pre-event exposure signal — and, more immediately, the founder, as
credibility evidence that the system forecasts before outcomes are known
rather than fitting to them after.

## Pre-registered kill criteria

- Any engine input cannot be shown `forecast_clean` by the temporal-admission
  law → the drill fails honestly rather than downgrading the standard.
- The acquisition cannot be reproduced from the committed PLAN + catalog.
- The ranked output cannot be produced without reading a post-fire field.

A smaller honest forecast (fewer layers) beats a larger tainted one; dropping a
layer that cannot be proven pre-fire is a PASS of the honesty bar, not a fail.

## Decision date

2026-07-15 (the drill is a one-shot; its value is the timestamped artifact).

## Status

ACTIVE — forecast committed 2026-07-15, before Summit Fire damage outcomes were
published. Evaluation against outcomes (AUC on destroyed vs surviving buildings)
is a strictly-later, separate step once official damage inspections are released;
this experiment does not and must not wait for or peek at those outcomes.

## Harvest note (ADR-001 law 2)

No new reusable spine capability is created here — acquisition and scoring both
run through existing spine paths. The one candidate for promotion, if this drill
becomes routine, is the parallel-range prestage transport in `acquire.py` (a
faster fetch for very large registered files); it is left in the experiment
until a second event needs it.
