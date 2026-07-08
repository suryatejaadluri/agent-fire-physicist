# ADR-001: The repository is a measurement lab — spine and leaves

Status: ACCEPTED by founder 2026-07-07 ("Let's build the new repo structure"). Sources: two blind architecture designs (architecture-design-a/b-2026-07-06, vault) + orchestrator pre-registration (timestamped before both) + founder clean-slate session 2026-07-07 (decisions 9-11). Convergent findings adopted as decisions; divergences resolved explicitly below.

## Context

The repo was built when the product thesis was the Fire Physicist agent. That thesis closed (PR #18). What accumulated instead is the venture's durable asset: locked per-event datasets, a deterministic physics engine, and a trustworthy-measurement apparatus (receipts, gates, sealed replay, no-fit guardrails). Five-plus product hypotheses now consume this same substrate, and the current layout entangles them: hypothesis branches carry ~842K-line diffs, shared test infra is stranded on branches, bulky run traces get committed to code history, and experiments rewrite spine files.

## Decision

1. **Spine** = `src/` + gate-entrypoint scripts (a public API — the external review protocol calls these paths; they never move without shims) + `data/` manifests + committed reference receipts. The spine changes only through the heavy gate lane with founder sign-off.
2. **Data becomes event packs**: `data/events/<event>/` with a per-event `MANIFEST.sha256` (la2025 is already the template; camp2018 migrates mechanically). Data is indexed by event, never by hypothesis; products never own data.
3. **Experiments are additive directories on main**: `experiments/<name>/` with a `HYPOTHESIS.md` (claim, buyer, pre-registered kill criteria, decision date, status) — merged EARLY through a light gate lane. Branches are PR vehicles only, never registries. Killing a hypothesis = one deletion PR + a 5-line postmortem in `attic/` + an archive tag.
4. **One-way dependency law, machine-enforced** (AST test, house-style): `experiments/ → src/ → nothing`. Products never import each other. Anything two experiments need is spine and lands via its own PR first.
5. **Receipts split**: `receipts/reference/` (small, committed, gate-enforced, keeps the receipt_history supersession pattern) vs `receipts/runs/` (a small receipt.json + `TRACES.sha256` committed; bulky trace bodies live in the data store, hashed not tracked — the discipline that would have spared PR #18 three gate rounds).
6. **Gate lanes derive from files touched, never PR labels** (extends gate rule H2): `experiments/**` = light lane (no full benchmark re-run — a large review-quota saving); `src/** + manifests + reference receipts` = heavy lane + founder gate; ops = infra lane.
7. **Two extractions, the only real refactors**: (a) per-building feature assembly out of the closed agent runtime into `src/features/` — it is the enrichment product's deliverable and must not be entangled with a dead thesis; (b) a shared receipt writer/verifier `src/receipts.py` replacing four hand-rolled schemas. Additionally the run harness gets parameterized (model/prompt/toolset/temperature as config extending SealedRunConfig) so variant studies stop rewriting orchestrator code.
8. **Products** (`products/<name>/`) appear only AFTER the Jul 20 bridge chooses; until then hypotheses live as experiments with a `LEDGER.md` registry mirroring the Notion Wedge Ledger.
9. **The spine is capability, not a wedge** (founder clean-slate ruling, Jul 7): the durable layers are fetch / prep / analyze / harness — everything reusable across any catastrophe question. `src/fetch/` becomes a first-class spine package: acquisition promoted from manual scripts to receipt-producing, agent-callable code (source, license, temporal availability per H7, hash manifest per fetch). The full agentic acquisition-orchestrator vision is deferred to ADR-002 (post-bridge scope); this ADR only reserves the layer and its contract: fetch output = an event pack under `data/events/`.
10. **The harvest rule**: an experiment is not DONE (killed or merged) until anything reusable it built — a connector, a cleaning routine, an analysis op — is promoted into `src/` via its own PR. Enforced in the experiment PR template and the kill-PR checklist. This is the mechanism that makes the repo compound instead of accumulate; capability buried in dead analyses is the data-science-repo failure mode this ADR exists to prevent.
11. **Business-shape guard** (grounded in research-horizontal-vs-vertical-2026-07-07): the spine is internal capability — the factory, never the product. Any proposal to externalize spine layers (API, platform, multi-industry offering) is a Decision Gate item for a dated bridge, never an incremental PR.

## Explicitly rejected

- **Repo rename** — unanimous blind verdict against: the last rename broke environment shebangs (documented in reproduction receipts) and receipts cite commit hashes. The brand lives in products, not the git URL.
- **Repo split** — extraction criterion: only when an external user must run code without the locked data.
- **DVC/LFS/MLflow/W&B** — sha256 manifests are sufficient, greppable, and already law; no second source of truth.
- **History rewrites; per-experiment leakage exceptions; product scaffolding pre-bridge; multi-peril generalization within 6 months.**

## Migration (mostly-mechanical PR sequence)

M0 branch triage — land stranded shared tests from hypothesis branches onto main, then close branches. M1 receipts re-home (reference/ vs runs/). M2 data/events packs. M3 one PR per live hypothesis into experiments/ with HYPOTHESIS.md. M4 orientation re-center: CLAUDE.md spine-rules + per-experiment context files; merge duplicate CI workflows; fix the AGENTS.md ghost (dispatch templates referenced a file that never existed). M5 feature/receipt extractions (the two refactors), heavy lane. Naming hygiene rider: audit-finding IDs get an `F-` prefix henceforth; `H-` codes belong to gate rules alone.

## Implementation status (as of the final honesty sweep, 2026-07-08)

Honest ledger of which decisions are real (merged, machine-enforced where the decision calls for it) versus deferred or blocked. A gap listed here is tracked, not silent.

Real today:

- **Decision 1** (spine): `src/` + gate-entrypoint `scripts/` + `data/` manifests + `receipts/reference/` all committed; the heavy-lane rule is declared in `.github/PULL_REQUEST_TEMPLATE.md`.
- **Decision 2** (event packs, M2): `data/events/{camp2018,la2025,marshall2021}/`, each with its own `MANIFEST.sha256`.
- **Decision 3** (experiments additive on main, M3): `experiments/{fhsz-audit,model-validation-receipts,wrc-enrichment}/`, each with `HYPOTHESIS.md`, registered in `experiments/LEDGER.md`; one kill executed with its postmortem in `attic/smoke-exposure/`.
- **Decision 4** (one-way dependency law): machine-enforced by the AST test `tests/test_dependency_law.py`.
- **Decision 5** (receipts split, M1): `receipts/reference/` (gate-enforced, receipt_history supersession) vs `receipts/runs/` (receipt.json + `TRACES.sha256`; bulky traces hashed, not tracked).
- **Decision 6** (lanes from files touched): declared as the mandatory lane checklist in the PR template and enforced by the external review gate (rule H2); there is no in-repo test for it, by design.
- **Decision 7** (the two extractions + harness parameterization, M5): `src/features/` (assembly, leakage), shared receipt writer/verifier `src/receipts.py`, and `SealedRunConfig` carrying model/prompts/toolset/temperature as config.
- **Decision 8** (no products pre-bridge): no `products/` directory exists; hypotheses live only in `experiments/` + `LEDGER.md`.
- **Decision 9** (fetch spine): `src/fetch/` landed as a first-class spine package; its full scope is governed by ADR-002 (see that ADR's own ledger).
- **Decision 10** (harvest rule): encoded as a mandatory checklist section in the PR template — review-enforced, not machine-enforced.
- **Decision 11** (business-shape guard): a decision-gate process rule; nothing to enforce in code until an externalization proposal exists.
- Migration M0/M1/M2/M3/M5 done (see above); naming-hygiene rider (`F-` prefixes for audit findings) adopted in subsequent audit docs.

Deferred / blocked, tracked:

- **M4, "merge duplicate CI workflows" — NOT done.** `tests.yml` and `gis-cross-check.yml` still duplicate the ruff+pytest steps. Blocked twice over: both job names (`ruff-and-pytest`, `Ruff, pytest, and GIS audit report`) are required branch-protection contexts on `main`, and the push token lacks the `workflow` scope, so no PR from the agent environment can modify `.github/workflows/**`. Founder action: update the required-contexts list in branch protection, then land the merged workflow from an admin-scoped push. The same constraint blocks extending the workflows' hardcoded pip list (no pyyaml on CI), so `scripts/run_plan.py` and `scripts/scout_acquisition.py` are optional-dependency-skipped in the entrypoint import-smoke test on CI while still enforced on environments that have it. The rest of M4 (CLAUDE.md spine rules, AGENTS.md ghost fix, PR template re-center) is done.

## Consequences

New hypotheses cost a directory; killed ones cost a deletion PR; the gate spends its quota where errors compound; agents cold-start into a layout whose shape states the business truth: the lab is the spine, everything else is a lens.
