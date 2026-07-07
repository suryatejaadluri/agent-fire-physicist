"""Scout scaffolding contracts (ADR-002 P3; no network, no executor).

The scout is judgment; these tests pin the deterministic parts: the brief
schema, the SOURCES.draft.yaml overlay (through the registry's own loader),
the emit-gate battery including every rejection path, and the structural rule
that the scout module can never fetch.
"""

from __future__ import annotations

import copy
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("yaml", reason="PyYAML not installed (gate venv runs this)")

import yaml  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "scout_acquisition.py"
DEMO_DIR = ROOT / "docs" / "fetch" / "scout-demo-tubbs2017"


def _load_scout():
    spec = importlib.util.spec_from_file_location("scout_acquisition_for_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


scout = _load_scout()


VALID_BRIEF = {
    "schema": scout.BRIEF_SCHEMA,
    "event": "la2025",
    "name": "Eaton Fire",
    "region": {
        "description": "Altadena, LA County",
        "bbox": [-118.23, 34.11, -117.98, 34.25],
    },
    "dates": {"start": "2025-01-07", "end": "2025-01-31"},
    "variables": ["damage_labels"],
}

# A minimal draft that exercises every lane: one registered-source request
# with a leakage-relevant fetch, plus the rationale/rejection/license
# sections the emit gate demands.
VALID_PLAN = {
    "schema": "acquisition_plan_v1",
    "event": "la2025",
    "event_window": {
        "start": "2025-01-07T00:00:00+00:00",
        "end": "2025-01-31T23:59:59+00:00",
    },
    "requests": [
        {
            "id": "eaton_dins",
            "variable": "damage_labels",
            "source": "calfire_dins_2025",
            "endpoint_params": {"fire": "Eaton"},
            "bbox": [-118.23, 34.11, -117.98, 34.25],
            "time_window": {
                "start": "2025-01-07T00:00:00+00:00",
                "end": "2025-02-28T23:59:59+00:00",
            },
            "fetch": {"where": "1=1"},
            "outputs": ["labels/eaton_dins_raw.geojson"],
        },
    ],
}

VALID_DISCOVERY = """\
# DISCOVERY — la2025 test fixture

## Availability rationale

| request | expected_class | rationale |
|---|---|---|
| eaton_dins | post_event_evaluation_only | eval-only labels; live service, see https://example.com/dins |

## Candidates considered and rejected

- some_other_layer: REJECTED — stale mirror (https://example.com/mirror).

## License notes

- calfire_dins_2025: public agency data, attribution required.
"""


def write_draft(tmp_path, plan=None, discovery=None, drafts=None, brief=None):
    draft_dir = tmp_path / "draft"
    draft_dir.mkdir(exist_ok=True)
    (draft_dir / "PLAN.yaml").write_text(
        yaml.safe_dump(plan if plan is not None else copy.deepcopy(VALID_PLAN)),
        encoding="utf-8",
    )
    (draft_dir / "DISCOVERY.md").write_text(
        discovery if discovery is not None else VALID_DISCOVERY, encoding="utf-8"
    )
    if drafts is not None:
        (draft_dir / "SOURCES.draft.yaml").write_text(yaml.safe_dump(drafts), encoding="utf-8")
    (draft_dir / "BRIEF.yaml").write_text(
        yaml.safe_dump(brief if brief is not None else copy.deepcopy(VALID_BRIEF)),
        encoding="utf-8",
    )
    return draft_dir


def failures(checks):
    return {check.name: check.detail for check in checks if check.status == "FAIL"}


# ---------------------------------------------------------------------------
# Brief schema
# ---------------------------------------------------------------------------


def brief_doc(**overrides):
    doc = copy.deepcopy(VALID_BRIEF)
    doc.update(overrides)
    return doc


def test_valid_brief_parses():
    brief = scout.parse_brief(VALID_BRIEF)
    assert brief.event == "la2025"
    assert brief.bbox == (-118.23, 34.11, -117.98, 34.25)
    assert brief.dates[0].tzinfo is not None  # bare dates become UTC


def test_brief_wrong_schema_refused():
    with pytest.raises(scout.ScoutError, match="schema"):
        scout.parse_brief(brief_doc(schema="scout_brief_v0"))


def test_brief_bad_event_identifier_refused():
    with pytest.raises(scout.ScoutError, match="lowercase"):
        scout.parse_brief(brief_doc(event="LA-2025"))


def test_brief_bad_bbox_refused():
    with pytest.raises(scout.ScoutError, match="bbox"):
        scout.parse_brief(
            brief_doc(region={"description": "x", "bbox": [-118.0, 34.0, -119.0, 35.0]})
        )


def test_brief_reversed_dates_refused():
    with pytest.raises(scout.ScoutError, match="end is before start"):
        scout.parse_brief(brief_doc(dates={"start": "2025-02-01", "end": "2025-01-01"}))


def test_brief_empty_variables_refused():
    with pytest.raises(scout.ScoutError, match="variables"):
        scout.parse_brief(brief_doc(variables=[]))


def test_brief_unknown_top_level_key_refused():
    with pytest.raises(scout.ScoutError, match="unknown top-level"):
        scout.parse_brief(brief_doc(fetch_now=True))


# ---------------------------------------------------------------------------
# Overlay catalog (SOURCES.draft.yaml through the registry loader)
# ---------------------------------------------------------------------------

DRAFT_SOURCE = {
    "name": "Test county damage layer",
    "connector": "arcgis",
    "protocol": "arcgis_feature",
    "endpoint": "https://services.example.com/arcgis/rest/services/Damage/FeatureServer/0",
    "variables": ["damage_labels"],
    "license": "Public test data; attribution required.",
    "temporal": {"model": "live_service"},
    "negative_control": "TODO",
    "replayable": False,
}


def test_overlay_merges_draft_source(tmp_path):
    drafts_path = tmp_path / "SOURCES.draft.yaml"
    drafts_path.write_text(
        yaml.safe_dump({"test_county_damage": DRAFT_SOURCE}), encoding="utf-8"
    )
    catalog, draft_ids = scout.overlay_catalog(drafts_path)
    assert draft_ids == ("test_county_damage",)
    assert catalog.source("test_county_damage").license.startswith("Public test data")
    assert catalog.source("calfire_dins_2025")  # registered entries survive


def test_overlay_refuses_shadowing_registered_id(tmp_path):
    drafts_path = tmp_path / "SOURCES.draft.yaml"
    drafts_path.write_text(
        yaml.safe_dump({"calfire_dins_2025": DRAFT_SOURCE}), encoding="utf-8"
    )
    with pytest.raises(scout.ScoutError, match="collides"):
        scout.overlay_catalog(drafts_path)


def test_overlay_runs_registry_validation_on_drafts(tmp_path):
    bad = dict(DRAFT_SOURCE, endpoint="http://insecure.example.com/FeatureServer/0")
    drafts_path = tmp_path / "SOURCES.draft.yaml"
    drafts_path.write_text(yaml.safe_dump({"bad_source": bad}), encoding="utf-8")
    from src.fetch.registry import CatalogError

    with pytest.raises(CatalogError, match="https"):
        scout.overlay_catalog(drafts_path)


def test_overlay_without_draft_file_is_registered_catalog(tmp_path):
    catalog, draft_ids = scout.overlay_catalog(tmp_path / "missing.yaml")
    assert draft_ids == ()
    assert catalog.source("calfire_dins_2025")


# ---------------------------------------------------------------------------
# The emit gate — green path and every rejection path
# ---------------------------------------------------------------------------


def test_valid_draft_is_clean(tmp_path):
    draft_dir = write_draft(tmp_path)
    checks = scout.validate_draft(draft_dir)
    assert failures(checks) == {}
    assert not scout.has_failures(checks)


def test_draft_with_proposed_source_is_clean(tmp_path):
    plan = copy.deepcopy(VALID_PLAN)
    plan["requests"][0]["source"] = "test_county_damage"
    del plan["requests"][0]["endpoint_params"]
    draft_dir = write_draft(tmp_path, plan=plan, drafts={"test_county_damage": DRAFT_SOURCE})
    assert failures(scout.validate_draft(draft_dir)) == {}


def test_unregistered_source_without_spec_draft_refused(tmp_path):
    plan = copy.deepcopy(VALID_PLAN)
    plan["requests"][0]["source"] = "mystery_layer"
    draft_dir = write_draft(tmp_path, plan=plan)
    fails = failures(scout.validate_draft(draft_dir))
    assert "plan_schema" in fails
    assert "SOURCES.draft.yaml (ADR-002 decision 10)" in fails["plan_schema"]


def test_registered_only_draft_source_not_plannable(tmp_path):
    unverified = dict(DRAFT_SOURCE, status="registered_only")
    plan = copy.deepcopy(VALID_PLAN)
    plan["requests"][0]["source"] = "test_county_damage"
    del plan["requests"][0]["endpoint_params"]
    draft_dir = write_draft(tmp_path, plan=plan, drafts={"test_county_damage": unverified})
    fails = failures(scout.validate_draft(draft_dir))
    assert "plan_schema" in fails
    assert "registered_only" in fails["plan_schema"]


def test_missing_rationale_row_refused(tmp_path):
    discovery = VALID_DISCOVERY.replace("| eaton_dins |", "| other_request |")
    draft_dir = write_draft(tmp_path, discovery=discovery)
    fails = failures(scout.validate_draft(draft_dir))
    assert "no availability-rationale row" in fails["availability_rationale"]


def test_unknown_temporal_class_refused(tmp_path):
    discovery = VALID_DISCOVERY.replace("post_event_evaluation_only", "totally_fine")
    draft_dir = write_draft(tmp_path, discovery=discovery)
    fails = failures(scout.validate_draft(draft_dir))
    assert "totally_fine" in fails["availability_rationale"]
    # eval-only misdeclaration is also caught by its own check
    assert "eval_only_flagged" in fails


def test_eval_only_declared_forecast_clean_refused(tmp_path):
    discovery = VALID_DISCOVERY.replace("post_event_evaluation_only", "forecast_clean")
    draft_dir = write_draft(tmp_path, discovery=discovery)
    fails = failures(scout.validate_draft(draft_dir))
    assert "eval_only" in fails["eval_only_flagged"]


def test_leakage_tokens_in_out_fields_refused(tmp_path):
    plan = copy.deepcopy(VALID_PLAN)
    plan["requests"].append(
        {
            "id": "eaton_perimeter",
            "variable": "perimeter",
            "source": "frap_fire_perimeters",
            "bbox": [-118.23, 34.11, -117.98, 34.25],
            "time_window": {
                "start": "2025-01-07T00:00:00+00:00",
                "end": "2025-02-28T23:59:59+00:00",
            },
            "fetch": {"where": "1=1", "out_fields": "FIRE_NAME,CONTAINMENT_DATE"},
            "outputs": ["perimeter/eaton_perimeter.geojson"],
        }
    )
    discovery = VALID_DISCOVERY.replace(
        "## Candidates",
        "| eaton_perimeter | post_event_evaluation_only | final perimeter, "
        "see https://example.com/frap |\n\n## Candidates",
    )
    draft_dir = write_draft(tmp_path, plan=plan, discovery=discovery)
    fails = failures(scout.validate_draft(draft_dir))
    assert "CONTAINMENT_DATE" in fails["leakage_out_fields"]


def test_out_fields_on_eval_only_variable_not_leak_checked(tmp_path):
    # DAMAGE on the eval-only labels request is the whole point of the layer.
    plan = copy.deepcopy(VALID_PLAN)
    plan["requests"][0]["fetch"]["out_fields"] = "OBJECTID,GLOBALID,DAMAGE"
    draft_dir = write_draft(tmp_path, plan=plan)
    assert failures(scout.validate_draft(draft_dir)) == {}


def test_event_mismatch_refused(tmp_path):
    brief = brief_doc(event="tubbs2017")
    draft_dir = write_draft(tmp_path, brief=brief)
    fails = failures(scout.validate_draft(draft_dir))
    assert "event_matches_brief" in fails


def test_disjoint_window_refused(tmp_path):
    brief = brief_doc(dates={"start": "2017-10-08", "end": "2017-10-31"})
    draft_dir = write_draft(tmp_path, brief=brief)
    fails = failures(scout.validate_draft(draft_dir))
    assert "window_overlaps_brief" in fails


def test_disjoint_bbox_refused(tmp_path):
    brief = brief_doc(region={"description": "Boulder CO", "bbox": [-105.3, 39.9, -105.1, 40.0]})
    draft_dir = write_draft(tmp_path, brief=brief)
    fails = failures(scout.validate_draft(draft_dir))
    assert "bbox_overlaps_brief" in fails


def test_missing_discovery_section_refused(tmp_path):
    discovery = VALID_DISCOVERY.replace("## License notes", "## Whatever")
    draft_dir = write_draft(tmp_path, discovery=discovery)
    fails = failures(scout.validate_draft(draft_dir))
    assert "License notes" in fails["discovery_sections"]


def test_uncited_discovery_refused(tmp_path):
    discovery = VALID_DISCOVERY.replace("https://", "")
    draft_dir = write_draft(tmp_path, discovery=discovery)
    fails = failures(scout.validate_draft(draft_dir))
    assert "citations" in fails


def test_missing_plan_refused(tmp_path):
    draft_dir = write_draft(tmp_path)
    (draft_dir / "PLAN.yaml").unlink()
    fails = failures(scout.validate_draft(draft_dir))
    assert "files_present" in fails


# ---------------------------------------------------------------------------
# context / scaffold
# ---------------------------------------------------------------------------


def test_context_renders_coverage_gaps_and_rules():
    brief = scout.parse_brief(brief_doc(variables=["damage_labels", "smoke_plumes"]))
    from src.fetch.registry import load_catalog

    text = scout.render_context(brief, load_catalog())
    assert "calfire_dins_2025" in text
    assert "[eval_only]" in text
    assert "noaa_hms_smoke" in text
    assert "HARD RULES" in text
    assert "never fetch" in text


def test_context_refuses_unknown_variable():
    brief = scout.parse_brief(brief_doc(variables=["vibes"]))
    from src.fetch.registry import load_catalog

    with pytest.raises(scout.ScoutError, match="not scout territory"):
        scout.render_context(brief, load_catalog())


def test_scaffold_lays_out_draft_that_fails_until_filled(tmp_path):
    brief_path = tmp_path / "BRIEF.yaml"
    brief_path.write_text(yaml.safe_dump(VALID_BRIEF), encoding="utf-8")
    draft_dir = tmp_path / "draft"
    written = scout.scaffold(brief_path, draft_dir)
    assert {p.name for p in written} == {
        "BRIEF.yaml",
        "PLAN.yaml",
        "DISCOVERY.md",
        "SOURCES.draft.yaml",
    }
    # The skeleton is deliberately NOT emittable: empty requests, empty sections.
    assert scout.has_failures(scout.validate_draft(draft_dir))
    with pytest.raises(scout.ScoutError, match="refusing to overwrite"):
        scout.scaffold(brief_path, draft_dir)


# ---------------------------------------------------------------------------
# The committed Tubbs demo is validator-clean (the P3 receipt)
# ---------------------------------------------------------------------------


def test_committed_tubbs_demo_is_validator_clean():
    checks = scout.validate_draft(DEMO_DIR)
    assert failures(checks) == {}
    names = {check.name for check in checks}
    assert "leakage_out_fields" in names and "availability_rationale" in names


def test_tubbs_demo_proposes_sources_and_flags_eval_only():
    draft_ids = scout.load_draft_source_ids(DEMO_DIR / "SOURCES.draft.yaml")
    assert "calfire_dins_postfire_master" in draft_ids
    assert "sonoma_vegmap_building_outlines" in draft_ids
    discovery = (DEMO_DIR / "DISCOVERY.md").read_text(encoding="utf-8")
    rationale = scout.parse_rationale_table(discovery)
    assert rationale["tubbs_dins"][0] == "post_event_evaluation_only"
    # The honest headline: no fragment of a 2017 event claims forecast_clean.
    assert all(declared == "post_event_evaluation_only" for declared, _ in rationale.values())


# ---------------------------------------------------------------------------
# Structural guardrail: the scout can never fetch
# ---------------------------------------------------------------------------


def test_scout_module_never_imports_fetch_machinery():
    import_lines = [
        line.strip()
        for line in SCRIPT.read_text(encoding="utf-8").splitlines()
        if line.strip().startswith(("import ", "from "))
    ]
    for forbidden in ("executor", "connectors", "httpx", "requests", "urllib"):
        hits = [line for line in import_lines if forbidden in line]
        assert hits == [], f"scout must not import {forbidden!r}: {hits}"

    # A clean interpreter proves the import graph, not just the text.
    probe = (
        "import importlib.util, sys; "
        f"spec = importlib.util.spec_from_file_location('scout_probe', {str(SCRIPT)!r}); "
        "module = importlib.util.module_from_spec(spec); "
        "sys.modules[spec.name] = module; spec.loader.exec_module(module); "
        "bad = [name for name in sys.modules if name in {'httpx', 'requests'} "
        "or name.startswith(('src.fetch.executor', 'src.fetch.connectors'))]; "
        "assert bad == [], f'scout import pulled in fetch machinery: {bad}'"
    )
    result = subprocess.run(
        [sys.executable, "-c", probe], cwd=ROOT, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
