# ADR-002: The acquisition spine — plans, connectors, receipts

Status: ACCEPTED by founder 2026-07-07 (blanket overnight directive: complete redesign, phase-verified).

## What this is, in plain words

This document decides how our system should go out onto the internet, fetch the raw data it needs about a wildfire event, and store that data in a way we can fully trust later. ("ADR" just means Architecture Decision Record — a short, permanent note that captures one important technical decision and why we made it. This is number 002.) The reason it exists is that our whole product depends on data we didn't create — satellite imagery, weather forecasts, building footprints — and if we're sloppy about how we pull that data in, every later result is quietly poisoned. The core question it answers is: who is allowed to fetch data, how do we prove exactly where each number came from, and how do we make sure we never accidentally cheat by using information that wouldn't have been available at the moment we're pretending to forecast from. What it found is a clean division of labor: an AI agent is allowed to *propose* a plan for what to fetch, but only plain, predictable computer code is allowed to actually fetch and save the bytes — the AI never touches the data itself. It also decided that every fetched file carries a "receipt" (a saved record of exactly which URL, which settings, and which moment produced it), and that the system computes for itself whether each file is safe to use in a forecast rather than trusting a human's say-so. What happens next: the founder reviews and approves this, and then the team builds it in phases, starting by turning our existing scripts into proper reusable "connectors" and proving the new machinery can exactly reproduce a data package we already have.

Two designers wrote independent proposals without seeing each other's work (adr002-design-a-2026-07-07 and adr002-design-b-2026-07-07, vault). Before reading either, the orchestrator wrote down its own predicted answer, timestamped, in the scratchpad file `adr002-preregistration-jarvis.md`. Where both designs agreed, that becomes a firm decision. Where they disagreed, this document resolves it explicitly. And where the orchestrator's own advance guess turned out wrong, that is admitted openly rather than buried.

## Decisions (both designs and the pre-registration agreed on all of these)

**1. The AI proposes; plain code disposes.** An AI agent is only ever allowed to write things a human can review — either an acquisition PLAN (a description of what data to fetch) or a DataRequest that a machine can check for validity. But every actual byte of data that ends up in a package is produced by deterministic connectors. ("Deterministic" means the same input always gives the same output — no guessing, no creativity. A "connector" is a small piece of code that knows how to talk to one specific data source and pull files from it.) The AI is never in the path where real data flows, ever. And no field on a receipt is ever written by an AI.

**2. What we produce is event-pack fragments, each with a receipt.** For a given wildfire event, the output is organized as folders like `data/events/<event>/<layer>/`. Each fragment (a chunk of data) comes with two things. First, a `MANIFEST.sha256` file — a manifest is a list of every file plus its cryptographic hash. (A hash is a short fingerprint computed from a file's contents; if even one byte changes, the fingerprint changes completely, so a hash proves a file is exactly what it was.) Second, an acquisition receipt: a saved record listing the exact web addresses and settings used, the time of retrieval, the data's license, the upstream version identifier, and a classification of *when* this data would have been available in time. These receipts flow through the code in `src/receipts.py` (module M5) and follow the split defined earlier in decision 5 of ADR-001.

**3. We compute whether data was available in time — we don't just take someone's word for it.** This is the stronger version proposed in design B. Every data source carries a description of how it behaves over time — some sources overwrite an archive on a cycle, some keep numbered revisions, some are always-live services. From that, the system automatically computes a label for each fragment, called its `temporal_class`. The possible labels are: `forecast_clean` (this data would genuinely have existed at forecast time), `event_window` (data from during the event itself), or `post_event_evaluation_only` (data that only existed after the fact, useful only for scoring, never for pretending to forecast). The distinction matters because a **forecast** means predicting an outcome using only information available beforehand, while a **hindcast** means "predicting" the past using information you only got later — which looks impressive but is cheating. The system mechanically refuses to let any non-clean fragment into a forecast run. And if a source can't *prove* it was available in time, it is automatically downgraded to evaluation-only. The rule is honesty over convenience.

**4. The Source Registry lives in git, and every source must carry a negative control.** The registry is a version-controlled list of every data source we use. Each entry records that source's data-shape contract, its license, and a spec for how to probe whether its data was available at a given time. Crucially, each source must also carry mandatory negative controls — deliberate checks designed to catch us fooling ourselves. (This generalizes what we call the "HRRR-2018 pattern": a case where we proved a data source was correctly refusing to hand back data that shouldn't exist yet. It bakes skepticism in at the moment of acquisition, not later.)

**5. Harvest what we already have first.** ("Harvest-first" means: before building anything new, gather up and formalize the working code we already wrote.) Phase P0 turns our existing scripts under `scripts/acquire/` into proper connectors plus registry entries. The Phase P1 proof is to take the acquisition we already did for the la2025 event, re-express it as a committed PLAN, and reproduce the locked data package byte-for-byte identically. If the upstream source has drifted since, that drift shows up as a visible difference in the receipt rather than silently corrupting things. The rule: the machinery must be able to reproduce a package we already trust before it is allowed to produce a brand-new one.

## Disagreements, and how they were resolved

**6. There are two ways data gets admitted, with two different gates.** This merges the gate ideas from both designs. A *new* source or a *new* plan enters through a pull request — it is small, human-readable, carries its citations, and a human judges it right at the plan level (design A's approach). But *re-running* an already-registered plan is admitted automatically by machine (design B's approach): the machine checks that the receipt is consistent, independently re-computes the hash, and on a sample basis independently re-fetches the data to check it — so the thing doing the fetching is never allowed to be the sole judge of its own work. (An "oracle" here means the trusted source of truth you check an answer against.) No founder sign-off is needed for routine mechanical data admission. The founder's gate stays where judgment actually matters: on plans, and on anything that frozen, permanent receipts will end up citing.

*Status (2026-07-08): partially implemented. Receipt-consistency and hash re-computation are real (`lock_pack` tamper checks, `acquire_verify`). The sample-basis independent re-fetch admission is NOT implemented — deferred to P4, tracked. Until then, re-locks are guarded by hashes plus the H7 review lane, not by independent re-fetching.*

**7. Two trust tiers.** This is adopted from design B. Some fragments are PROVISIONAL: sealed and auto-validated, usable by experiments within minutes, with their provisional status stamped on anything downstream that uses them. Others are LOCKED: this is the only tier that reference receipts are allowed to cite. Having both tiers answers the operator's real time-pressure (people can start experimenting fast) without weakening the trust in the permanent, frozen receipts.

*Status (2026-07-08): NOT implemented — deferred to P4, tracked. There is no PROVISIONAL lane today; everything admitted through `lock_pack` is effectively LOCKED-tier, and reference receipts cite only that.*

**8. Connectors are written per protocol; the catalog is the shared abstraction.** This is design A's view. We build the `arcgis` and `http_tile` connectors first, because those are literally what our current sources are. The STAC connector comes later, in Phase P2, alongside NDVI data. (STAC and NDVI are just specific data standards/products we'll need down the line.) The pre-registration had guessed we should build STAC first — both designs overturned that guess based on the actual evidence of what our sources are. That reversal is recorded here on purpose, following our leak-check discipline of admitting when an advance prediction was wrong.

**9. The scout lives in `scripts/`, not `src/`.** The scout is the agent that goes looking for new data sources. Discovery is an act of judgment, not the kind of rigid determinism the core spine (`src/`) requires, so it lives in the looser `scripts/` area. What the scout produces — a draft PLAN plus a `DISCOVERY.md` that lists which candidate sources it rejected and its reasoning about each one's license and availability — enters through a pull request for human review.

**10. Growing the registry follows the same harvest rule.** If a plan needs a source that isn't registered yet, that plan's pull request must also add the new source specification in the same request. No fetching from sources that haven't been formally registered.

## Things both designs rejected (and we're keeping those rejections)

We are deliberately not using: heavy ETL or orchestration frameworks, or data lakes (same reasoning that led ADR-001 to reject the DVC tool). We reject putting an AI in the fetch loop. We reject lazy fetching from inside experiments (data should be acquired deliberately, not pulled on-demand mid-experiment). We reject committing raw upstream response bodies into our repository (we keep only `TRACES.sha256` sidecar files as fingerprints). We reject auto-admission into locked manifests. We reject blindly trusting checksums provided by the upstream source. We reject a big-bang retirement of the old `scripts/acquire` code — instead we retire it one source at a time, only after that source's package reproduces byte-for-byte. And we reject building any standing or streaming (always-on) acquisition before the July 20 bridge review — that is a guard on the shape of the business, not just the code.

## Phasing

The build proceeds in numbered phases:

- **P0** — Harvest existing scripts into connectors, and build the registry.
- **P1** — Build the deterministic core substrate, and prove it by reproducing the la2025 package exactly.
- **P2** — A new-event drill: take a fresh event and go from question to a locked data package within a one-hour timebox. Every gap that slows this down becomes a fix to a connector or the catalog. The STAC connector lands in this phase.
- **P3** — The scout agent. This is built only after the core substrate is proven, and its success is measured by two numbers: how many human-minutes it takes to produce a package, and how often reviewers reject its proposals.
- **P4** — Post-bridge only (after July 20): acquiring data *during* a live event, and automating the onboarding of new sources.

## Implementation status (as of the enforcement round, 2026-07-08)

Honest ledger of which decisions are real machine-enforced behavior versus accepted-but-deferred. A decision listed as deferred is a tracked gap, not a silent one.

Real today:

- **Decision 1** (AI proposes, code disposes): `src/fetch` plan/executor/connectors are deterministic; the scout (P3) emits plans only.
- **Decision 2** (event packs + receipts): `src/fetch/pack.lock_pack` is the only door into `data/events/<event>/`; acquisition receipts flow through `src/receipts.py`.
- **Decision 3, first half** (computed `temporal_class`): `src/fetch/types.compute_temporal_class`; unprovable availability degrades to evaluation-only.
- **Decision 3, second half** (forecast entrypoints mechanically refuse non-`forecast_clean` fragments): `scripts/benchmark_gate.py` and `scripts/ablation_perimeter_blind.py` via `src/fetch/admission.py`. camp2018 inputs predate the receipt lane and are exempt by explicit allowlist (temporal law enforced there by H7 review).
- **Decision 4** (registry + negative controls): git-versioned catalog under `src/fetch/catalog/`; every source carries a control or an explicit TODO, and the TODO count is ratcheted (pinned, decrease-only) in `tests/test_fetch_registry.py`.
- **Decision 5** (harvest-first): P0/P1 merged; la2025 reproduced (6/15 files byte-identical, 4 identical modulo volatile metadata such as `retrieved_at`, 2 documented fbfm40 geotransform drifts [client float nondeterminism], 3 legacy run-logs of `scripts/acquire/la_fires.py` superseded by receipts — per-file evidence in `receipts/runs/acquire_la2025_p1_reproduction/proof_table.json`).
- **Decisions 8–10**: stac connector landed in P2; the scout lives in `scripts/` (P3); registry growth rides the same PR as the plan needing it (review-enforced).
- **file_drop connector** (the out-of-band/commercial ingestion lane): built and unit-tested (`src/fetch/connectors/file_drop.py`); awaiting first real use — designated candidate: `usfs_rds_wrc_v1` via a US-network drop (that source has no reachable programmatic distribution; see its `sources.yaml` notes).

Deferred, tracked:

- **Decision 6, sample-refetch admission** — deferred to P4.
- **Decision 7, PROVISIONAL/LOCKED tiers** — deferred to P4.
- **P4 itself** (live-event acquisition, automated source onboarding) is post-bridge by design.

## Status

ACCEPTED by founder 2026-07-07 (blanket overnight directive: complete redesign, phase-verified).
