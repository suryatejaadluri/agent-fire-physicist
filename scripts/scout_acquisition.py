#!/usr/bin/env python3
"""The acquisition scout's deterministic scaffolding (ADR-002 P3, decision 9).

The scout is the LLM-judgment layer ABOVE the plan line: given an event brief
(what fire, roughly where and when, which variables), it drafts an acquisition
``PLAN.yaml`` plus a ``DISCOVERY.md`` write-up (candidates considered and
REJECTED with reasons, license notes, availability rationale with citations).
Judgment lives in the agent that follows ``docs/fetch/SCOUT.md``; this script
supplies everything that must NOT be judgment:

* ``context``  — render the catalog's coverage of the brief, the gaps, and the
  discovery instructions the agent executes (the prompt template, filled in).
* ``scaffold`` — lay out the draft directory with templates.
* ``validate`` — the emit gate: the P1 plan validator plus the scout guardrail
  battery. The scout may not emit a draft until this reports zero FAILs.

The scout NEVER fetches (ADR-002 decision 1): this module must not import the
executor, the connectors, or any HTTP client — a test pins that. Drafts may
only reference registered source_ids, or propose new ones as full SourceSpec
entries in ``SOURCES.draft.yaml`` (same schema as ``sources.yaml``; ADR-002
decision 10) which the validator loads through the registry's own loader.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Mapping

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

import yaml  # noqa: E402

from src.fetch.plan import PLAN_SCHEMA, PlanError, parse_plan  # noqa: E402
from src.fetch.registry import CATALOG_DIR, Catalog, CatalogError, load_catalog  # noqa: E402
from src.fetch.types import TEMPORAL_CLASSES  # noqa: E402
from src.fetch.verify import POST_FIRE_FIELD_TOKENS  # noqa: E402

BRIEF_SCHEMA = "scout_brief_v1"
BRIEF_FILENAME = "BRIEF.yaml"
PLAN_FILENAME = "PLAN.yaml"
DISCOVERY_FILENAME = "DISCOVERY.md"
SOURCES_DRAFT_FILENAME = "SOURCES.draft.yaml"

# DISCOVERY.md sections the validator requires (headings, any level).
RATIONALE_HEADING = "Availability rationale"
REJECTIONS_HEADING = "Candidates considered and rejected"
LICENSE_HEADING = "License notes"

CheckStatus = Literal["PASS", "FAIL"]


class ScoutError(ValueError):
    """The brief or draft violates the scout contract."""


@dataclass(frozen=True)
class Check:
    name: str
    status: CheckStatus
    detail: str

    def as_payload(self) -> dict[str, str]:
        return {"name": self.name, "status": self.status, "detail": self.detail}


@dataclass(frozen=True)
class Brief:
    """The event brief the scout works from: rough, human-written, validated."""

    event: str
    name: str
    region_description: str
    bbox: tuple[float, float, float, float]
    dates: tuple[datetime, datetime]
    variables: tuple[str, ...]
    notes: str = ""


def _parse_brief_date(value: Any, label: str) -> datetime:
    """Accept a date or datetime; a bare date is rough by design (UTC midnight)."""

    if isinstance(value, datetime):
        parsed = value
    else:
        try:
            parsed = datetime.fromisoformat(str(value))
        except ValueError as exc:
            raise ScoutError(f"{label}: not an ISO date/datetime: {value!r}") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def parse_brief(data: Any) -> Brief:
    if not isinstance(data, Mapping):
        raise ScoutError("brief must be a mapping at top level")
    unknown = set(data) - {"schema", "event", "name", "region", "dates", "variables", "notes"}
    if unknown:
        raise ScoutError(f"brief has unknown top-level keys {sorted(unknown)}")
    if data.get("schema") != BRIEF_SCHEMA:
        raise ScoutError(f"brief schema must be {BRIEF_SCHEMA!r}, got {data.get('schema')!r}")

    event = data.get("event")
    if not isinstance(event, str) or not event:
        raise ScoutError("brief.event: must be a non-empty string")
    if not all(c.islower() or c.isdigit() or c == "_" for c in event):
        raise ScoutError(f"brief.event: {event!r} must be lowercase [a-z0-9_]")

    name = str(data.get("name", "")).strip()
    if not name:
        raise ScoutError("brief.name: must be a non-empty string")

    region = data.get("region")
    if not isinstance(region, Mapping) or set(region) - {"description", "bbox"}:
        raise ScoutError("brief.region: expected a mapping with 'description' and 'bbox'")
    bbox_body = region.get("bbox")
    if not isinstance(bbox_body, list) or len(bbox_body) != 4:
        raise ScoutError("brief.region.bbox: must be [min_lon, min_lat, max_lon, max_lat]")
    bbox = tuple(float(v) for v in bbox_body)
    min_lon, min_lat, max_lon, max_lat = bbox
    if not (-180.0 <= min_lon < max_lon <= 180.0 and -90.0 <= min_lat < max_lat <= 90.0):
        raise ScoutError(f"brief.region.bbox: invalid bbox {bbox_body}")

    dates_body = data.get("dates")
    if not isinstance(dates_body, Mapping) or set(dates_body) != {"start", "end"}:
        raise ScoutError("brief.dates: expected a mapping with exactly 'start' and 'end'")
    dates = (
        _parse_brief_date(dates_body["start"], "brief.dates.start"),
        _parse_brief_date(dates_body["end"], "brief.dates.end"),
    )
    if dates[1] < dates[0]:
        raise ScoutError("brief.dates: end is before start")

    variables_body = data.get("variables")
    if not isinstance(variables_body, list) or not variables_body:
        raise ScoutError("brief.variables: must be a non-empty list")

    return Brief(
        event=event,
        name=name,
        region_description=str(region.get("description", "")).strip(),
        bbox=bbox,
        dates=dates,
        variables=tuple(str(v) for v in variables_body),
        notes=str(data.get("notes", "")).strip(),
    )


def load_brief(path: Path) -> Brief:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ScoutError(f"brief file not found: {path}") from exc
    except yaml.YAMLError as exc:
        raise ScoutError(f"{path}: invalid YAML: {exc}") from exc
    return parse_brief(data)


# ---------------------------------------------------------------------------
# Overlay catalog: registered sources + the draft's proposed SourceSpecs,
# validated by the registry's own loader (never a second schema).
# ---------------------------------------------------------------------------


def load_draft_source_ids(draft_path: Path) -> tuple[str, ...]:
    """The proposed source ids, without building the overlay (for reporting)."""

    if not draft_path.exists():
        return ()
    data = yaml.safe_load(draft_path.read_text(encoding="utf-8"))
    if data is None:
        return ()
    if not isinstance(data, Mapping):
        raise ScoutError(f"{draft_path.name}: expected a mapping of source_id -> spec")
    return tuple(str(k) for k in data)


def overlay_catalog(
    draft_path: Path, catalog_dir: Path = CATALOG_DIR
) -> tuple[Catalog, tuple[str, ...]]:
    """Merge SOURCES.draft.yaml over the registered catalog, or refuse loudly.

    Draft entries go through ``load_catalog`` itself — a proposed SourceSpec
    that would not survive registration (missing license, non-https endpoint,
    unknown connector without ``registered_only``...) is refused here, in the
    scout loop, not at review time.
    """

    registered = yaml.safe_load((catalog_dir / "sources.yaml").read_text(encoding="utf-8"))
    draft_ids = load_draft_source_ids(draft_path)
    merged = dict(registered)
    for source_id in draft_ids:
        if source_id in merged:
            raise ScoutError(
                f"draft source {source_id!r} collides with a registered source; "
                "drafts may only propose NEW ids"
            )
    if draft_ids:
        drafts = yaml.safe_load(draft_path.read_text(encoding="utf-8"))
        merged.update(drafts)

    with tempfile.TemporaryDirectory(prefix="scout-overlay-") as tmp:
        tmp_dir = Path(tmp)
        shutil.copy(catalog_dir / "variables.yaml", tmp_dir / "variables.yaml")
        (tmp_dir / "sources.yaml").write_text(
            yaml.safe_dump(merged, sort_keys=False), encoding="utf-8"
        )
        return load_catalog(tmp_dir), draft_ids


# ---------------------------------------------------------------------------
# DISCOVERY.md structure: the availability-rationale table is machine-checked.
# ---------------------------------------------------------------------------


def _section_body(text: str, heading: str) -> str | None:
    """The body under a markdown heading (any level), up to the next heading."""

    pattern = rf"^#{{1,6}}\s+{re.escape(heading)}\s*$(.*?)(?=^#{{1,6}}\s|\Z)"
    match = re.search(pattern, text, flags=re.MULTILINE | re.DOTALL)
    return match.group(1) if match else None


def parse_rationale_table(text: str) -> dict[str, tuple[str, str]]:
    """``request id -> (declared class, rationale)`` from the rationale table.

    Expected shape (documented in docs/fetch/SCOUT.md):

        ## Availability rationale
        | request | expected_class | rationale |
        |---|---|---|
        | tubbs_dins | post_event_evaluation_only | eval-only labels; ... |
    """

    body = _section_body(text, RATIONALE_HEADING)
    if body is None:
        return {}
    rows: dict[str, tuple[str, str]] = {}
    for line in body.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 3 or cells[0] in {"request", ""} or set(cells[0]) <= {"-", ":"}:
            continue
        rows[cells[0]] = (cells[1], cells[2])
    return rows


# ---------------------------------------------------------------------------
# The validation battery — the scout's emit gate.
# ---------------------------------------------------------------------------


def validate_draft(draft_dir: Path, brief: Brief | None = None) -> list[Check]:
    """Run every scout guardrail on a draft directory; FAILs block emission."""

    checks: list[Check] = []
    plan_path = draft_dir / PLAN_FILENAME
    discovery_path = draft_dir / DISCOVERY_FILENAME
    drafts_path = draft_dir / SOURCES_DRAFT_FILENAME

    missing = [p.name for p in (plan_path, discovery_path) if not p.exists()]
    if missing:
        return [Check("files_present", "FAIL", f"draft is missing {missing}")]
    checks.append(Check("files_present", "PASS", "PLAN.yaml and DISCOVERY.md present"))

    if brief is None:
        brief_path = draft_dir / BRIEF_FILENAME
        if not brief_path.exists():
            return checks + [
                Check("brief", "FAIL", "no --brief given and the draft has no BRIEF.yaml")
            ]
        try:
            brief = load_brief(brief_path)
        except ScoutError as exc:
            return checks + [Check("brief", "FAIL", str(exc))]
    checks.append(Check("brief", "PASS", f"brief for event {brief.event!r}"))

    # Proposed sources go through the registry loader itself.
    try:
        catalog, draft_ids = overlay_catalog(drafts_path)
    except (ScoutError, CatalogError) as exc:
        return checks + [Check("draft_sources", "FAIL", str(exc))]
    checks.append(
        Check(
            "draft_sources",
            "PASS",
            f"{len(draft_ids)} proposed SourceSpec draft(s): {sorted(draft_ids)}"
            if draft_ids
            else "no new sources proposed",
        )
    )

    # The P1 plan validator IS the scout's schema gate (ADR-002 decision 1).
    try:
        plan_data = yaml.safe_load(plan_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        return checks + [Check("plan_schema", "FAIL", f"PLAN.yaml: invalid YAML: {exc}")]
    try:
        plan = parse_plan(plan_data, catalog)
    except (PlanError, CatalogError) as exc:
        detail = str(exc)
        if "unknown source" in detail:
            detail += (
                " — an unregistered source may only be planned if the draft proposes "
                f"its full SourceSpec in {SOURCES_DRAFT_FILENAME} (ADR-002 decision 10)"
            )
        return checks + [Check("plan_schema", "FAIL", detail)]
    checks.append(
        Check(
            "plan_schema",
            "PASS",
            f"{len(plan.entries)} requests + {len(plan.transforms)} transforms parse "
            "against the overlay catalog",
        )
    )

    # The plan must be about the brief's event, window, and place.
    if plan.event != brief.event:
        checks.append(
            Check("event_matches_brief", "FAIL", f"plan event {plan.event!r} != brief {brief.event!r}")
        )
    else:
        checks.append(Check("event_matches_brief", "PASS", plan.event))

    win_start, win_end = plan.event_window
    if win_end < brief.dates[0] or win_start > brief.dates[1]:
        checks.append(
            Check(
                "window_overlaps_brief",
                "FAIL",
                f"plan event_window {win_start.date()}..{win_end.date()} is disjoint from "
                f"the brief's dates {brief.dates[0].date()}..{brief.dates[1].date()}",
            )
        )
    else:
        checks.append(Check("window_overlaps_brief", "PASS", "plan window overlaps brief dates"))

    disjoint = [
        entry.request_id
        for entry in plan.entries
        if (
            entry.request.bbox[2] <= brief.bbox[0]
            or entry.request.bbox[0] >= brief.bbox[2]
            or entry.request.bbox[3] <= brief.bbox[1]
            or entry.request.bbox[1] >= brief.bbox[3]
        )
    ]
    if disjoint:
        checks.append(
            Check("bbox_overlaps_brief", "FAIL", f"request bboxes miss the brief region: {disjoint}")
        )
    else:
        checks.append(Check("bbox_overlaps_brief", "PASS", "all request bboxes overlap the brief"))

    # DISCOVERY.md structure: required sections, citations, rationale rows.
    discovery = discovery_path.read_text(encoding="utf-8")
    for heading in (RATIONALE_HEADING, REJECTIONS_HEADING, LICENSE_HEADING):
        body = _section_body(discovery, heading)
        if body is None or not body.strip():
            checks.append(
                Check("discovery_sections", "FAIL", f"DISCOVERY.md lacks a non-empty '{heading}' section")
            )
            break
    else:
        checks.append(Check("discovery_sections", "PASS", "rationale/rejections/license sections present"))

    if "https://" not in discovery:
        checks.append(
            Check("citations", "FAIL", "DISCOVERY.md carries no https:// citation at all")
        )
    else:
        checks.append(
            Check("citations", "PASS", f"{discovery.count('https://')} https citations")
        )

    rationale = parse_rationale_table(discovery)
    problems: list[str] = []
    for entry in plan.entries:
        row = rationale.get(entry.request_id)
        if row is None:
            problems.append(f"{entry.request_id}: no availability-rationale row")
            continue
        declared, why = row
        if declared not in TEMPORAL_CLASSES:
            problems.append(
                f"{entry.request_id}: expected_class {declared!r} not in {list(TEMPORAL_CLASSES)}"
            )
        if not why:
            problems.append(f"{entry.request_id}: empty rationale")
    if problems:
        checks.append(Check("availability_rationale", "FAIL", "; ".join(problems)))
    else:
        checks.append(
            Check(
                "availability_rationale",
                "PASS",
                f"all {len(plan.entries)} requests carry a class + rationale row",
            )
        )

    # Eval-only variables must be flagged as evaluation-only, loudly.
    eval_problems: list[str] = []
    eval_flagged: list[str] = []
    for entry in plan.entries:
        if not catalog.variables[entry.request.variable].eval_only:
            continue
        eval_flagged.append(entry.request_id)
        row = rationale.get(entry.request_id)
        if row is not None and row[0] != "post_event_evaluation_only":
            eval_problems.append(
                f"{entry.request_id}: variable {entry.request.variable!r} is eval_only but "
                f"the draft declares {row[0]!r}"
            )
    if eval_problems:
        checks.append(Check("eval_only_flagged", "FAIL", "; ".join(eval_problems)))
    else:
        checks.append(
            Check(
                "eval_only_flagged",
                "PASS",
                f"eval-only requests declared evaluation-only: {eval_flagged or 'none in plan'}",
            )
        )

    # The leakage vocabulary (verify.py's post-fire token scan) runs at
    # plan-draft time on proposed out_fields for non-eval variables.
    leaks: list[str] = []
    for entry in plan.entries:
        if catalog.variables[entry.request.variable].eval_only:
            continue
        out_fields = str(entry.fetch.get("out_fields", ""))
        fields = [f.strip() for f in out_fields.split(",") if f.strip()]
        hits = [
            f for f in fields if any(token in f.lower() for token in POST_FIRE_FIELD_TOKENS)
        ]
        if hits:
            leaks.append(f"{entry.request_id}: post-fire tokens in out_fields: {hits}")
    if leaks:
        checks.append(Check("leakage_out_fields", "FAIL", "; ".join(leaks)))
    else:
        checks.append(
            Check("leakage_out_fields", "PASS", "no post-fire tokens in any non-eval out_fields")
        )

    return checks


def has_failures(checks: list[Check]) -> bool:
    return any(check.status == "FAIL" for check in checks)


# ---------------------------------------------------------------------------
# The discovery instructions (the prompt template the scout agent follows).
# The full workflow narrative lives in docs/fetch/SCOUT.md; the rules here are
# the machine-adjacent core, rendered deterministically with brief + catalog.
# ---------------------------------------------------------------------------

SCOUT_RULES = """\
HARD RULES (each one is enforced by `scout_acquisition.py validate` or by the
spine itself — violating them wastes your own loop):
1. You PROPOSE; you never fetch (ADR-002 decision 1). Read-only discovery
   probes (service metadata, STAC search, web search) are allowed; downloading
   event data is not. The executor is not yours to run.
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
   classify conservatively — the temporal law will anyway."""

CONTEXT_TEMPLATE = """\
# Scout discovery instructions — {event} ({name})

You are the acquisition scout (ADR-002 P3). Draft an acquisition plan for
this event. Full workflow: docs/fetch/SCOUT.md.

## Brief
- event id: {event}
- region: {region} (bbox {bbox})
- dates (rough): {start} .. {end}
- variables wanted: {variables}
- notes: {notes}

## What the catalog already covers
{coverage}

## Gaps needing discovery
{gaps}

## Your deliverables (in a draft directory)
- PLAN.yaml — schema {plan_schema}; must pass `scout_acquisition.py validate`
- DISCOVERY.md — rationale table + rejection log + license notes, cited
- SOURCES.draft.yaml — full SourceSpec for every unregistered source you plan
  (omit or leave `{{}}` if none)

Loop until clean:
  .venv/bin/python scripts/scout_acquisition.py validate <draft_dir>

{rules}
"""


def render_coverage(brief: Brief, catalog: Catalog) -> tuple[str, str]:
    """The catalog-coverage and gap blocks of the discovery instructions."""

    coverage_lines: list[str] = []
    gap_lines: list[str] = []
    for variable in brief.variables:
        if variable not in catalog.variables:
            raise ScoutError(
                f"brief wants unknown variable {variable!r}; variables.yaml additions are "
                "spine work (a reviewed catalog PR), not scout territory"
            )
        spec = catalog.variables[variable]
        flag = " [eval_only]" if spec.eval_only else ""
        coverage_lines.append(f"- {variable}{flag}:")
        plannable = 0
        for source in catalog.sources_for(variable):
            if source.role != "data":
                continue
            usable = source.status != "registered_only"
            plannable += usable
            state = "plannable" if usable else "registered_only — NOT plannable"
            coverage_lines.append(
                f"    * {source.source_id} ({source.protocol}, temporal={source.temporal.model}, "
                f"{state})"
            )
            if source.notes:
                note = " ".join(source.notes.split())
                coverage_lines.append(f"      note: {note}")
        if plannable == 0:
            coverage_lines.append("    * (no plannable source)")
            gap_lines.append(
                f"- {variable}: no plannable registered source — discover one, judge its "
                "license/availability, and propose its SourceSpec"
            )
    if not gap_lines:
        gap_lines.append(
            "- none by source count; judge per-source suitability for THIS event "
            "(edition vintages, publication dates, footprint imagery years) and "
            "reject-with-reasons anything hindsight-contaminated"
        )
    return "\n".join(coverage_lines), "\n".join(gap_lines)


def render_context(brief: Brief, catalog: Catalog) -> str:
    coverage, gaps = render_coverage(brief, catalog)
    return CONTEXT_TEMPLATE.format(
        event=brief.event,
        name=brief.name,
        region=brief.region_description or "(no description)",
        bbox=list(brief.bbox),
        start=brief.dates[0].isoformat(),
        end=brief.dates[1].isoformat(),
        variables=", ".join(brief.variables),
        notes=brief.notes or "(none)",
        coverage=coverage,
        gaps=gaps,
        plan_schema=PLAN_SCHEMA,
        rules=SCOUT_RULES,
    )


# ---------------------------------------------------------------------------
# Scaffold: the draft directory skeleton the agent fills in.
# ---------------------------------------------------------------------------

DISCOVERY_TEMPLATE = """\
# DISCOVERY — {event} ({name})

<!-- Scout draft. Fill every section; `scout_acquisition.py validate` refuses
     empty sections, missing rationale rows, and uncited availability. -->

## Availability rationale

| request | expected_class | rationale |
|---|---|---|

## Candidates considered and rejected

<!-- one entry per rejected candidate: what it was, why it lost, citation -->

## License notes

<!-- terms for every planned + proposed source -->
"""

PLAN_TEMPLATE = """\
# DRAFT acquisition plan for {event} — scout proposal, NOT yet reviewed.
schema: {plan_schema}
event: {event}
event_window:
  start: "{start}"
  end: "{end}"

requests: []
"""


def scaffold(brief_path: Path, draft_dir: Path) -> list[Path]:
    brief = load_brief(brief_path)
    draft_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    targets = {
        BRIEF_FILENAME: brief_path.read_text(encoding="utf-8"),
        PLAN_FILENAME: PLAN_TEMPLATE.format(
            event=brief.event,
            plan_schema=PLAN_SCHEMA,
            start=brief.dates[0].isoformat(),
            end=brief.dates[1].isoformat(),
        ),
        DISCOVERY_FILENAME: DISCOVERY_TEMPLATE.format(event=brief.event, name=brief.name),
        SOURCES_DRAFT_FILENAME: "# Proposed SourceSpec drafts (sources.yaml schema).\n{}\n",
    }
    for filename, content in targets.items():
        path = draft_dir / filename
        if path.exists():
            raise ScoutError(f"refusing to overwrite existing {path}")
        path.write_text(content, encoding="utf-8")
        written.append(path)
    return written


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    ctx = sub.add_parser("context", help="Render the discovery instructions for a brief.")
    ctx.add_argument("brief", type=Path)

    sca = sub.add_parser("scaffold", help="Lay out a draft directory from a brief.")
    sca.add_argument("brief", type=Path)
    sca.add_argument("draft_dir", type=Path)

    val = sub.add_parser("validate", help="Run the emit gate on a draft directory.")
    val.add_argument("draft_dir", type=Path)
    val.add_argument("--brief", type=Path, default=None, help="Brief (default: draft's BRIEF.yaml).")
    val.add_argument("--json", action="store_true", help="Machine-readable report.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "context":
            print(render_context(load_brief(args.brief), load_catalog()))
            return 0
        if args.command == "scaffold":
            for path in scaffold(args.brief, args.draft_dir):
                print(f"wrote {path}")
            return 0
        brief = load_brief(args.brief) if args.brief else None
        checks = validate_draft(args.draft_dir, brief)
    except (ScoutError, CatalogError) as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps([check.as_payload() for check in checks], indent=2))
    else:
        for check in checks:
            print(f"[{check.status}] {check.name}: {check.detail}")
    if has_failures(checks):
        print("draft REFUSED — fix every FAIL and validate again", file=sys.stderr)
        return 1
    print("draft is validator-clean: ready for a PR (a human judges it there)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
