# The acquisition scout (ADR-002 P3)

The scout is the AI-judgment layer ABOVE the acquisition spine's plan line
(ADR-002 decisions 1 and 9). Given an event brief — what fire, roughly where
and when, which variables — it produces a **draft** `PLAN.yaml` plus a
`DISCOVERY.md` write-up, and both enter through a pull request where a human
judges the plan rather than authoring it. The scout lives in `scripts/`
because discovery is judgment, not the determinism `src/` requires.

The division of labor is absolute:

- **The scout proposes.** It reads the catalog, runs read-only discovery
  (service metadata, STAC searches, web search, count/statistics probes),
  weighs candidates, and writes reviewable text.
- **Deterministic code disposes.** `scripts/scout_acquisition.py` provides
  the scaffolding (catalog access, templates, the emit gate); the executor —
  which the scout never invokes — fetches bytes only after the plan PR is
  reviewed and the proposed sources are registered.
- **No receipt field is ever written by an AI.** The scout's output is a
  proposal; every receipt downstream is computed by the spine.

## The workflow

An orchestrating agent (or a human) runs the loop:

```
1. Write BRIEF.yaml                       # the question, roughly posed
2. scripts/scout_acquisition.py context BRIEF.yaml
                                          # catalog coverage, gaps, and the
                                          # discovery instructions (below)
3. scripts/scout_acquisition.py scaffold BRIEF.yaml <draft_dir>
                                          # lay out the draft skeleton
4. DISCOVER (the judgment part):          # read-only probes + web research;
   fill PLAN.yaml, DISCOVERY.md,          # record every rejected candidate
   SOURCES.draft.yaml                     # and every availability claim
5. scripts/scout_acquisition.py validate <draft_dir>
                                          # the emit gate — loop 4-5 until
                                          # ZERO FAILs
6. Open a PR with the draft directory     # a human judges the plan
```

The P3 success metrics (ADR-002 phasing) are human-minutes from question to
reviewable plan, and reviewer rejection rate. The committed demo
(`docs/fetch/scout-demo-tubbs2017/`) went brief → validator-clean in under
9 minutes; record the number for each run in its PR.

## The brief

```yaml
schema: scout_brief_v1
event: tubbs2017                  # lowercase [a-z0-9_]
name: Tubbs Fire
region:
  description: Sonoma/Napa counties, CA — Santa Rosa, Calistoga corridor
  bbox: [-122.80, 38.42, -122.53, 38.65]   # rough WGS84 envelope
dates: {start: "2017-10-08", end: "2017-10-31"}   # rough; dates or datetimes
variables: [damage_labels, perimeter, dem, ...]   # variables.yaml names
notes: optional free text
```

A brief that names a variable not in `variables.yaml` is refused: adding a
canonical variable is spine work (a reviewed catalog change), not scout
territory.

## The draft directory

| file | role |
|---|---|
| `BRIEF.yaml` | the input brief, copied for provenance |
| `PLAN.yaml` | the draft plan (`acquisition_plan_v1`) — the deliverable |
| `DISCOVERY.md` | candidates considered and REJECTED with reasons; license notes; availability rationale with citations |
| `SOURCES.draft.yaml` | full SourceSpec (exact `sources.yaml` schema) for every unregistered source the plan references; empty `{}` if none |

`DISCOVERY.md` must contain three sections, machine-checked by the
validator:

- **`## Availability rationale`** — a table with one row per plan request:
  `| request_id | expected_class | rationale |`. The class must be one of
  `forecast_clean` / `event_window` / `post_event_evaluation_only`; the
  rationale states WHY, with citations. This is the scout's *prediction*;
  the temporal law computes the truth at fetch time, and a mismatch on a
  receipt is signal, not noise.
- **`## Candidates considered and rejected`** — every candidate that lost,
  and the reason. An empty rejection log means the scout didn't look.
- **`## License notes`** — terms for every planned and proposed source.

## The emit gate (`validate`)

The scout may not emit a draft until `validate` reports zero FAILs:

| check | refuses |
|---|---|
| `files_present` / `brief` | missing PLAN.yaml, DISCOVERY.md, or brief |
| `draft_sources` | SOURCES.draft.yaml entries that would not survive registration (loaded through the registry's own loader: schema, https, license, temporal model, negative-control key, connector rules) or that shadow a registered id |
| `plan_schema` | anything the P1 plan validator refuses — including any source neither registered nor drafted (ADR-002 decision 10), and any `registered_only` source (drafted or not: unverifiable sources are recorded, never planned) |
| `event_matches_brief` / `window_overlaps_brief` / `bbox_overlaps_brief` | a plan about a different event, time, or place than the brief |
| `discovery_sections` / `citations` | missing/empty required sections; a DISCOVERY.md with no https citation at all |
| `availability_rationale` | any request without a rationale row, an unknown class, or an empty rationale |
| `eval_only_flagged` | an eval-only variable (damage labels) declared as anything but `post_event_evaluation_only` |
| `leakage_out_fields` | post-fire vocabulary (`damage`, `destroy`, `contain`, `burn`, ...) in a non-eval request's proposed `out_fields` — the same token list `src/fetch/verify.py` enforces post-fetch, applied at draft time |

Structural guardrails not in the table: the scout module never imports the
executor, the connectors, or an HTTP client (pinned by test), and a plan
cannot name an output path under `receipts/` or outside the pack (P1 rules).

A brief variable the scout CANNOT honestly cover is recorded in DISCOVERY.md
as a blocker with an unblock path — never faked into the plan. The Tubbs
demo's building-footprints lane is the worked example.

## The discovery instructions (prompt)

`context` renders these deterministically from the brief and the live
catalog — coverage per wanted variable (with catalog notes), gaps, the
deliverables list, and the hard rules. The rules, verbatim from
`scripts/scout_acquisition.py::SCOUT_RULES`:

1. You PROPOSE; you never fetch (ADR-002 decision 1). Read-only discovery
   probes (service metadata, STAC search, web search) are allowed;
   downloading event data is not. The executor is not yours to run.
2. Every plan request must reference a registered source_id, OR your draft
   must propose the full SourceSpec in SOURCES.draft.yaml (exactly the
   sources.yaml schema; ADR-002 decision 10). No spec, no plan entry — the
   validator refuses.
3. A source you could not verify as reachable/plannable gets
   `status: registered_only` in your draft: it is recorded as a proposal or
   blocker in DISCOVERY.md, and the plan may NOT reference it.
4. DISCOVERY.md must carry: an 'Availability rationale' table (one row per
   request: request id, expected temporal class, WHY — with citations), a
   'Candidates considered and rejected' section (every candidate you turned
   down, with the reason), and a 'License notes' section.
5. eval_only variables (damage labels) are evaluation-only by law: declare
   them post_event_evaluation_only and never propose them near an input path.
6. The leakage vocabulary runs on your proposed out_fields: no post-fire
   tokens (damage/destroy/contain/burn/...) on non-eval variables.
7. Cite everything you assert: service URLs, dataset DOIs, publication dates.
   An availability claim without a citation is a guess wearing a suit.
8. Honesty over convenience: when availability cannot be proven, say so and
   classify conservatively — the temporal law will anyway.

## After the PR

Review sits exactly at the plan line (ADR-002 decision 6): a human judges
the plan and the proposed SourceSpecs. On acceptance, proposed sources move
from `SOURCES.draft.yaml` into `src/fetch/catalog/sources.yaml` (same PR or
the merge commit), the draft `PLAN.yaml` moves to `data/events/<event>/`,
and only then may `scripts/run_plan.py` execute it. Rejections feed the P3
rejection-rate metric — record them.
