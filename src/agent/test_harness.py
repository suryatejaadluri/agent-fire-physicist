#!/usr/bin/env python3
"""Inspect leak-free agent payloads without making live LLM calls."""

from __future__ import annotations

import argparse
import contextlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.agent.payloads import build_payloads, find_forbidden_payload_keys
from src.data_paths import resolve_data_path


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--buildings",
        type=Path,
        default=resolve_data_path("test_buildings_10.csv"),
        help="CSV with lat/lon plus whitelisted pre-fire attributes.",
    )
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args(argv)

    with contextlib.redirect_stdout(sys.stderr):
        payloads = build_payloads(args.buildings, limit=args.limit)
    offenders = []
    for payload in payloads:
        offenders.extend(
            f"{payload['building_id']}:{path}"
            for path in find_forbidden_payload_keys(payload)
        )
    if offenders:
        print("Forbidden payload fields found:", file=sys.stderr)
        for offender in offenders:
            print(f"  {offender}", file=sys.stderr)
        return 2

    buildings_path = args.buildings.resolve()
    output = {
        "buildings_path": str(buildings_path.relative_to(PROJECT_ROOT)),
        "n_payloads": len(payloads),
        "payloads": payloads,
    }
    text = json.dumps(output, indent=2, sort_keys=True, default=str) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
