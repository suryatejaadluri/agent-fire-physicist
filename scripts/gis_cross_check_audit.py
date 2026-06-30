#!/usr/bin/env python3
"""Run the GIS Specialist cross-check audit with repo-local defaults."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CROSS_CHECK = Path(
    "/Users/jarvis-ops/.openclaw/workspace-gis-specialist/skills/cross-check-audit/scripts/cross_check_audit.py"
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="data/processed/camp_fire_layer1_clean")
    parser.add_argument("--output", default="reports/gis_cross_check_audit.md")
    parser.add_argument("--json-output", default="reports/gis_cross_check_audit.json")
    parser.add_argument("--expected-crs", default="EPSG:4326")
    args = parser.parse_args(argv)

    if not CROSS_CHECK.exists():
        print(f"GIS cross-check script not found: {CROSS_CHECK}", file=sys.stderr)
        return 1

    cmd = [
        sys.executable,
        str(CROSS_CHECK),
        "--input",
        args.input,
        "--output",
        args.output,
        "--json-output",
        args.json_output,
        "--expected-crs",
        args.expected_crs,
    ]
    return subprocess.run(cmd, check=False, cwd=PROJECT_ROOT).returncode


if __name__ == "__main__":
    raise SystemExit(main())
