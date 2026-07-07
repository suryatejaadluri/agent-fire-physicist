"""R4 product-input manifest (data/MANIFEST-r4.sha256) and run-start verification.

The R4 Fire Physicist reads a fixed set of product inputs (validation buildings,
ground truth, flagship rasters, buildings geometry, NSI, fire perimeter). Its
receipts are only re-derivable if those exact bytes are pinned, so this suite
locks the manifest's contents and the orchestrator's run-start verification.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from src.data_paths import legacy_relpath, resolve_data_path, resolve_manifest_path

ROOT = Path(__file__).resolve().parents[1]
# Dual-layout (ADR-001 M2): the canonical camp manifest resolves event-pack
# first with a legacy fallback; MANIFEST-r4 is the curated cross-cutting subset
# that stays at the data root in both layouts (its entry paths get remapped).
MANIFEST = resolve_manifest_path("camp2018")
R4_MANIFEST = ROOT / "data" / "MANIFEST-r4.sha256"

# The exact input surface the R4 product reads (orchestrator.py + payloads.py +
# tools.py). If R4 grows a new input, it must be added here and to the manifest.
R4_PRODUCT_INPUTS = {
    "data/test_buildings_10.csv",
    "data/test_buildings_150.csv",
    "data/ground_truth_150.json",
    "data/external/dem/paradise_dem_3dep.tif",
    "data/external/landfire/fbfm40.tif",
    "data/external/nlcd/tree_canopy_cover.tif",
    "data/external/ndvi/camp_fire_ndvi_pre.tif",
    "data/external/microsoft_buildings/camp_fire_buildings.geojson",
    "data/external/nsi/camp_fire_nsi.csv",
    "data/processed/camp_fire_final.geojson",
}


def _entries(path: Path) -> dict[str, str]:
    entries: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, rel_path = line.split(maxsplit=1)
        entries[rel_path] = digest
    return entries


def _legacy_entries(path: Path) -> dict[str, str]:
    """Entries keyed by legacy-form repo path, layout-independent."""
    return {
        "data/" + legacy_relpath(rel_path): digest
        for rel_path, digest in _entries(path).items()
    }


def _r4_data_available() -> bool:
    if not R4_MANIFEST.exists():
        return False
    return all(resolve_data_path(rel_path).exists() for rel_path in _entries(R4_MANIFEST))


def test_r4_manifest_parses_and_covers_exactly_the_product_inputs() -> None:
    assert R4_MANIFEST.exists()
    entries = _entries(R4_MANIFEST)

    assert set(_legacy_entries(R4_MANIFEST)) == R4_PRODUCT_INPUTS
    assert all(len(digest) == 64 for digest in entries.values())
    assert all(
        all(char in "0123456789abcdef" for char in digest)
        for digest in entries.values()
    )
    assert all(rel_path.startswith("data/") for rel_path in entries)


def test_r4_manifest_digests_match_canonical_manifest() -> None:
    """Every R4 input digest must equal the canonical MANIFEST.sha256 digest.

    R4 inputs are the same locked bytes as the Camp physics layer; a divergence
    here means MANIFEST-r4 drifted from the canonical hashes.
    """
    r4 = _legacy_entries(R4_MANIFEST)
    canonical = _legacy_entries(MANIFEST)

    for rel_path, digest in r4.items():
        assert rel_path in canonical, f"{rel_path} not in canonical manifest"
        assert digest == canonical[rel_path], f"digest drift for {rel_path}"


@pytest.mark.skipif(not _r4_data_available(), reason="R4 product inputs absent in this checkout")
def test_acquire_verify_accepts_r4_manifest() -> None:
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "acquire_verify.py"),
            "--manifest",
            str(R4_MANIFEST),
        ],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    assert result.returncode == 0, result.stdout + result.stderr


def test_orchestrator_manifest_skip_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    from src.agent.orchestrator import verify_r4_inputs

    monkeypatch.setenv("R4_SKIP_MANIFEST_VERIFY", "1")
    assert verify_r4_inputs() == "skipped"


def test_orchestrator_manifest_skips_when_absent(tmp_path: Path) -> None:
    from src.agent.orchestrator import verify_r4_inputs

    missing = Path(tmp_path) / "MANIFEST-r4.sha256"
    assert verify_r4_inputs(missing) == "skipped"


@pytest.mark.skipif(not _r4_data_available(), reason="R4 product inputs absent in this checkout")
def test_orchestrator_verifies_r4_inputs_when_present(monkeypatch: pytest.MonkeyPatch) -> None:
    from src.agent.orchestrator import verify_r4_inputs

    monkeypatch.delenv("R4_SKIP_MANIFEST_VERIFY", raising=False)
    assert verify_r4_inputs() == "verified"


@pytest.mark.skipif(not _r4_data_available(), reason="R4 product inputs absent in this checkout")
def test_orchestrator_manifest_detects_hash_mismatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from src.agent.orchestrator import AgentRuntimeError, verify_r4_inputs

    monkeypatch.delenv("R4_SKIP_MANIFEST_VERIFY", raising=False)
    lines = R4_MANIFEST.read_text(encoding="utf-8").splitlines()
    tampered = [("0" * 64) + "  " + lines[0].split(maxsplit=1)[1], *lines[1:]]
    bad_manifest = Path(tmp_path) / "MANIFEST-r4-bad.sha256"
    bad_manifest.write_text("\n".join(tampered) + "\n", encoding="utf-8")

    with pytest.raises(AgentRuntimeError, match="hash mismatch"):
        verify_r4_inputs(bad_manifest)
