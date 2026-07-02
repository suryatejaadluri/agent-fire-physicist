# CLAUDE.md — orientation for any AI agent working in this repo

## The north star (read this first, every time)

This project builds the **Fire Physicist**: a reasoning agent that looks at each
building, one at a time, during a live wildfire and judges how likely that
building is to be damaged. It reasons using about 20 tools that pull map and
physics data, hard physics rules that can rule a building out ("no fuel, no
fire"), and one frame: **DAMAGE = EXPOSURE × VULNERABILITY × CASCADE** — how much
fire reaches the building, how easily it burns, and whether nearby burning makes
it worse.

**The product is not a trained model.** During a live fire nobody yet knows which
buildings will burn, so there are no outcome labels to train on. The product uses
only data that exists before and during the fire — never anything recorded after.

The deterministic physics engine under the agent is the **tool layer** the agent
calls. It is not the product. It scored AUC 0.739 overall / 0.827 on the hard edge
zone on the 2018 Camp Fire, reproduced 2026-07-02 (receipt: `REPRODUCTION.md`).
AUC is a 0.5-to-1.0 score for how well a ranking separates burned from unburned
buildings.

Any trained model that appears anywhere in this repo (for example a frozen
benchmark scorer) is only a **measuring stick** for grading the tool layer. It is
never a component of the product. The product trains nothing.

## Builder rules (these override convenience — every one is a hard rule)

1. **Never bend the model or physics code to make a test pass.** If a test and the
   physics disagree, the **test is the suspect**, not the physics. Investigate the
   test. Bending the engine to turn a test green is a firing offense for a PR — it
   gets closed on sight.
2. **Never hard-code a metric — compute it.** No AUC, precision, or score is ever
   written as a literal. It is calculated at run time from data, or it does not
   exist.
3. **Never train a model on outcome labels as part of the product.** The product
   uses only pre-fire and real-time data. A trained model may exist only as a
   measuring stick (e.g. a frozen benchmark scorer), never as a part the product
   depends on.
4. **No post-fire fields as inputs — ever.** Anything recorded after the fire
   (for example the damage-inspection construction fields) is a post-fire field.
   Feeding one into any input path is leakage — learning from the answer — and is
   banned. See `docs/DATA_STANDARD.md` for the exact list.
5. **All work enters through a reviewed pull request.** No direct commits to main.
   Each PR goes through the review gate.
6. **Every claim needs runnable evidence.** If a PR states a number, the exact
   command and the hashed data that produce it must be in the PR. Result-claiming
   changes (anything that moves or asserts a metric) also need the founder's
   one-paragraph sign-off before they land.

## Repo map

The system is built in layers, each landing as its own reviewed PR, in this order:

```
data           →   datasets + a manifest hashing every file
physics tools  →   the deterministic engine the agent calls (~20 tools)
reasoning agent →  the Fire Physicist itself (the product)
```

You can't trust the agent until you trust its tools, and you can't trust the tools
until you trust the data. Build in that order.

## Where to look

- `docs/DATA_STANDARD.md` — data acquisition, field meanings, and the leakage
  rules (which fields are post-fire and forbidden).
- `REPRODUCTION.md` — the receipt for the physics number: exact command,
  environment, and data hashes.
- `README.md` — the human-facing overview and the proven results so far.
