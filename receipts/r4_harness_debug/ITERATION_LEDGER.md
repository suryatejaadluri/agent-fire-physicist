# R4 Reasoning Harness Iteration Ledger

## Root-Cause Debug

April zero-tool-call smoke failed because the product-layer call path used a
single chat completion with precomputed `tool_outputs` embedded in the user
payload. No callable tool schema or native function-calling mode was supplied to
the provider, so the model had no API-level mechanism to make tool calls.

The first R4 pass fixed this with a ReAct-style JSON loop, but the model often
made only one or two minimal calls before finalizing. That satisfied the
precondition but underused available physics evidence.

The round 1 request-debug receipt records the provider-adapter state for one
building:

- `native_tool_schemas_present=false`
- `tool_choice=not_applicable_openclaw_cli_no_native_tool_choice`
- parser expects JSON text actions, not provider-native tool-call blocks
- visible payload omits precomputed `tool_outputs`

Receipt: `receipts/r4_harness_debug/round1/request_debug_first_building.json`

## Round 1

Design change: `evidence_pack` harness mode.

Rationale: execute a fixed leak-free evidence pack of physics tools for every
building before the model's final judgment, then require the final answer to cite
returned tool values. This removes provider/tool-choice ambiguity while still
making the reasoning agent use actual tool results. Physics/model/scoring code
is unchanged.

Mandatory evidence tools:

- `get_distance_to_perimeter`
- `get_fire_zone`
- `get_vegetation_dryness`
- `get_canopy_cover`
- `get_fuel_model`
- `get_ember_exposure`
- `get_wind_exposure`
- `get_terrain_features`
- `get_neighborhood`
- `get_cascade_potential`

Config hash: `1c138890a1f6f35ef6f00dd65b196fe0dc24d308934afb1ffe680420aa27d9e2`

Prompt version: `r4-tool-loop-v2-evidence-pack`

Dev set: frozen 10 edge cases.

Dev score: `10/10`.

Notes:

- All 10 edge traces have 10 genuine tool calls.
- All 10 final answers cite returned tool values.
- Payload leakage checks passed.
- This reaches the target, so the config is frozen for one held-out 150-building
  run. No additional dev prompt iteration is planned before holdout.

## Clean Holdout Execution

The first held-out attempt was stopped before metric computation because two
gpt-5.5 processes overlapped on the same trace directory. Those partial traces
are retained as a contaminated operational artifact and are not used for any
reported metric.

Clean gpt-5.5 execution used a fresh trace directory:
`receipts/r4_harness_debug/clean_gpt55_once/`.

The same frozen config hash was used:
`1c138890a1f6f35ef6f00dd65b196fe0dc24d308934afb1ffe680420aa27d9e2`.

Clean gpt-5.5 dev resume score: `9/10`.

gpt-5.5 held-out status: blocked at `86/150` validation traces by Codex
subscription quota. No gpt-5.5 held-out AUC is computed or claimed. Receipt:
`receipts/r4_harness_debug/clean_gpt55_once/holdout150_gpt55_receipt.json`.

Harness retry fix during validation: gateway timeout, gateway closed, abnormal
closure, and gateway-not-ready transport failures are retryable. This is a
provider-adapter robustness fix only; it does not change prompts, physics,
scoring, thresholds, labels, or any per-building decision rule.

## OpenRouter Bench

The OpenRouter runs used the same evidence-pack prompt/config and wrote
per-building traces plus token-cost receipts.

| Model | Dev score | Dev AUC | Holdout status | Holdout AUC | P@20 | Cost/building |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| openai/gpt-5.5 via OpenClaw | 9/10 clean resume | 0.875 | blocked by quota at 86/150 | not claimed | not claimed | not surfaced by OpenClaw |
| qwen/qwen3.7-max | 6/10 | 0.5417 | not run; lower dev score | n/a | n/a | $0.012427 |
| deepseek/deepseek-v4-flash | 8/10 | 0.8542 | complete, one held-out run | 0.5884 | 0.70 | $0.000843 |

OpenRouter receipts:

- `receipts/r4_harness_debug/openrouter/qwen_dev/edge10_qwen_receipt.json`
- `receipts/r4_harness_debug/openrouter/deepseek_dev/edge10_deepseek_receipt.json`
- `receipts/r4_harness_debug/openrouter/deepseek_holdout/validation150_deepseek_receipt.json`
