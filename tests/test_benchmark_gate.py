from __future__ import annotations

import ast
import hashlib
from pathlib import Path

import pytest

from scripts.benchmark_gate import (
    MAX_TOLERANCE,
    binding_manifest_path,
    effective_tolerance,
    manifest_binding_error,
    manifest_digest,
    tolerance_error,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LEGACY_MANIFEST_REL = Path("data") / "MANIFEST.sha256"
EVENTS_MANIFEST_REL = Path("data") / "events" / "camp2018" / "MANIFEST.sha256"

# ---------------------------------------------------------------------------
# No-fit guardrail: no fitting/optimization API anywhere in the gate scripts or
# in any module they import under src/. AST-only, fast.
# ---------------------------------------------------------------------------

GATE_PATHS = [
    PROJECT_ROOT / "scripts" / "benchmark_gate.py",
    PROJECT_ROOT / "scripts" / "validate_reconstruction.py",
    PROJECT_ROOT / "scripts" / "analyze_intermediate_damage.py",
    PROJECT_ROOT / "scripts" / "validate_la_fires.py",
    PROJECT_ROOT / "scripts" / "ablation_perimeter_blind.py",
    PROJECT_ROOT / "scripts" / "summarize_la_generalization.py",
    PROJECT_ROOT / "experiments" / "model-validation-receipts" / "audit_public_wildfire_models.py",
    PROJECT_ROOT / "experiments" / "fhsz-audit" / "audit_fhsz.py",
    PROJECT_ROOT / "scripts" / "marshall_pack_gates.py",
]

# sklearn is banned wholesale EXCEPT evaluation-only metrics (roc_auc_score etc.).
ALLOWED_SKLEARN_PREFIXES = ("sklearn.metrics",)
# Non-sklearn fitting/optimization module namespaces that may never be imported.
BANNED_IMPORT_PREFIXES = {"scipy.optimize", "numpy.polynomial"}
# Method-style fitting calls (estimator.fit(), Polynomial.fit(), ...).
BANNED_FIT_METHODS = {"fit", "fit_transform", "partial_fit"}
# Free-function / attribute fitting + optimization calls, whether called as a
# bare name (from-import) or as an attribute (np.polyfit(...)).
BANNED_CALL_NAMES = {"polyfit", "curve_fit", "least_squares", "lstsq", "nnls", "minimize"}


def _scanned_paths() -> list[Path]:
    paths = list(GATE_PATHS)
    paths.extend(sorted((PROJECT_ROOT / "src").rglob("*.py")))
    return paths


def _module_is_banned(module: str) -> bool:
    if module == "sklearn" or module.startswith("sklearn."):
        return not any(
            module == prefix or module.startswith(f"{prefix}.")
            for prefix in ALLOWED_SKLEARN_PREFIXES
        )
    return any(
        module == prefix or module.startswith(f"{prefix}.")
        for prefix in BANNED_IMPORT_PREFIXES
    )


def scan_source_for_fitting(source: str, filename: str = "<source>") -> list[str]:
    """Return a list of banned-fitting offenders found in ``source`` (AST-only)."""
    tree = ast.parse(source, filename=filename)
    offenders: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if _module_is_banned(alias.name):
                    offenders.append(f"{filename}:{node.lineno}: import {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if _module_is_banned(module):
                offenders.append(f"{filename}:{node.lineno}: from {module} import ...")
            for alias in node.names:
                if alias.name in BANNED_CALL_NAMES:
                    offenders.append(f"{filename}:{node.lineno}: imports {alias.name}")
        elif isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Attribute):
                if func.attr in BANNED_FIT_METHODS or func.attr in BANNED_CALL_NAMES:
                    offenders.append(f"{filename}:{node.lineno}: calls .{func.attr}()")
            elif isinstance(func, ast.Name):
                if func.id in BANNED_CALL_NAMES:
                    offenders.append(f"{filename}:{node.lineno}: calls {func.id}()")
    return offenders


@pytest.mark.parametrize(
    "path",
    _scanned_paths(),
    ids=lambda p: str(p.relative_to(PROJECT_ROOT)),
)
def test_no_fitting_apis_in_gate_or_src(path: Path) -> None:
    offenders = scan_source_for_fitting(path.read_text(encoding="utf-8"), str(path))
    assert offenders == [], f"banned fitting/optimization API found: {offenders}"


@pytest.mark.parametrize(
    "snippet, needle",
    [
        ("import numpy as np\nnp.polyfit([1, 2], [3, 4], 1)\n", "polyfit"),
        ("from numpy import polyfit\npolyfit([1, 2], [3, 4], 1)\n", "polyfit"),
        ("from scipy.optimize import curve_fit\ncurve_fit(f, x, y)\n", "curve_fit"),
        ("import scipy.optimize as opt\nopt.minimize(f, x0)\n", "minimize"),
        ("from scipy.optimize import least_squares\nleast_squares(f, x0)\n", "least_squares"),
        ("import numpy as np\nnp.linalg.lstsq(a, b)\n", "lstsq"),
        ("from numpy.polynomial import Chebyshev\nChebyshev.fit(x, y, 3)\n", "fit"),
        (
            "from sklearn.linear_model import LogisticRegression\n"
            "LogisticRegression().fit(x, y)\n",
            "sklearn.linear_model",
        ),
        ("import sklearn.ensemble as e\ne.GradientBoostingClassifier()\n", "sklearn.ensemble"),
    ],
)
def test_guardrail_flags_hidden_fitting_call(snippet: str, needle: str) -> None:
    """A fit/optimization call hidden anywhere in scanned source must trip the guardrail."""
    offenders = scan_source_for_fitting(snippet, "<hidden>")
    assert offenders, "guardrail failed to flag a banned fitting/optimization API"
    assert any(needle in offender for offender in offenders), offenders


def test_guardrail_allows_evaluation_metrics_and_physics() -> None:
    clean = (
        "from sklearn.metrics import roc_auc_score\n"
        "from scipy import stats\n"
        "import numpy as np\n"
        "def score(a, b):\n"
        "    corr = stats.spearmanr(a, b)\n"
        "    return roc_auc_score(b, a), float(np.mean(a)), corr\n"
    )
    assert scan_source_for_fitting(clean, "<clean>") == []


# ---------------------------------------------------------------------------
# Tolerance cap: the receipt is PR-editable, so it may tighten but never loosen
# the pass/fail tolerance beyond the hard cap baked into the gate code.
# ---------------------------------------------------------------------------


def _receipt(tolerance: float = MAX_TOLERANCE, manifest_sha: str = "0" * 64) -> dict:
    return {
        "expected": {"overall_auc": 0.71, "edge_auc": 0.81, "tolerance": tolerance},
        "data_manifest_sha256": manifest_sha,
    }


def test_tolerance_at_cap_is_accepted() -> None:
    assert tolerance_error(_receipt(MAX_TOLERANCE)) is None
    assert effective_tolerance(_receipt(MAX_TOLERANCE)) == MAX_TOLERANCE


def test_tolerance_tighter_than_cap_is_accepted() -> None:
    assert tolerance_error(_receipt(0.001)) is None
    assert effective_tolerance(_receipt(0.001)) == 0.001


def test_tolerance_looser_than_cap_fails_and_is_clamped() -> None:
    rigged = _receipt(0.05)
    assert tolerance_error(rigged) is not None
    # even if the fail were ignored, comparison never uses the looser value
    assert effective_tolerance(rigged) == MAX_TOLERANCE


# ---------------------------------------------------------------------------
# Receipt <-> manifest binding: the receipt names the exact manifest digest it
# was measured against; a drift between receipt and data-on-disk fails the gate.
# The binding manifest resolves dual-layout (ADR-001 M2): the camp2018
# event-pack manifest when the events layout exists, else the legacy manifest.
# ---------------------------------------------------------------------------

_needs_manifest = pytest.mark.skipif(
    not binding_manifest_path(PROJECT_ROOT).exists(),
    reason="locked data manifest not present (CI runners carry no data tree)",
)


@_needs_manifest
def test_manifest_binding_matches_disk() -> None:
    good = _receipt(manifest_sha=manifest_digest(PROJECT_ROOT))
    assert manifest_binding_error(good, PROJECT_ROOT) is None


@_needs_manifest
def test_manifest_binding_mismatch_fails() -> None:
    bad = _receipt(manifest_sha="deadbeef" * 8)
    assert manifest_binding_error(bad, PROJECT_ROOT) is not None


def test_manifest_binding_missing_field_fails() -> None:
    bad = _receipt()
    del bad["data_manifest_sha256"]
    assert manifest_binding_error(bad, PROJECT_ROOT) is not None


# ---------------------------------------------------------------------------
# Binding-manifest resolution across both data layouts, on synthetic roots.
# ---------------------------------------------------------------------------


def _write_manifest(root: Path, rel: Path, text: str = "0" * 64 + "  data/example.txt\n") -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_binding_manifest_resolves_legacy_layout(tmp_path: Path) -> None:
    legacy = _write_manifest(tmp_path, LEGACY_MANIFEST_REL)
    assert binding_manifest_path(tmp_path) == legacy


def test_binding_manifest_resolves_events_layout(tmp_path: Path) -> None:
    pack = _write_manifest(tmp_path, EVENTS_MANIFEST_REL)
    assert binding_manifest_path(tmp_path) == pack


def test_binding_manifest_prefers_events_layout_over_legacy(tmp_path: Path) -> None:
    _write_manifest(tmp_path, LEGACY_MANIFEST_REL, "1" * 64 + "  data/example.txt\n")
    pack = _write_manifest(tmp_path, EVENTS_MANIFEST_REL)
    assert binding_manifest_path(tmp_path) == pack


def test_binding_check_passes_in_both_layouts(tmp_path: Path) -> None:
    for name, rel in (("legacy", LEGACY_MANIFEST_REL), ("events", EVENTS_MANIFEST_REL)):
        root = tmp_path / name
        manifest = _write_manifest(root, rel)
        digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
        assert manifest_digest(root) == digest
        assert manifest_binding_error(_receipt(manifest_sha=digest), root) is None
        assert manifest_binding_error(_receipt(manifest_sha="deadbeef" * 8), root) is not None


def test_binding_check_fails_when_no_manifest_in_either_layout(tmp_path: Path) -> None:
    error = manifest_binding_error(_receipt(manifest_sha="0" * 64), tmp_path)
    assert error is not None
    assert "not found" in error
