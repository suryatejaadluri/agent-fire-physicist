# R4 Reasoning Harness Iteration Ledger

## Root-Cause Debug

April zero-tool-call smoke failed because the product-layer call path used a
single chat completion with precomputed `tool_outputs` embedded in the user
payload. No callable tool schema or native function-calling mode was supplied to
the provider, so the model had no API-level mechanism to make tool calls.

The R4 harness uses `evidence_pack` mode: the harness executes a fixed,
leak-free physics tool transcript for each building, then requires the model's
final answer to cite returned tool values. This removes provider/tool-choice
ambiguity while preserving the product rule that decisions are grounded in
pre-fire and real-time evidence only.

Request-debug receipt:
`receipts/r4_harness_debug/clean_gpt55_once/request_debug_first_building.json`

## Frozen Config

Config hash: `52378840ee1adc34454244a7513678af502262c440c0f7c7ea4ae28acb12e300`

Prompt version: `r4-tool-loop-v2-evidence-pack`

The dev set is the frozen edge-case set. The clean gpt-5.5 dev score is
`9/10` and dev AUC is `0.8750`.

## Held-Out Execution

gpt-5.5 held-out status: complete; 150 traces.

If complete, the gpt-5.5 held-out AUC is `0.6446` and
P@20 is `0.7556`. If blocked, no gpt-5.5 held-out AUC is
claimed.

## OpenRouter Bench

The OpenRouter runs used the same evidence-pack prompt/config and wrote
per-building traces plus token-cost receipts.

| Model | Dev score | Dev AUC | Held-out status | Held-out AUC | P@20 | Cost/building |
|---|---:|---:|---|---:|---:|---:|
| `openai/gpt-5.5` via OpenClaw | 9/10 | 0.8750 | complete; 150 traces | 0.6446 | 0.7556 | not surfaced by provider |
| `qwen/qwen3.7-max` via OpenRouter | 6/10 | 0.5417 | complete; 150 traces | 0.6656 | 0.7419 | $0.011914 |
| `deepseek/deepseek-v4-flash` via OpenRouter | 8/10 | 0.8542 | complete; 150 traces | 0.5884 | 0.7000 | $0.000843 |

## Iteration Directive v2 Round 1

Founder directive v2 split iteration traffic so dev-set variant evaluation used
OpenRouter DeepSeek V4 Flash, while Codex kept code changes and round judgment.
The frozen DeepSeek incumbent was `8/10` on the dev set.

| Variant | Design rationale | DeepSeek dev score | Dev AUC | Cost/building | Receipt |
|---|---|---:|---:|---:|---|
| `round1_gate_matrix` | Tests whether a structured exposure/vulnerability/cascade matrix helps the model apply hard negative gates before assigning risk. | 7/10 | 0.8333 | $0.000721 | `receipts/r4_harness_debug/v2_rounds/round1/gate_matrix/deepseek_receipt.json` |
| `round1_counterevidence` | Tests whether separating destroy and survive evidence reduces over-copying of the deterministic prior and makes conflicts explicit. | 7/10 | 0.7292 | $0.000537 | `receipts/r4_harness_debug/v2_rounds/round1/counterevidence/deepseek_receipt.json` |
| `round1_cascade_first` | Tests whether moving neighborhood/cascade evidence earlier improves edge-zone calls where structure-to-structure spread can dominate. | 6/10 | 0.7917 | $0.001052 | `receipts/r4_harness_debug/v2_rounds/round1/cascade_first/deepseek_receipt.json` |

No round-1 variant beat the frozen DeepSeek incumbent, so v2 did
not trigger a gpt-5.5 confirmation run in round 1.

## Iteration Directive v2 Auxiliary Dev Slice

Round 2 used the founder-approved one-time random auxiliary development slice
to reduce edge-set overfit. The draw receipt records the source pool, excluded
edge/holdout files, overlap checks, random seed, selected IDs, and output hashes.

Auxiliary draw receipt: `receipts/r4_harness_debug/v2_rounds/auxiliary_dev/aux30_draw_receipt.json`

Auxiliary count: `30`

Random seed: `257033529458476374411928263540101009898`

Auxiliary building IDs in draw order:
`224000`, `230467`, `231026`, `218842`, `222760`, `223749`, `221331`
`229450`, `231432`, `209281`, `206090`, `223712`, `208742`, `230345`
`205874`, `213870`, `206259`, `217129`, `218419`, `211900`, `221350`
`210251`, `206029`, `205193`, `229592`, `214570`, `231406`, `220036`
`208191`, `205345`

## Iteration Directive v2 Round 2

Round 2 treated round 1 as evidence that orchestration-order variants were
likely exhausted. The three round-2 variants kept the frozen evidence tool
order and instead tested gate calibration, structured uncertainty, and
self-consistency reasoning.

The frozen DeepSeek edge incumbent was `8/10`.
The frozen auxiliary DeepSeek baseline was `17/30`.
The frozen edge+aux reference was `25/40`.

| Variant | Dimension tested | DeepSeek edge score | DeepSeek aux score | DeepSeek edge+aux score | Edge+aux AUC | Cost/building | Receipt |
|---|---|---:|---:|---:|---:|---:|---|
| `round2_calibrated_gates` | Per-gate calibrated physics ledger | 7/10 | 20/30 | 27/40 | 0.7586 | $0.000962 | `receipts/r4_harness_debug/v2_rounds/round2/calibrated_gates/deepseek_edge_aux_receipt.json` |
| `round2_structured_uncertainty` | Structured uncertainty and conflict bands | 8/10 | 14/30 | 22/40 | 0.6599 | $0.001112 | `receipts/r4_harness_debug/v2_rounds/round2/structured_uncertainty/deepseek_edge_aux_receipt.json` |
| `round2_self_consistency` | Three-pass self-consistency judge | 9/10 | 18/30 | 27/40 | 0.7586 | $0.000941 | `receipts/r4_harness_debug/v2_rounds/round2/self_consistency/deepseek_edge_aux_receipt.json` |

gpt-5.5 confirmation on `round2_self_consistency` scored `6/10` on edge, `13/30` on aux, and `19/40` combined with edge+aux AUC `0.7335`.

Confirmation receipt: `receipts/r4_harness_debug/v2_rounds/round2/self_consistency/gpt55_edge_aux_receipt.json`

Round verdict: DeepSeek found one candidate above the edge gate, but gpt-5.5
did not confirm it. The incumbent therefore remains the frozen gpt-5.5 config.
No validation150 holdout run was made in round 2.

Convergence verdict: rounds 1 and 2 are two consecutive rounds with no
gpt-5.5-confirmed improvement. Per the founder convergence rule, R4 harness
iteration stops here and reports honest convergence rather than forcing another
round.

## Qwen Holdout Completion

Directive v2 asked for a Qwen validation150 leg in the final 3-way table,
so Qwen was run once on the frozen config after the incumbent stayed unchanged.
The completed Qwen receipt reports `150`
traces, AUC `0.6656`, P@20 `0.7419`, accuracy
`0.6867`, and cost/building `$0.011914`.

Receipt: `receipts/r4_harness_debug/openrouter/qwen_holdout/validation150_qwen_receipt.json`

Sharding note: a first Qwen sharded attempt was rejected by the full resume
validator because sliced shards built a sliced toolkit context, producing prompt
hash mismatches. Those stale traces were moved out of the repo and not claimed.
The final Qwen receipt was written only after the full trace resume validation
passed.

## Final Verdict

Founder decision on 2026-07-05: the R4 iteration thread is terminated.
The historical receipt is valuable: the tool loop was fixed and proven,
but per-building reasoning did not beat the deterministic prior on this data.

- Clean gpt-5.5 edge-dev score was `9/10` with AUC `0.8750`; this was edge-case-specific.
- Held-out gpt-5.5 AUC was `0.6446` with P@20 `0.7556`.
- Held-out Qwen AUC was `0.6656` with P@20 `0.7419`.
- Held-out DeepSeek V4 Flash AUC was `0.5884` with P@20 `0.7000`.
- Round 1 variant scores were `7/10, 7/10, 6/10` and did not beat the
frozen incumbent.
- Round 2 produced one DeepSeek candidate, but gpt-5.5 confirmation rejected it;
the incumbent stayed frozen.
- Companion blind-spot receipts show severity remains near-null across three
intelligence tiers, supporting the data-gap interpretation: reasoning cannot
extract signal that the available inputs do not carry.

This PR is final historical evidence. Do not continue iterating it and do not
merge without founder sign-off.

## Receipts

- `receipts/r4_harness_debug/clean_gpt55_once/dev_resume_receipt.json`
- `receipts/r4_harness_debug/clean_gpt55_once/holdout150_gpt55_receipt.json`
- `receipts/r4_harness_debug/openrouter/qwen_dev/edge10_qwen_receipt.json`
- `receipts/r4_harness_debug/openrouter/qwen_holdout/validation150_qwen_receipt.json`
- `receipts/r4_harness_debug/openrouter/deepseek_dev/edge10_deepseek_receipt.json`
- `receipts/r4_harness_debug/openrouter/deepseek_holdout/validation150_deepseek_receipt.json`
- `receipts/r4_harness_debug/v2_rounds/round1/gate_matrix/deepseek_receipt.json`
- `receipts/r4_harness_debug/v2_rounds/round1/counterevidence/deepseek_receipt.json`
- `receipts/r4_harness_debug/v2_rounds/round1/cascade_first/deepseek_receipt.json`
- `receipts/r4_harness_debug/v2_rounds/auxiliary_dev/aux30_draw_receipt.json`
- `receipts/r4_harness_debug/v2_rounds/round2/frozen_aux30/deepseek_aux30_receipt.json`
- `receipts/r4_harness_debug/v2_rounds/round2/calibrated_gates/deepseek_edge_aux_receipt.json`
- `receipts/r4_harness_debug/v2_rounds/round2/structured_uncertainty/deepseek_edge_aux_receipt.json`
- `receipts/r4_harness_debug/v2_rounds/round2/self_consistency/deepseek_edge_aux_receipt.json`
- `receipts/r4_harness_debug/v2_rounds/round2/self_consistency/gpt55_edge_aux_receipt.json`
- `receipts/r4_harness_debug/v2_rounds/auxiliary_dev/aux30_buildings.csv`
- `receipts/r4_harness_debug/v2_rounds/auxiliary_dev/edge10_plus_aux30_buildings.csv`

## Trace Artifacts

The claim-proof script re-derives displayed scores, AUC, accuracy, and P@20
from committed per-building trace JSON plus the committed label-source manifest.
Receipt metric fields are checked against the trace-derived values and the script
fails if they disagree.

Label-source manifest: `receipts/r4_harness_debug/trace_label_sources.json`

| Claim | Trace count | Label source | Trace selector |
|---|---:|---|---|
| `gpt_dev.edge10` | 10 | `data/test_buildings_10.csv` | `edge10_` |
| `gpt_holdout.edge10` | 10 | `data/test_buildings_10.csv` | `edge10_` |
| `gpt_holdout.validation150` | 150 | `data/ground_truth_150.json` | `validation150_` |
| `qwen_dev` | 10 | `data/test_buildings_10.csv` | all manifest traces |
| `qwen_holdout` | 150 | `data/ground_truth_150.json` | all manifest traces |
| `deepseek_dev` | 10 | `data/test_buildings_10.csv` | all manifest traces |
| `deepseek_holdout` | 150 | `data/ground_truth_150.json` | all manifest traces |
| `round1_gate_matrix` | 10 | `data/test_buildings_10.csv` | all manifest traces |
| `round1_counterevidence` | 10 | `data/test_buildings_10.csv` | all manifest traces |
| `round1_cascade_first` | 10 | `data/test_buildings_10.csv` | all manifest traces |
| `round2_frozen_aux30` | 30 | `receipts/r4_harness_debug/v2_rounds/auxiliary_dev/aux30_buildings.csv` | all manifest traces |
| `round2_calibrated_gates` | 40 | `receipts/r4_harness_debug/v2_rounds/auxiliary_dev/edge10_plus_aux30_buildings.csv` | all manifest traces |
| `round2_structured_uncertainty` | 40 | `receipts/r4_harness_debug/v2_rounds/auxiliary_dev/edge10_plus_aux30_buildings.csv` | all manifest traces |
| `round2_self_consistency` | 40 | `receipts/r4_harness_debug/v2_rounds/auxiliary_dev/edge10_plus_aux30_buildings.csv` | all manifest traces |
| `round2_self_consistency_gpt` | 40 | `receipts/r4_harness_debug/v2_rounds/auxiliary_dev/edge10_plus_aux30_buildings.csv` | all manifest traces |
