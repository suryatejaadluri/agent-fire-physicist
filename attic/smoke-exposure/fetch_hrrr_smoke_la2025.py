#!/usr/bin/env python3
"""Fetch HRRR-smoke near-surface concentration (MASSDEN) for the LA 2025 fires.

Downloads the MASSDEN ("8 m above ground" near-surface smoke mass density,
kg/m3, 3 km CONUS grid) field from every hourly HRRR f00 analysis in the
January 2025 Palisades/Eaton event window, using GRIB-index byte-range subset
reads: for each cycle the .idx file is fetched, the single MASSDEN entry is
located, and only that message's byte range is downloaded (~0.5 MB per hour
instead of the ~45 MB full file). Every artifact is recorded with URL, byte
range, size, and SHA-256 in the acquisition report.

It also records the availability verification for this event window using the
same GRIB-index probe method as scripts/acquire/fetch_hms_smoke.py did for the
2018 Camp Fire, with the expectation inverted: smoke entered operational HRRR
with v4 (December 2020), so the January 2025 probes must show MASSDEN present,
and the 2018 negative-control probe must show zero MASSDEN fields (proving the
probe does not match trivially).

Saves everything to derived/external/hrrr_smoke_la2025/ by default (untracked).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE_DIR))

from scripts.acquire._guard import (  # noqa: E402
    add_update_manifest_arg,
    guard_manifest_locked_output,
)

DEFAULT_OUT_DIR = BASE_DIR / "derived" / "external" / "hrrr_smoke_la2025"

# Event window, fixed a priori (UTC): both fires ignited 2025-01-07 (Palisades
# ~10:30 PST = 18:30 UTC; Eaton ~18:15 PST = 2025-01-08 02:15 UTC) and both
# reached full containment 2025-01-31. Hourly f00 analyses from 00Z Jan 7
# through 23Z Jan 31 inclusive = 600 cycles.
DEFAULT_START = "2025-01-07T00"
DEFAULT_END = "2025-01-31T23"

HRRR_ARCHIVE_BASE = "https://noaa-hrrr-bdp-pds.s3.amazonaws.com/"
CYCLE_KEY_TEMPLATE = "hrrr.{day:%Y%m%d}/conus/hrrr.t{hour:02d}z.wrfsfcf00.grib2"
MASSDEN_TOKEN = ":MASSDEN:8 m above ground:"

# Availability probes (idx-probe method from fetch_hms_smoke.py, expectation
# inverted for a post-HRRRv4 event). The 2018 cycle is the negative control.
HRRR_IDX_PROBES = [
    ("hrrr_20250107_t18z_event", "hrrr.20250107/conus/hrrr.t18z.wrfsfcf00.grib2.idx"),
    ("hrrr_20250108_t06z_event", "hrrr.20250108/conus/hrrr.t06z.wrfsfcf00.grib2.idx"),
    ("hrrr_20250115_t00z_event", "hrrr.20250115/conus/hrrr.t00z.wrfsfcf00.grib2.idx"),
    ("hrrr_20181108_t12z_negative_control", "hrrr.20181108/conus/hrrr.t12z.wrfsfcf00.grib2.idx"),
]

REPORT_NAME = "acquisition_report.json"
FETCH_ATTEMPTS = 3

httpx = None


def ensure_httpx() -> None:
    global httpx
    if httpx is not None:
        return
    try:
        import httpx as httpx_module
    except ImportError:
        raise SystemExit(
            "ERROR: httpx not installed. Install repo dependencies before running "
            "fetch_hrrr_smoke_la2025.py."
        )
    httpx = httpx_module


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help="Output directory. Defaults to untracked derived/external/hrrr_smoke_la2025/.",
    )
    parser.add_argument(
        "--start", default=DEFAULT_START, help="First cycle (YYYY-MM-DDTHH, UTC)."
    )
    parser.add_argument(
        "--end", default=DEFAULT_END, help="Last cycle inclusive (YYYY-MM-DDTHH, UTC)."
    )
    parser.add_argument("--workers", type=int, default=8, help="Concurrent downloads.")
    parser.add_argument(
        "--skip-verification",
        action="store_true",
        help="Skip the MASSDEN availability probes.",
    )
    add_update_manifest_arg(parser)
    return parser


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def cycle_range(start: datetime, end: datetime) -> list[datetime]:
    if end < start:
        raise SystemExit(f"ERROR: end {end} is before start {start}")
    hours = int((end - start).total_seconds() // 3600)
    return [start + timedelta(hours=offset) for offset in range(hours + 1)]


def parse_cycle(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%dT%H").replace(tzinfo=timezone.utc)


def massden_byte_range(idx_text: str) -> tuple[int, int | None]:
    """Locate the single MASSDEN message's byte range from a GRIB .idx file.

    Returns (start, end_inclusive_or_None); a None end means MASSDEN is the
    final message and the range request is open-ended.
    """

    lines = [line for line in idx_text.splitlines() if line.strip()]
    hits = [i for i, line in enumerate(lines) if MASSDEN_TOKEN in line]
    if len(hits) != 1:
        raise ValueError(f"expected exactly one MASSDEN entry, found {len(hits)}")
    position = hits[0]
    start = int(lines[position].split(":")[1])
    if position + 1 < len(lines):
        return start, int(lines[position + 1].split(":")[1]) - 1
    return start, None


def fragment_name(cycle: datetime) -> str:
    return f"massden_{cycle:%Y%m%d}_t{cycle:%H}z_f00.grib2"


def _get_with_retries(client, url: str, **kwargs):
    last_error: Exception | None = None
    for _ in range(FETCH_ATTEMPTS):
        try:
            return client.get(url, **kwargs)
        except Exception as exc:  # noqa: BLE001 - retried, then recorded
            last_error = exc
    raise last_error


def fetch_one_cycle(client, cycle: datetime, out_dir: Path, *, update_manifest: bool) -> dict:
    key = CYCLE_KEY_TEMPLATE.format(day=cycle, hour=cycle.hour)
    grib_url = HRRR_ARCHIVE_BASE + key
    idx_url = grib_url + ".idx"
    target = out_dir / fragment_name(cycle)
    guard_manifest_locked_output(target, update_manifest=update_manifest)

    record: dict = {
        "cycle_utc": cycle.isoformat(),
        "grib_url": grib_url,
        "idx_url": idx_url,
        "fragment_path": str(target),
    }
    try:
        idx_response = _get_with_retries(client, idx_url)
        record["idx_http_status"] = idx_response.status_code
        if idx_response.status_code != 200:
            record["error"] = f"idx HTTP {idx_response.status_code}"
            return record
        idx_text = idx_response.text
        record["idx_sha256"] = sha256_bytes(idx_text.encode("utf-8"))
        record["idx_total_fields"] = sum(1 for line in idx_text.splitlines() if line.strip())
        start, end = massden_byte_range(idx_text)
        record["byte_range"] = {"start": start, "end_inclusive": end}
        expected_bytes = None if end is None else end - start + 1

        if target.exists() and expected_bytes is not None and target.stat().st_size == expected_bytes:
            record["cached"] = True
        else:
            range_header = f"bytes={start}-" if end is None else f"bytes={start}-{end}"
            response = _get_with_retries(client, grib_url, headers={"Range": range_header})
            record["fragment_http_status"] = response.status_code
            if response.status_code not in (200, 206):
                record["error"] = f"fragment HTTP {response.status_code}"
                return record
            target.write_bytes(response.content)
            record["cached"] = False

        record["fragment_bytes"] = target.stat().st_size
        record["fragment_sha256"] = sha256_file(target)
    except Exception as exc:  # noqa: BLE001 - record, never crash acquisition
        record["error"] = f"{type(exc).__name__}: {exc}"
    return record


def probe_massden_availability(client, out_dir: Path, *, update_manifest: bool) -> dict:
    probes = []
    for label, key in HRRR_IDX_PROBES:
        url = HRRR_ARCHIVE_BASE + key
        record: dict = {"label": label, "url": url}
        try:
            response = _get_with_retries(client, url)
            record["http_status"] = response.status_code
            if response.status_code == 200:
                text = response.text
                idx_path = out_dir / f"{label}.idx.txt"
                guard_manifest_locked_output(idx_path, update_manifest=update_manifest)
                idx_path.write_text(text, encoding="utf-8")
                record["idx_path"] = str(idx_path)
                record["idx_sha256"] = sha256_bytes(text.encode("utf-8"))
                record["total_fields"] = sum(1 for line in text.splitlines() if line.strip())
                record["massden_fields"] = sum(
                    1 for line in text.splitlines() if "MASSDEN" in line
                )
            else:
                record["error"] = f"HTTP {response.status_code}"
        except Exception as exc:  # noqa: BLE001 - record, never crash acquisition
            record["error"] = f"{type(exc).__name__}: {exc}"
        probes.append(record)
    return {
        "claim_under_test": (
            "HRRR near-surface smoke (MASSDEN, 8 m above ground) IS present in the "
            "public operational archive for the January 2025 Palisades/Eaton window "
            "(HRRRv4+); the 2018 negative-control cycle must show zero MASSDEN "
            "fields, proving probe specificity."
        ),
        "probes": probes,
    }


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    start = parse_cycle(args.start)
    end = parse_cycle(args.end)
    out_dir = Path(args.out_dir)
    guard_manifest_locked_output(out_dir / REPORT_NAME, update_manifest=args.update_manifest)
    out_dir.mkdir(parents=True, exist_ok=True)

    ensure_httpx()
    cycles = cycle_range(start, end)
    report: dict = {
        "source": "NOAA HRRR operational archive on AWS (noaa-hrrr-bdp-pds)",
        "field": "MASSDEN:8 m above ground:anl (near-surface smoke mass density, kg/m3)",
        "grid": "HRRR CONUS 3 km, hourly f00 analyses",
        "subset_method": (
            "GRIB-index byte-range read: only the single MASSDEN message is "
            "downloaded per cycle; each fragment is a standalone GRIB2 message"
        ),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "window": {"start_cycle": start.isoformat(), "end_cycle_inclusive": end.isoformat()},
        "cycles": [],
    }
    with httpx.Client(timeout=120.0, follow_redirects=True) as client:
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            records = list(
                pool.map(
                    lambda cycle: fetch_one_cycle(
                        client, cycle, out_dir, update_manifest=args.update_manifest
                    ),
                    cycles,
                )
            )
        report["cycles"] = records
        for record in records:
            status = "ok" if "fragment_sha256" in record else record.get("error", "failed")
            cached = " (cached)" if record.get("cached") else ""
            print(f"  {record['cycle_utc']}: {status}{cached}")
        if not args.skip_verification:
            report["massden_availability_verification"] = probe_massden_availability(
                client, out_dir, update_manifest=args.update_manifest
            )

    ok_cycles = [r for r in report["cycles"] if "fragment_sha256" in r]
    report["summary"] = {
        "cycles_requested": len(report["cycles"]),
        "cycles_acquired": len(ok_cycles),
        "cycles_failed": len(report["cycles"]) - len(ok_cycles),
        "total_fragment_bytes": sum(r["fragment_bytes"] for r in ok_cycles),
    }
    report_path = out_dir / REPORT_NAME
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    print(
        f"acquired {len(ok_cycles)}/{len(report['cycles'])} cycles "
        f"({report['summary']['total_fragment_bytes']} bytes) -> {report_path}"
    )
    return 0 if ok_cycles and not report["summary"]["cycles_failed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
