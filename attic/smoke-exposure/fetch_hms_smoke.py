#!/usr/bin/env python3
"""Fetch NOAA HMS smoke plume shapefiles for the 2018 Camp Fire event window.

Downloads the daily Hazard Mapping System (HMS) smoke polygon shapefiles from
the public NESDIS archive for the Camp Fire window (2018-11-08 through
2018-11-25 by default) and writes an acquisition report with the URL, HTTP
status, byte size, and SHA-256 of every artifact.

It also records the honest availability check for HRRR near-surface smoke
(MASSDEN): the public operational HRRR archive on AWS is probed for MASSDEN
entries in the GRIB index during the Camp Fire window, together with a
post-HRRRv4 positive-control date. Smoke entered operational HRRR with v4
(December 2020), so the 2018 probes are expected to show zero MASSDEN fields;
this script records the evidence instead of asserting the claim.

Saves everything to derived/external/hms/ by default (untracked).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE_DIR))

from scripts.acquire._guard import (  # noqa: E402
    add_update_manifest_arg,
    guard_manifest_locked_output,
)

DEFAULT_OUT_DIR = BASE_DIR / "derived" / "external" / "hms"
DEFAULT_START = "2018-11-08"
DEFAULT_END = "2018-11-25"

HMS_URL_TEMPLATE = (
    "https://satepsanone.nesdis.noaa.gov/pub/FIRE/web/HMS/Smoke_Polygons/"
    "Shapefile/{year}/{month:02d}/hms_smoke{year}{month:02d}{day:02d}.zip"
)

# GRIB index files probed for MASSDEN (near-surface smoke). The 2018 cycles
# span the Camp Fire window; the 2021 cycle is the positive control proving
# the probe finds MASSDEN where it exists.
HRRR_IDX_PROBES = [
    ("hrrr_20181108_t12z", "hrrr.20181108/conus/hrrr.t12z.wrfsfcf00.grib2.idx"),
    ("hrrr_20181109_t00z", "hrrr.20181109/conus/hrrr.t00z.wrfsfcf00.grib2.idx"),
    ("hrrr_20181115_t00z", "hrrr.20181115/conus/hrrr.t00z.wrfsfcf00.grib2.idx"),
    ("hrrr_20210108_t12z_control", "hrrr.20210108/conus/hrrr.t12z.wrfsfcf00.grib2.idx"),
]
HRRR_ARCHIVE_BASE = "https://noaa-hrrr-bdp-pds.s3.amazonaws.com/"

REPORT_NAME = "acquisition_report.json"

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
            "fetch_hms_smoke.py."
        )
    httpx = httpx_module


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help="Output directory. Defaults to untracked derived/external/hms/.",
    )
    parser.add_argument("--start", default=DEFAULT_START, help="First day (YYYY-MM-DD, UTC).")
    parser.add_argument("--end", default=DEFAULT_END, help="Last day inclusive (YYYY-MM-DD, UTC).")
    parser.add_argument(
        "--skip-hrrr-verification",
        action="store_true",
        help="Skip the HRRR MASSDEN availability probes.",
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


def date_range(start: date, end: date) -> list[date]:
    if end < start:
        raise SystemExit(f"ERROR: end {end} is before start {start}")
    days = (end - start).days
    return [start + timedelta(days=offset) for offset in range(days + 1)]


def fetch_one_day(client, day: date, out_dir: Path, *, update_manifest: bool) -> dict:
    url = HMS_URL_TEMPLATE.format(year=day.year, month=day.month, day=day.day)
    zip_path = out_dir / f"hms_smoke{day:%Y%m%d}.zip"
    guard_manifest_locked_output(zip_path, update_manifest=update_manifest)

    record: dict = {"date": day.isoformat(), "url": url, "zip_path": str(zip_path)}
    response = client.get(url)
    record["http_status"] = response.status_code
    if response.status_code != 200:
        record["error"] = f"HTTP {response.status_code}"
        return record

    payload = response.content
    zip_path.write_bytes(payload)
    record["zip_bytes"] = len(payload)
    record["zip_sha256"] = sha256_bytes(payload)

    extracted = []
    with zipfile.ZipFile(zip_path) as archive:
        for name in sorted(archive.namelist()):
            target = out_dir / Path(name).name
            guard_manifest_locked_output(target, update_manifest=update_manifest)
            target.write_bytes(archive.read(name))
            extracted.append(
                {
                    "name": target.name,
                    "bytes": target.stat().st_size,
                    "sha256": sha256_file(target),
                }
            )
    record["extracted"] = extracted
    return record


def probe_hrrr_massden(client, out_dir: Path, *, update_manifest: bool) -> dict:
    probes = []
    for label, key in HRRR_IDX_PROBES:
        url = HRRR_ARCHIVE_BASE + key
        record: dict = {"label": label, "url": url}
        try:
            response = client.get(url)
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
            "HRRR near-surface smoke (MASSDEN) is absent from the public operational "
            "archive for the November 2018 Camp Fire window; it entered operational "
            "HRRR with v4 in December 2020."
        ),
        "probes": probes,
    }


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    start = date.fromisoformat(args.start)
    end = date.fromisoformat(args.end)
    out_dir = Path(args.out_dir)
    guard_manifest_locked_output(out_dir / REPORT_NAME, update_manifest=args.update_manifest)
    out_dir.mkdir(parents=True, exist_ok=True)

    ensure_httpx()
    report: dict = {
        "source": "NOAA NESDIS Hazard Mapping System (HMS) smoke polygons",
        "source_base_url": HMS_URL_TEMPLATE,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "window": {"start": start.isoformat(), "end_inclusive": end.isoformat()},
        "days": [],
    }
    with httpx.Client(timeout=60.0, follow_redirects=True) as client:
        for day in date_range(start, end):
            record = fetch_one_day(client, day, out_dir, update_manifest=args.update_manifest)
            report["days"].append(record)
            status = "ok" if "zip_sha256" in record else record.get("error", "failed")
            print(f"  {day.isoformat()}: {status}")
        if not args.skip_hrrr_verification:
            report["hrrr_smoke_verification"] = probe_hrrr_massden(
                client, out_dir, update_manifest=args.update_manifest
            )

    ok_days = [d for d in report["days"] if "zip_sha256" in d]
    report["summary"] = {
        "days_requested": len(report["days"]),
        "days_acquired": len(ok_days),
        "days_failed": len(report["days"]) - len(ok_days),
    }
    report_path = out_dir / REPORT_NAME
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    print(f"acquired {len(ok_days)}/{len(report['days'])} days -> {report_path}")
    return 0 if ok_days else 1


if __name__ == "__main__":
    raise SystemExit(main())
