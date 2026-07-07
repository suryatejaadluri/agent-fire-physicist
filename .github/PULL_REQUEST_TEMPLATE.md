<!-- Read AGENTS.md (completion contract + branch/base hygiene) and CLAUDE.md
     (spine-and-leaves, the laws, builder rules) before opening this PR. -->

## Lane

Declare the gate lane from the files this PR touches (not from what it is "about").
Pick one:

- [ ] **experiment (light lane)** — only `experiments/<name>/**`. No full benchmark
      re-run. Must include a `HYPOTHESIS.md`.
- [ ] **spine (heavy lane, founder gate)** — touches `src/**`, `data/**` manifests,
      gate-entrypoint `scripts/**`, or `receipts/reference/**`. Full benchmark
      re-run + founder one-paragraph sign-off.
- [ ] **ops / infra** — CI, tooling, docs, receipts/runs. No product-metric change.

If more than one box is checked, the highest lane applies (spine > experiment > ops).

## Files touched

| Path / glob | Lane | Why |
| --- | --- | --- |
|  |  |  |

## What changed


## Evidence (commands + output)


## Tests run

<!-- Paste actual `python -m ruff check .` and `python -m pytest` output. -->

## Claims made and how each is computed

<!-- Every number ships with the exact command and the hashed data that produce it.
     No metric is hard-coded — it is computed at run time or it does not exist.
     Result-claiming PRs also need the founder's one-paragraph sign-off. -->

- [ ] Every number in this PR is backed by a runnable command + hashed data above
      (grounded-claims rule), or this PR asserts no numbers.

## Data provenance


## Harvest rule (experiment PRs only)

An experiment is not DONE until every reusable thing it built is promoted into
`src/` by its own PR. Check one:

- [ ] Reusable capability was promoted to `src/` (link the promoting PR): ______
- [ ] Explicitly none — this experiment produced nothing reusable for the spine.
- [ ] N/A — not an experiment PR.
