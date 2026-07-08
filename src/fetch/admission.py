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
* Each receipt file entry is cross-checked against the event's committed
  manifest: a receipt whose per-file sha256 contradicts the manifest entry is
  describing bytes that are NOT the committed ones, so its classification is
  untrusted for that file and the input is refused
  (``ReceiptManifestMismatchError``) — unless another receipt for the event
  binds the committed digest, in which case that receipt's class wins.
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
from src.data_paths import (
    EVENTS_DIRNAME,
    classify_event,
    data_dir,
    is_pack_relpath,
    resolve_manifest_path,
)
from src.receipts import manifest_hashes

FORECAST_CLEAN = "forecast_clean"

# camp2018 was locked before the acquisition-receipt lane existed; its manifest
# carries no temporal_class to enforce. Explicit allowlist, never extended
# silently: pre-receipt-lane data, temporal law enforced by H7 review.
PRE_RECEIPT_LANE_EVENTS = frozenset({"camp2018"})


class TemporalAdmissionError(RuntimeError):
    """A forecast run tried to consume a non-forecast_clean fragment."""


class ReceiptManifestMismatchError(TemporalAdmissionError):
    """A forecast run tried to consume a file whose only classifying receipt
    binds a sha256 that contradicts the committed manifest entry — the receipt
    describes different bytes, so its temporal classification proves nothing
    about the committed file."""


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


def _committed_manifest_hashes(event: str, root: Path) -> dict[str, str] | None:
    """The event's committed ``{pack path: sha256}``, or None when no manifest
    is committed (nothing to cross-check; absence is H7 review jurisdiction)."""
    manifest = resolve_manifest_path(event, root=root / "data")
    if not manifest.is_file():
        return None
    return manifest_hashes(manifest)


def _classified_pack_files(
    event: str, root: Path
) -> tuple[dict[str, str], dict[str, tuple[str, str, str]]]:
    """``(classes, mismatches)`` from the event's acquisition receipts.

    ``classes`` maps pack paths to trusted temporal classes. ``mismatches``
    maps pack paths whose ONLY classifying receipts contradict the committed
    manifest to ``(receipt name, receipt sha256, manifest sha256)``: those
    receipts bind different bytes, so no class is trusted for the file. A path
    both matched and mismatched across receipts counts as matched — a
    regenerated receipt supersedes a stale one.
    """
    committed = _committed_manifest_hashes(event, root)
    classes: dict[str, str] = {}
    mismatches: dict[str, tuple[str, str, str]] = {}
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
            if not temporal_class:
                continue
            committed_digest = committed.get(pack_path) if committed else None
            if committed_digest is not None and committed_digest != digest:
                mismatches[pack_path] = (receipt_dir.name, digest, committed_digest)
                continue
            classes[pack_path] = temporal_class
    for pack_path in classes:
        mismatches.pop(pack_path, None)
    return classes, mismatches


def acquisition_temporal_classes(event: str, *, root: Path = PROJECT_ROOT) -> dict[str, str]:
    """``{pack path: temporal_class}`` from the event's acquisition receipts.

    Pack files are joined to fetch records by sha256; a transform output
    inherits the temporal_class of the record it derives ``from``. Files whose
    class no receipt establishes are simply absent from the result — as are
    files whose only classifying receipts contradict the committed manifest
    (see ``ReceiptManifestMismatchError``).
    """
    classes, _ = _classified_pack_files(event, root)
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
    errors, _ = _forecast_admission_findings(paths, data_root=data_root, root=root)
    return errors


def _forecast_admission_findings(
    paths: Iterable[Path | str],
    *,
    data_root: Path | str | None = None,
    root: Path = PROJECT_ROOT,
) -> tuple[list[str], bool]:
    """``(refusal reasons, any_mismatch)`` — the second element is True when at
    least one refusal is a receipt/manifest digest mismatch."""
    base = data_dir(data_root)
    errors: list[str] = []
    any_mismatch = False
    findings_by_event: dict[str, tuple[dict[str, str], dict[str, tuple[str, str, str]]]] = {}
    for path in paths:
        located = _event_and_pack_path(path, base)
        if located is None:
            continue
        event, pack_path = located
        if event in PRE_RECEIPT_LANE_EVENTS:
            continue
        if event not in findings_by_event:
            findings_by_event[event] = _classified_pack_files(event, root)
        classes, mismatches = findings_by_event[event]
        if pack_path in mismatches:
            receipt_name, receipt_digest, committed_digest = mismatches[pack_path]
            any_mismatch = True
            errors.append(
                f"forecast mode refuses {pack_path}: acquisition receipt {receipt_name} "
                f"binds sha256 {receipt_digest} but the committed manifest records "
                f"{committed_digest} (receipt/manifest digest mismatch -- the receipt's "
                "temporal classification describes different bytes, so it proves nothing "
                "about the committed file)"
            )
            continue
        temporal_class = classes.get(pack_path)
        if temporal_class is not None and temporal_class != FORECAST_CLEAN:
            errors.append(
                f"forecast mode refuses {pack_path}: temporal_class={temporal_class} "
                "(ADR-002 decision 3: only forecast_clean fragments may enter a forecast run)"
            )
    return errors, any_mismatch


def assert_forecast_admissible(
    paths: Iterable[Path | str],
    *,
    data_root: Path | str | None = None,
    root: Path = PROJECT_ROOT,
) -> None:
    """Raise ``TemporalAdmissionError`` if any input is refused in forecast mode
    (``ReceiptManifestMismatchError`` when a refusal is a digest mismatch)."""
    errors, any_mismatch = _forecast_admission_findings(paths, data_root=data_root, root=root)
    if errors:
        error_type = ReceiptManifestMismatchError if any_mismatch else TemporalAdmissionError
        raise error_type("; ".join(errors))
