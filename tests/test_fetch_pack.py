"""lock_pack contracts: green-only promotion, manifests, guard, receipts.

Runs the executor against stub clients into tmp staging, then locks into a
tmp repo root — the full staging -> pack lane with zero network and zero
writes into this repository.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytest.importorskip("yaml", reason="PyYAML not installed (gate venv runs this)")
pytest.importorskip("rasterio", reason="rasterio not installed (gate venv runs this)")

from src import receipts  # noqa: E402
from src.fetch.executor import run_plan  # noqa: E402
from src.fetch.pack import PackError, lock_pack  # noqa: E402
from src.fetch.registry import load_catalog  # noqa: E402

from tests.test_fetch_executor import (  # noqa: E402
    DeadClient,
    StubClient,
    StubResponse,
    dins_plan,
    dins_responses,
)

CATALOG = load_catalog()
EVENT = "testevent"


def green_report(tmp_path):
    staging = tmp_path / "staging"
    report = run_plan(
        dins_plan(EVENT), staging, client=StubClient(dins_responses()), catalog=CATALOG
    )
    assert report.complete
    return staging, report


def repo_root(tmp_path) -> Path:
    root = tmp_path / "repo"
    (root / "data").mkdir(parents=True)
    return root


def test_lock_pack_promotes_and_writes_manifest_and_receipt(tmp_path):
    staging, report = green_report(tmp_path)
    root = repo_root(tmp_path)

    pack_receipt = lock_pack(EVENT, staging, report, repo_root=root)

    raw = root / "data" / "events" / EVENT / "eaton" / "eaton_dins_raw.geojson"
    csv = root / "data" / "events" / EVENT / "eaton" / "eaton_dins_points.csv"
    assert raw.is_file() and csv.is_file()
    assert receipts.sha256_file(raw) == report.staged_files()["eaton/eaton_dins_raw.geojson"]

    manifest = root / "data" / "events" / EVENT / "MANIFEST.sha256"
    lines = manifest.read_text().splitlines()
    assert len(lines) == 2
    for line in lines:
        digest, rel = line.split(maxsplit=1)
        assert rel.startswith(f"data/events/{EVENT}/")
        assert receipts.sha256_file(root / rel) == digest

    assert pack_receipt.manifest_sha256 == receipts.sha256_file(manifest)
    receipt = receipts.load_receipt(pack_receipt.receipt_path)
    assert receipt["kind"] == "acquisition_pack"
    assert receipt["pack_manifest_sha256"] == pack_receipt.manifest_sha256
    assert receipt["plan_sha256"] is None  # dict-built plan; file plans bind their sha
    assert receipt["records"][0]["upstream"]["urls"]
    assert receipt["records"][0]["temporal_class"] == "post_event_evaluation_only"


def test_relock_identical_bytes_is_idempotent(tmp_path):
    staging, report = green_report(tmp_path)
    root = repo_root(tmp_path)
    first = lock_pack(EVENT, staging, report, repo_root=root)
    second = lock_pack(EVENT, staging, report, repo_root=root)
    assert first.manifest_sha256 == second.manifest_sha256


def test_unfilled_blocks_lock(tmp_path):
    staging = tmp_path / "staging"
    report = run_plan(dins_plan(EVENT), staging, client=DeadClient(), catalog=CATALOG)
    with pytest.raises(PackError, match="UNFILLED"):
        lock_pack(EVENT, staging, report, repo_root=repo_root(tmp_path))


def test_failed_check_blocks_lock(tmp_path):
    broken = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [-118.1, 34.2]},
            "properties": {"OBJECTID": 1, "GLOBALID": "g1"},
        },
    ]
    info = {
        "maxRecordCount": 2000,
        "objectIdField": "OBJECTID",
        "fields": [{"name": "OBJECTID"}, {"name": "GLOBALID"}],
    }
    client = StubClient(
        [
            StubResponse(json_data=info),
            StubResponse(json_data={"count": 1}),
            StubResponse(json_data={"type": "FeatureCollection", "features": broken}),
        ]
    )
    staging = tmp_path / "staging"
    report = run_plan(dins_plan(EVENT, with_transform=False), staging, client=client,
                      catalog=CATALOG)
    with pytest.raises(PackError, match="FAIL schema"):
        lock_pack(EVENT, staging, report, repo_root=repo_root(tmp_path))


def test_wrong_event_blocks_lock(tmp_path):
    staging, report = green_report(tmp_path)
    with pytest.raises(PackError, match="report is for"):
        lock_pack("otherevent", staging, report, repo_root=repo_root(tmp_path))


def test_tampered_staging_blocks_lock(tmp_path):
    staging, report = green_report(tmp_path)
    staged = staging / "eaton" / "eaton_dins_raw.geojson"
    staged.write_text(staged.read_text() + " ")
    with pytest.raises(PackError, match="changed since the run hashed it"):
        lock_pack(EVENT, staging, report, repo_root=repo_root(tmp_path))


def test_locked_output_guard_refuses_different_bytes(tmp_path):
    staging, report = green_report(tmp_path)
    root = repo_root(tmp_path)
    rel = f"data/events/{EVENT}/eaton/eaton_dins_raw.geojson"
    (root / "data" / "MANIFEST.sha256").write_text(f"{'0' * 64}  {rel}\n")
    with pytest.raises(PackError, match="manifest-locked"):
        lock_pack(EVENT, staging, report, repo_root=root)
    # The documented data-lock procedure is the only way through.
    lock_pack(EVENT, staging, report, repo_root=root, update_manifest=True)


def test_locked_output_guard_allows_identical_bytes(tmp_path):
    staging, report = green_report(tmp_path)
    root = repo_root(tmp_path)
    rel = f"data/events/{EVENT}/eaton/eaton_dins_raw.geojson"
    digest = report.staged_files()["eaton/eaton_dins_raw.geojson"]
    (root / "data" / "MANIFEST.sha256").write_text(f"{digest}  {rel}\n")
    lock_pack(EVENT, staging, report, repo_root=root)


def test_manifest_extends_without_rewriting(tmp_path):
    staging, report = green_report(tmp_path)
    root = repo_root(tmp_path)
    manifest = root / "data" / "events" / EVENT / "MANIFEST.sha256"
    manifest.parent.mkdir(parents=True)
    prior = f"{'a' * 64}  data/events/{EVENT}/prior/artifact.bin\n"
    manifest.write_text(prior)

    lock_pack(EVENT, staging, report, repo_root=root)
    lines = manifest.read_text().splitlines()
    assert len(lines) == 3
    assert any("prior/artifact.bin" in line for line in lines)


def test_conflicting_pack_manifest_entry_refused(tmp_path):
    # The per-event manifest is itself a manifest: a conflicting entry trips
    # the locked-output guard before the merge step ever runs.
    staging, report = green_report(tmp_path)
    root = repo_root(tmp_path)
    manifest = root / "data" / "events" / EVENT / "MANIFEST.sha256"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(f"{'b' * 64}  data/events/{EVENT}/eaton/eaton_dins_points.csv\n")
    with pytest.raises(PackError, match="manifest-locked"):
        lock_pack(EVENT, staging, report, repo_root=root)
