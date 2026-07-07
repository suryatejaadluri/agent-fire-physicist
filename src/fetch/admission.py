"""Forecast-mode temporal admission (ADR-002 decision 3, second half).

``compute_temporal_class`` (src/fetch/types.py) is the first half of the
decision: every acquired fragment carries a computed label. This module is the
enforcement half: a forecast entrypoint hands its data inputs to
``assert_forecast_admissible`` and the run REFUSES, loudly, any input whose
acquisition receipt classifies it as anything but ``forecast_clean``.

What is checked, exactly:

* An input is mapped to its event pack (``data/events/<event>/...``) via the
  canonical ``src.data_paths`` rules, so both layouts resolve identically.
* The event's committed acquisition receipts (``receipts/runs/acquire_<event>_*``)
  are read; each pack file is joined to its fetch record's ``temporal_class``
  by sha256 (transform outputs inherit the class of their source record).
* A receipt-covered input that is not ``forecast_clean`` is refused.

Inputs predating the receipt lane (the camp2018 legacy files, acquired before
ADR-002 existed) are exempt via ``PRE_RECEIPT_LANE_EVENTS`` — pre-receipt-lane
data, temporal law enforced by H7 review. A pack file not covered by any
receipt is not refused here either: absence of a receipt is the H7 reviewer's
jurisdiction; this gate only enforces labels the machine actually computed.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from src.config import PROJECT_ROOT
from src.data_paths import EVENTS_DIRNAME, classify_event, data_dir, is_pack_relpath

FORECAST_CLEAN = "forecast_clean"

# camp2018 was locked before the acquisition-receipt lane existed; its manifest
# carries no temporal_class to enforce. Explicit allowlist, never extended
# silently: pre-receipt-lane data, temporal law enforced by H7 review.
PRE_RECEIPT_LANE_EVENTS = frozenset({"camp2018"})


class TemporalAdmissionError(RuntimeError):
    """A forecast run tried to consume a non-forecast_clean fragment."""


def _event_and_pack_path(path: Path | str, base: Path) -> tuple[str, str] | None:
    """Map an input file to ``(event, "data/events/<event>/<rest>")``.

    ``base`` is the data root the input logically lives under. Lexical
    containment is tried before resolved containment (symlink-farm roots), the
    same order ``scripts/ablation_perimeter_blind.py`` established. Returns
    None for a path outside the data root — nothing to classify.
    """
    candidate = Path(path)
    for probe, root in ((candidate, base), (candidate.resolve(), base.resolve())):
        try:
            rel = probe.relative_to(root).as_posix()
        except ValueError:
            continue
        if is_pack_relpath(rel):
            parts = rel.split("/", 2)
            if len(parts) < 3:
                return None
            return parts[1], f"data/{rel}"
        event, pack_rel = classify_event(rel)
        return event, f"data/{EVENTS_DIRNAME}/{event}/{pack_rel}"
    return None


def acquisition_temporal_classes(event: str, *, root: Path = PROJECT_ROOT) -> dict[str, str]:
    """``{pack path: temporal_class}`` from the event's acquisition receipts.

    Pack files are joined to fetch records by sha256; a transform output
    inherits the temporal_class of the record it derives ``from``. Files whose
    class no receipt establishes are simply absent from the result.
    """
    classes: dict[str, str] = {}
    for receipt_dir in sorted((root / "receipts" / "runs").glob(f"acquire_{event}_*")):
        receipt_path = receipt_dir / "receipt.json"
        if not receipt_path.is_file():
            continue
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        by_digest: dict[str, str] = {}
        by_request: dict[str, str] = {}
        for record in receipt.get("records") or []:
            temporal_class = record.get("temporal_class")
            if not temporal_class:
                continue
            by_request[record.get("request_id", "")] = temporal_class
            for digest in (record.get("files") or {}).values():
                by_digest[digest] = temporal_class
        for transform in receipt.get("transforms") or []:
            temporal_class = by_request.get(transform.get("from", ""))
            digest = transform.get("sha256")
            if temporal_class and digest:
                by_digest[digest] = temporal_class
        for pack_path, digest in (receipt.get("files") or {}).items():
            temporal_class = by_digest.get(digest)
            if temporal_class:
                classes[pack_path] = temporal_class
    return classes


def forecast_admission_errors(
    paths: Iterable[Path | str],
    *,
    data_root: Path | str | None = None,
    root: Path = PROJECT_ROOT,
) -> list[str]:
    """Refusal reasons for every input a forecast run may not consume.

    ``data_root`` is the locked data root the inputs live under (defaults to
    the active ``DATA_DIR``); ``root`` is the repo root whose committed
    ``receipts/runs/`` acquisition receipts are consulted.
    """
    base = data_dir(data_root)
    errors: list[str] = []
    classes_by_event: dict[str, dict[str, str]] = {}
    for path in paths:
        located = _event_and_pack_path(path, base)
        if located is None:
            continue
        event, pack_path = located
        if event in PRE_RECEIPT_LANE_EVENTS:
            continue
        if event not in classes_by_event:
            classes_by_event[event] = acquisition_temporal_classes(event, root=root)
        temporal_class = classes_by_event[event].get(pack_path)
        if temporal_class is not None and temporal_class != FORECAST_CLEAN:
            errors.append(
                f"forecast mode refuses {pack_path}: temporal_class={temporal_class} "
                "(ADR-002 decision 3: only forecast_clean fragments may enter a forecast run)"
            )
    return errors


def assert_forecast_admissible(
    paths: Iterable[Path | str],
    *,
    data_root: Path | str | None = None,
    root: Path = PROJECT_ROOT,
) -> None:
    """Raise ``TemporalAdmissionError`` if any input is refused in forecast mode."""
    errors = forecast_admission_errors(paths, data_root=data_root, root=root)
    if errors:
        raise TemporalAdmissionError("; ".join(errors))
