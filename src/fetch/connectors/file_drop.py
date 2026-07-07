"""Manual/commercial ingestion: an operator drops files plus a provenance sidecar.

No harvested script exists for this path — it formalizes the out-of-band
pattern ADR-002's accepted design reserves for commercial data. The operator
supplies the files and a provenance mapping; this module verifies, hashes,
stages, and produces a full :class:`FetchResult` whose receipt goes through
the shared ``src/receipts.py`` writer. The temporal class is computed from
the source's declared model, never taken from the operator's word.
"""

from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

from src.fetch.connectors import ConnectorError
from src.fetch.types import (
    FetchRequest,
    FetchResult,
    SourceSpec,
    UpstreamProvenance,
    compute_temporal_class,
    fetch_result_from_files,
)

REQUIRED_PROVENANCE_KEYS = ("urls", "retrieved_at")


def ingest(
    spec: SourceSpec,
    request: FetchRequest,
    files: list[Path],
    *,
    provenance: Mapping[str, Any],
    staging_dir: Path,
    event_window: tuple[datetime, datetime],
    version_published: datetime | None = None,
) -> FetchResult:
    """Stage operator-dropped files and return a receipt-ready FetchResult."""

    if spec.connector != "file_drop":
        raise ConnectorError(f"source {spec.source_id!r} is not a file_drop source")
    if request.source_id != spec.source_id:
        raise ConnectorError(
            f"request names source {request.source_id!r}, spec is {spec.source_id!r}"
        )
    if not files:
        raise ConnectorError("file_drop ingest needs at least one file")
    missing_keys = [key for key in REQUIRED_PROVENANCE_KEYS if not provenance.get(key)]
    if missing_keys:
        raise ConnectorError(f"provenance sidecar missing required keys: {missing_keys}")

    staged: list[Path] = []
    staging_dir.mkdir(parents=True, exist_ok=True)
    for source_file in files:
        if not source_file.is_file():
            raise ConnectorError(f"dropped file does not exist: {source_file}")
        dest = staging_dir / source_file.name
        if dest.exists():
            raise ConnectorError(f"refusing to overwrite staged file: {dest}")
        shutil.copy2(source_file, dest)
        staged.append(dest)

    upstream = UpstreamProvenance(
        source_id=spec.source_id,
        urls=tuple(str(url) for url in provenance["urls"]),
        retrieved_at=str(provenance["retrieved_at"]),
        license=str(provenance.get("license", spec.license)),
        upstream_version=provenance.get("upstream_version"),
        extra={k: v for k, v in provenance.items() if k not in REQUIRED_PROVENANCE_KEYS},
    )
    temporal_class = compute_temporal_class(
        spec.temporal,
        data_window=request.time_window,
        event_start=event_window[0],
        event_end=event_window[1],
        version_published=version_published,
    )
    return fetch_result_from_files(request, tuple(staged), upstream, temporal_class)
