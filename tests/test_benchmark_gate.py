from __future__ import annotations

import ast
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
GATE_PATHS = [
    PROJECT_ROOT / "scripts" / "benchmark_gate.py",
    PROJECT_ROOT / "scripts" / "validate_reconstruction.py",
    PROJECT_ROOT / "scripts" / "analyze_intermediate_damage.py",
    PROJECT_ROOT / "scripts" / "validate_la_fires.py",
    PROJECT_ROOT / "scripts" / "ablation_perimeter_blind.py",
    PROJECT_ROOT / "scripts" / "summarize_la_generalization.py",

]
BANNED_IMPORT_PREFIXES = {
    "sklearn.ensemble",
    "sklearn.linear_model",
    "sklearn.model_selection",
    "sklearn.preprocessing",
}
BANNED_NAMES = {
    "GradientBoostingClassifier",
    "LogisticRegression",
    "RandomForestClassifier",
    "StandardScaler",
    "train_test_split",
}


def _parse(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def test_benchmark_gate_path_does_not_import_sklearn_fitting_apis() -> None:
    offenders: list[str] = []
    for path in GATE_PATHS:
        tree = _parse(path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if any(
                        alias.name == prefix or alias.name.startswith(f"{prefix}.")
                        for prefix in BANNED_IMPORT_PREFIXES
                    ):
                        offenders.append(f"{path}:{node.lineno}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                if module in BANNED_IMPORT_PREFIXES or any(
                    module.startswith(f"{prefix}.") for prefix in BANNED_IMPORT_PREFIXES
                ):
                    offenders.append(f"{path}:{node.lineno}: from {module} import ...")
                for alias in node.names:
                    if alias.name in BANNED_NAMES:
                        offenders.append(f"{path}:{node.lineno}: imports {alias.name}")

    assert offenders == []


def test_benchmark_gate_path_never_calls_fit() -> None:
    offenders: list[str] = []
    for path in GATE_PATHS:
        tree = _parse(path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr in {"fit", "fit_transform", "partial_fit"}:
                    offenders.append(f"{path}:{node.lineno}: calls .{node.func.attr}()")

    assert offenders == []
