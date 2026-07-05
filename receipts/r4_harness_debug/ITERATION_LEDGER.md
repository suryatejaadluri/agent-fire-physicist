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
The frozen gpt-5.5 incumbent remained `9/10` on the dev set; the frozen
DeepSeek incumbent was `8/10`.

Three distinct variants were evaluated on the 10-case dev set with DeepSeek V4
Flash:

| Variant | Design rationale | DeepSeek dev score | Dev AUC | Cost/building | Receipt |
|---|---|---:|---:|---:|---|
| `round1_gate_matrix` | Gate-first exposure / vulnerability / cascade matrix to force hard-negative checks before risk assignment. | 7/10 | 0.8333 | $0.000721 | `receipts/r4_harness_debug/v2_rounds/round1/gate_matrix/deepseek_receipt.json` |
| `round1_counterevidence` | Separate destroy evidence from survive evidence so conflicts are explicit before final probability. | 7/10 | 0.7292 | $0.000537 | `receipts/r4_harness_debug/v2_rounds/round1/counterevidence/deepseek_receipt.json` |
| `round1_cascade_first` | Move neighborhood and cascade evidence earlier for edge-zone cases where structure-to-structure spread can dominate. | 6/10 | 0.7917 | $0.001052 | `receipts/r4_harness_debug/v2_rounds/round1/cascade_first/deepseek_receipt.json` |

The per-building results for each variant are in the receipt `metrics.per_building`
arrays. No variant beat the frozen DeepSeek incumbent score of `8/10`, so v2 did
not trigger a gpt-5.5 confirmation run. Because the already-confirmed frozen
gpt-5.5 incumbent was at the target band (`9/10`), the incumbent config stayed
frozen at hash `52378840ee1adc34454244a7513678af502262c440c0f7c7ea4ae28acb12e300`.

## Qwen Holdout Completion

Directive v2 asked for a Qwen validation150 leg in the final 3-way table, so
Qwen was run once on the frozen config after the incumbent stayed unchanged.
The completed Qwen receipt reports 150 traces, AUC `0.6656`, P@20 `0.7419`,
accuracy `0.6867`, and cost/building `$0.011914`.

Receipt:
`receipts/r4_harness_debug/openrouter/qwen_holdout/validation150_qwen_receipt.json`

Sharding note: a first Qwen sharded attempt was rejected by the full resume
validator because sliced shards built a sliced toolkit context, producing prompt
hash mismatches. Those stale traces were moved out of the repo and not claimed.
The runner now builds the full toolkit context before selecting shard rows; the
final Qwen receipt was written only after the full 150-trace resume validation
passed.

## Receipts

- `receipts/r4_harness_debug/clean_gpt55_once/dev_resume_receipt.json`
- `receipts/r4_harness_debug/clean_gpt55_once/holdout150_gpt55_receipt.json`
- `receipts/r4_harness_debug/openrouter/qwen_dev/edge10_qwen_receipt.json`
- `receipts/r4_harness_debug/openrouter/deepseek_dev/edge10_deepseek_receipt.json`
- `receipts/r4_harness_debug/openrouter/deepseek_holdout/validation150_deepseek_receipt.json`
- `receipts/r4_harness_debug/openrouter/qwen_holdout/validation150_qwen_receipt.json`
- `receipts/r4_harness_debug/v2_rounds/round1/gate_matrix/deepseek_receipt.json`
- `receipts/r4_harness_debug/v2_rounds/round1/counterevidence/deepseek_receipt.json`
- `receipts/r4_harness_debug/v2_rounds/round1/cascade_first/deepseek_receipt.json`
