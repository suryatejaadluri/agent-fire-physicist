# agent-fire-physicist

## What this is

This project builds the **Fire Physicist**: a reasoning agent that looks at each
building, one at a time, during a live wildfire and judges how likely that
building is to be damaged.

The agent reasons using three things:

- A set of about 20 tools that pull map and physics data for a building (terrain,
  fuel, vegetation, wind, distance to the fire, and so on).
- Hard physics rules that can rule a building out — the plainest being "no fuel,
  no fire."
- One frame for the judgment: **DAMAGE = EXPOSURE × VULNERABILITY × CASCADE** —
  how much fire reaches the building, how easily it burns, and whether nearby
  burning makes it worse. The three multiply, so if any one is near zero the risk
  is near zero.

**The product is not a trained model.** During a live fire nobody yet knows which
buildings will burn, so there are no outcome labels to train on. The product uses
only data that exists **before and during** the fire — never anything recorded
after it. That rule ("no post-fire data as input") keeps the system honest: it
can't quietly learn from the answer. Learning from the answer is called leakage,
and it is banned.

Under the agent sits a deterministic physics engine — plain calculations, no
model. That engine is the **tool layer**, the thing the agent calls. It is not
the product.

If any trained model ever appears in this repo — for example a frozen scorer used
to benchmark the physics — it is only a **measuring stick** for grading the tool
layer. It is never a part of the product. The product trains nothing.

## What is proven so far

Every number here comes with where it came from. Nothing is quoted without a
receipt. AUC is a 0.5-to-1.0 score for how well the ranking separates burned from
unburned buildings; 0.5 is a coin flip, 1.0 is perfect.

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
- **Reconstruction (hindcast) — AUC 0.7104 overall, 0.8141 edge.** Conditions on
  the final perimeter; receipt: `receipts/reference/reconstruction_receipt.json`. An earlier
  pure-physics hindcast (0.739 / 0.827) was reproduced exactly on 2026-07-02 and
  is documented in `REPRODUCTION.md`; it too is a hindcast reference, not a
  forecast.

- **Reasoning agent — April 2026.** On 10 hard edge cases it went from 6/10 to
  9/10. On the 150-building validation set it reported AUC 0.820 and 95%
  precision in its top 20. These are **historical claims, pending re-validation
  in phase R4** — they have not yet been reproduced on the clean rebuild, so treat
  them as "claimed, not yet re-proven."

## Repo map

The system is built in layers, and each layer lands as its own reviewed pull
request. The order is deliberate — you can't trust the agent's judgment until you
trust the tools it calls, and you can't trust the tools until you trust the data.

```
data           →   the datasets + a manifest that hashes every file
physics tools  →   the deterministic engine the agent calls (~20 tools)
reasoning agent →  the Fire Physicist itself (the product)
```

- `docs/DATA_STANDARD.md` — how data is acquired, what each field means, and the
  leakage rules (which fields are post-fire and therefore forbidden as inputs).
- `REPRODUCTION.md` — the receipt for the physics number: exact command, environment,
  and data hashes.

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
