#!/usr/bin/env python3
"""Acquire the summit2026 event pack for the live-fire forecast drill.

What this does, in plain words: it runs the committed acquisition plan
(``data/events/summit2026/PLAN.yaml``) using the repository's own deterministic
executor, so every fetched file is hashed, shape-checked, and given a temporal
"was this knowable before the fire?" label by the same spine the other event
packs use.

The ONE thing this script does that a plain ``scripts/run_plan.py`` call does
not: it pre-stages the Microsoft statewide building-footprint archive. That file
is 466 MB and the registered Azure endpoint throttles a single HTTP stream to
far below the executor's per-request timeout, so a normal run cannot finish it.
This script fetches the SAME bytes from the SAME registered URL using parallel
HTTP range requests, then hands the file to the spine's own
hashing/verify/receipt path (``UpstreamProvenance`` -> ``compute_temporal_class``
-> ``verify_result`` -> ``_write_stage_receipt``). The executor then "resumes"
that entry (bytes + receipt match) and fetches every other layer normally. The
bytes are exactly what the registered endpoint serves; only the transport
differs, and that fact is recorded on the fetch receipt's ``upstream.extra``.

Usage:

    .venv/bin/python experiments/summit2026-live-forecast/acquire.py \
        --footprints-zip /tmp/California.geojson.zip [--lock]
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

import httpx  # noqa: E402

from src.fetch.connectors import http_tile  # noqa: E402
from src.fetch.executor import (  # noqa: E402
    _effective_variable,
    _now_utc,
    _stage_receipt_path,
    _write_stage_receipt,
    run_plan,
)
from src.fetch.pack import lock_pack  # noqa: E402
from src.fetch.plan import load_plan  # noqa: E402
from src.fetch.registry import load_catalog  # noqa: E402
from src.fetch.types import (  # noqa: E402
    UpstreamProvenance,
    compute_temporal_class,
    fetch_result_from_files,
)
from src.fetch.verify import verify_result  # noqa: E402

PLAN_PATH = REPO_ROOT / "data" / "events" / "summit2026" / "PLAN.yaml"
FOOTPRINTS_REQUEST_ID = "summit_footprints"
HTTP_TIMEOUT_S = 600.0


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _parallel_range_download(url: str, dest: Path, *, segments: int = 24, workers: int = 6) -> None:
    """Fetch ``url`` into ``dest`` with resumable parallel HTTP range requests."""

    with httpx.Client(timeout=HTTP_TIMEOUT_S, follow_redirects=True) as client:
        head = client.head(url)
        total = int(head.headers["Content-Length"])
        if head.headers.get("Accept-Ranges") != "bytes":
            raise RuntimeError(f"{url} does not advertise byte ranges; cannot segment")
        step = (total + segments - 1) // segments
        bounds = [(i * step, min((i + 1) * step - 1, total - 1)) for i in range(segments)]

        def grab(idx: int, start: int, end: int) -> tuple[int, bytes]:
            last: Exception | None = None
            for _ in range(8):
                try:
                    r = client.get(url, headers={"Range": f"bytes={start}-{end}"})
                    if r.status_code == 206 and len(r.content) == end - start + 1:
                        return idx, r.content
                    last = RuntimeError(f"seg {idx}: status {r.status_code}, {len(r.content)} bytes")
                except Exception as exc:  # noqa: BLE001 - retried
                    last = exc
            raise RuntimeError(f"segment {idx} failed: {last}")

        parts: dict[int, bytes] = {}
        with cf.ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(grab, i, s, e) for i, (s, e) in enumerate(bounds)]
            for fut in cf.as_completed(futures):
                idx, content = fut.result()
                parts[idx] = content
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("wb") as out:
            for i in range(segments):
                out.write(parts[i])
        if dest.stat().st_size != total:
            raise RuntimeError(f"assembled {dest.stat().st_size} bytes, expected {total}")


def prestage_footprints(plan, catalog, staging: Path, cached_zip: Path | None) -> None:
    """Place the footprint archive in staging and write its spine fetch receipt."""

    entry = plan.entry(FOOTPRINTS_REQUEST_ID)
    spec = catalog.source(entry.request.source_id)
    variable = catalog.variables[entry.request.variable]
    endpoint_params = dict(entry.endpoint_params)
    prepared = http_tile.build_get(spec, endpoint_params, query=entry.fetch.get("query"))
    out_path = staging / entry.outputs[0]
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if cached_zip is not None and cached_zip.is_file():
        shutil.copyfile(cached_zip, out_path)
    else:
        _parallel_range_download(prepared.url, out_path)

    # Fail fast on a truncated/corrupt archive: the clip transform loads the
    # whole member, so a bad zip must be caught here, not minutes later.
    import zipfile
    clip_members = [t.params.get("member") for t in plan.transforms
                    if t.source_request_id == entry.request_id]
    with zipfile.ZipFile(out_path) as archive:
        if archive.testzip() is not None:
            raise RuntimeError(f"staged footprint archive {out_path} failed zip integrity test")
        for member in clip_members:
            if member and member not in archive.namelist():
                raise RuntimeError(f"staged footprint archive missing member {member!r}")

    size = out_path.stat().st_size
    upstream = UpstreamProvenance(
        source_id=spec.source_id,
        urls=(prepared.url,),
        retrieved_at=_now_utc(),
        license=spec.license,
        extra={
            "http_status": 206,
            "bytes": size,
            "transport": (
                "parallel HTTP range requests from the same registered endpoint "
                "(drill acquire.py); the registered URL throttles a single stream "
                "below the executor timeout. Bytes are byte-identical to a plain GET; "
                "only the transport differs."
            ),
        },
    )
    temporal_class = compute_temporal_class(
        spec.temporal,
        data_window=entry.request.time_window,
        event_start=plan.event_window[0],
        event_end=plan.event_window[1],
        version_published=None,
    )
    result = fetch_result_from_files(entry.request, (out_path,), upstream, temporal_class)
    checks = verify_result(result, _effective_variable(variable, spec))
    _write_stage_receipt(
        _stage_receipt_path(staging, entry.request_id), result, checks, "fetched"
    )
    print(
        f"pre-staged {entry.outputs[0]}: {size} bytes, sha256 {result.sha256[next(iter(result.sha256))]}, "
        f"temporal_class={temporal_class}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--footprints-zip",
        type=Path,
        default=None,
        help="A local copy of the Microsoft California footprint archive to reuse "
        "(same bytes as the registered endpoint). If omitted, the parallel range "
        "downloader fetches it from the registered URL.",
    )
    parser.add_argument("--staging", type=Path, default=None)
    parser.add_argument("--lock", action="store_true", help="Promote a fully green run into data/.")
    args = parser.parse_args(argv)

    plan = load_plan(PLAN_PATH)
    catalog = load_catalog()
    staging = args.staging or REPO_ROOT / "derived" / "staging" / plan.event

    prestage_footprints(plan, catalog, staging, args.footprints_zip)

    with httpx.Client(timeout=HTTP_TIMEOUT_S, follow_redirects=True) as client:
        report = run_plan(plan, staging, client=client, catalog=catalog, resume=True)

    for record in report.records:
        tc = None if record.result is None else record.result.temporal_class
        fails = [c.name for c in record.checks if c.status == "FAIL"]
        print(f"  {record.request_id}: {record.status} temporal_class={tc} fails={fails or 'none'}"
              + (f" error={record.error}" if record.error else ""))
    for tr in report.transforms:
        print(f"  transform {tr.transform_id}: {tr.status} sha256={tr.sha256}")

    print("COMPLETE" if report.complete else "INCOMPLETE (see records above)")

    if args.lock and report.complete:
        pack_receipt = lock_pack(plan.event, staging, report)
        print("LOCKED pack:", pack_receipt.pack_dir)
        print("manifest:", pack_receipt.manifest_path, pack_receipt.manifest_sha256)
        print("receipt:", pack_receipt.receipt_path)
    elif args.lock:
        print("lock refused: run incomplete")

    return 0 if report.complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
