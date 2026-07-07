#!/usr/bin/env python3
"""Execute a committed acquisition PLAN.yaml (ADR-002 P1).

Running the plan IS the reproduction command for its event pack:

    .venv/bin/python scripts/run_plan.py data/events/la2025/PLAN.yaml

Fetches land in staging only (default ``derived/staging/<event>/``); nothing
touches ``data/`` unless ``--lock`` promotes a fully green run through
``src.fetch.pack.lock_pack``. Re-runs resume from staged receipts.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

import httpx  # noqa: E402

from src.fetch.executor import run_plan  # noqa: E402
from src.fetch.pack import lock_pack  # noqa: E402
from src.fetch.plan import load_plan  # noqa: E402

HTTP_TIMEOUT_S = 600.0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path, help="Path to the event's PLAN.yaml.")
    parser.add_argument(
        "--staging",
        type=Path,
        default=None,
        help="Staging directory (default: derived/staging/<event>). Never under data/.",
    )
    parser.add_argument(
        "--no-resume",
        action="store_true",
        help="Ignore staged receipts and refetch everything.",
    )
    parser.add_argument(
        "--lock",
        action="store_true",
        help="After a fully green run, promote staging into data/events/<event>/.",
    )
    parser.add_argument(
        "--lock-root",
        type=Path,
        default=None,
        help="Repo root lock_pack writes under (default: this repo). For rehearsal locks.",
    )
    parser.add_argument(
        "--receipts-dir",
        type=Path,
        default=None,
        help="Directory for the lock receipt (default: receipts/runs/acquire_<event>_<date>).",
    )
    parser.add_argument(
        "--update-manifest",
        action="store_true",
        help="Permit lock_pack to supersede manifest-locked outputs (data-lock procedure only).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    plan = load_plan(args.plan)
    staging = args.staging or REPO_ROOT / "derived" / "staging" / plan.event

    with httpx.Client(timeout=HTTP_TIMEOUT_S, follow_redirects=True) as client:
        report = run_plan(plan, staging, client=client, resume=not args.no_resume)

    payload = report.as_payload()
    if args.lock and report.complete:
        lock_kwargs = {}
        if args.lock_root is not None:
            lock_kwargs["repo_root"] = args.lock_root
        if args.receipts_dir is not None:
            lock_kwargs["receipts_dir"] = args.receipts_dir
        pack_receipt = lock_pack(
            plan.event,
            staging,
            report,
            update_manifest=args.update_manifest,
            **lock_kwargs,
        )
        payload["lock"] = {
            "pack_dir": str(pack_receipt.pack_dir),
            "manifest": str(pack_receipt.manifest_path),
            "manifest_sha256": pack_receipt.manifest_sha256,
            "receipt": str(pack_receipt.receipt_path),
        }
    elif args.lock:
        payload["lock"] = "refused: run is not complete (see records/checks above)"

    print(json.dumps(payload, indent=2, default=str))
    return 0 if report.complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
