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
| `qwen/qwen3.7-max` via OpenRouter | 6/10 | 0.5417 | not run; lower open-model dev score | n/a | n/a | $0.012427 |
| `deepseek/deepseek-v4-flash` via OpenRouter | 8/10 | 0.8542 | complete; 150 traces | 0.5884 | 0.7000 | $0.000843 |

## Receipts

- `receipts/r4_harness_debug/clean_gpt55_once/dev_resume_receipt.json`
- `receipts/r4_harness_debug/clean_gpt55_once/holdout150_gpt55_receipt.json`
- `receipts/r4_harness_debug/openrouter/qwen_dev/edge10_qwen_receipt.json`
- `receipts/r4_harness_debug/openrouter/deepseek_dev/edge10_deepseek_receipt.json`
- `receipts/r4_harness_debug/openrouter/deepseek_holdout/validation150_deepseek_receipt.json`
