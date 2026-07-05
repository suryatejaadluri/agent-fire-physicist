#!/usr/bin/env python3
"""Small helper for repo-owned long-running jobs to write deterministic heartbeats."""

from __future__ import annotations

import argparse
import os
import re
import time
from pathlib import Path


SAFE_JOB = re.compile(r"[^A-Za-z0-9_.-]+")


def heartbeat_path(job: str, directory: Path = Path("/tmp")) -> Path:
    safe = SAFE_JOB.sub("-", job).strip("-")
    if not safe:
        raise ValueError("job name must contain at least one safe character")
    return directory / f"heartbeat-{safe}.txt"


def write_heartbeat(job: str, status: str, *, directory: Path = Path("/tmp")) -> Path:
    path = heartbeat_path(job, directory)
    epoch = int(time.time())
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    tmp_path.write_text(f"{epoch} {status}\n", encoding="utf-8")
    os.replace(tmp_path, path)
    return path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", help="Stable job name used in /tmp/heartbeat-<job>.txt.")
    parser.add_argument("status", nargs="?", default="running", help="Plain status line.")
    parser.add_argument("--dir", type=Path, default=Path("/tmp"), help="Heartbeat directory.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    path = write_heartbeat(args.job, args.status, directory=args.dir)
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
