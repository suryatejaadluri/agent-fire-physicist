"""Import-smoke: every entrypoint under scripts/ and experiments/ answers --help.

An entrypoint that crashes on ``--help`` (import error, or doing work before
parsing arguments) is broken for every cold-start agent and CI runner that
probes it. The contract: exit 0 on ``--help`` without touching locked data or
the network. Underscore-prefixed modules are helpers, not entrypoints. A file
may be skip-listed ONLY with a named reason.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]

# path (repo-relative, posix) -> named reason. Empty today; additions need a
# reason a reviewer can check, never a bare path.
SKIP_LIST: dict[str, str] = {}

# Entrypoints whose module-level imports need an optional dependency the light
# CI environment does not install (the workflow files hardcode their pip list,
# and extending it needs a workflow-scoped token — ADR-001 ledger, M4 note).
# Checked at runtime: environments that do have the dependency (the bench
# venv, the Mini reviewer) still enforce these entrypoints.
OPTIONAL_DEPENDENCY: dict[str, str] = {
    "scripts/run_plan.py": "yaml",
    "scripts/scout_acquisition.py": "yaml",
}


def entrypoints() -> list[str]:
    found = []
    for base in ("scripts", "experiments"):
        for path in sorted((PROJECT_ROOT / base).rglob("*.py")):
            if path.name.startswith("_"):
                continue
            found.append(path.relative_to(PROJECT_ROOT).as_posix())
    assert found, "entrypoint discovery found nothing — layout changed?"
    return found


@pytest.mark.parametrize("rel_path", entrypoints())
def test_entrypoint_exits_zero_on_help(rel_path: str) -> None:
    if rel_path in SKIP_LIST:
        pytest.skip(f"skip-listed: {SKIP_LIST[rel_path]}")
    dependency = OPTIONAL_DEPENDENCY.get(rel_path)
    if dependency is not None and importlib.util.find_spec(dependency) is None:
        pytest.skip(
            f"requires optional dependency {dependency!r}, absent in this "
            "environment (CI installs the workflows' hardcoded light pip list; "
            "environments with the dependency still enforce this entrypoint)"
        )
    result = subprocess.run(
        [sys.executable, rel_path, "--help"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, (
        f"{rel_path} --help exited {result.returncode}\n"
        f"stdout: {result.stdout[-800:]}\nstderr: {result.stderr[-800:]}"
    )
