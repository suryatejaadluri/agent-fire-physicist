"""``lock_pack`` — the only door from staging into ``data/events/<event>/``.

Mechanizes the documented data-lock procedure (docs/DATA_STANDARD.md): every
check green, every plan output present, then copy into the event pack, write
or extend the per-event ``MANIFEST.sha256``, and emit the acquisition receipt
through ``src/receipts.py`` (ADR-001 decision 7b / ADR-002 decision 2).

Refusals (all loud, none silent):

* any UNFILLED plan entry, FAIL check, or skipped transform;
* any staged byte that no longer matches the run report's hash (tamper check);
* any staged file whose hash differs from its committed manifest entry — the
  failure lists per-file drift (manifest hash vs staged hash) and writes
  nothing, so a drifted re-run can never partially materialize a pack;
* any *existing* destination holding different bytes, unless
  ``update_manifest=True`` — the locked-output refusal pattern extracted from
  ``scripts/acquire/_guard.py`` (extracted, never imported; ADR-001
  decision 4). Every conflicting destination is named, and reproduction
  drift is reported first — an overwrite conflict never masks it.

Reproduce-mode semantics: a manifest-locked path whose target is absent (or
byte-identical) and whose staged hash EQUALS the committed manifest entry is
written — re-materializing committed evidence is reproduction, not
modification, and needs no flag. Only a hash mismatch requires
``update_manifest=True``; re-locking identical bytes is an idempotent no-op.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src import receipts
from src.fetch.executor import AcquisitionReport

EVENTS_DIRNAME = "events"
MANIFEST_FILENAME = "MANIFEST.sha256"

LOCKED_OUTPUT_MESSAGE = (
    "Refusing to overwrite manifest-locked output {path}. "
    "Pass update_manifest=True only as part of the documented data-lock procedure."
)

REPRODUCTION_DRIFT_MESSAGE = (
    "staged bytes do not reproduce the committed manifest — refusing to lock. "
    "update_manifest=True (documented data-lock procedure) is the only path for "
    "an accepted change. Per-file drift"
)


class PackError(RuntimeError):
    """The staged run is not lockable, or the lock would violate a manifest."""


@dataclass(frozen=True)
class PackReceipt:
    """What one lock produced: the pack location, manifest, and receipt path."""

    event: str
    pack_dir: Path
    manifest_path: Path
    manifest_sha256: str
    files: dict[str, str]
    receipt_path: Path


def _manifest_entries(path: Path) -> dict[str, str]:
    """``{repo-relative path: sha256}`` via the canonical parser; empty for a
    missing or entry-less manifest file."""
    if not path.exists() or not path.read_text(encoding="utf-8").strip():
        return {}
    return {entry.path: entry.sha256 for entry in receipts.parse_manifest(path)}


def _manifest_locked_paths(repo_root: Path) -> dict[str, str]:
    """Every ``data/...`` path any manifest locks, with its hash (guard input)."""

    locked: dict[str, str] = {}
    data_root = repo_root / "data"
    manifests = sorted(data_root.glob("*.sha256"))
    manifests += sorted(data_root.glob(f"{EVENTS_DIRNAME}/*/{MANIFEST_FILENAME}"))
    for manifest in manifests:
        locked.update(_manifest_entries(manifest))
    return locked


def lock_pack(
    event: str,
    staging: Path,
    report: AcquisitionReport,
    *,
    repo_root: Path = receipts.PROJECT_ROOT,
    receipts_dir: Path | None = None,
    update_manifest: bool = False,
) -> PackReceipt:
    """Promote a complete staged run into the event pack, with receipt."""

    if event != report.plan.event:
        raise PackError(f"lock_pack called for {event!r} but the report is for {report.plan.event!r}")

    problems: list[str] = []
    for record in report.unfilled:
        problems.append(f"UNFILLED {record.request_id}: {record.error}")
    for check in report.failed_checks:
        problems.append(f"FAIL {check.name}: {check.detail}")
    for transform in report.failed_transforms:
        problems.append(f"TRANSFORM {transform.transform_id}: {transform.error}")
    if problems:
        raise PackError("staged run is not lockable:\n  " + "\n  ".join(problems))

    staged = report.staged_files()
    missing_outputs = [out for out in report.plan.all_outputs if out not in staged]
    if missing_outputs:
        raise PackError(f"plan outputs missing from the staged run: {missing_outputs}")

    # Tamper check: the bytes on disk must still be the bytes the run hashed.
    for out, digest in sorted(staged.items()):
        staged_path = staging / out
        if not staged_path.is_file():
            raise PackError(f"staged file vanished before lock: {staged_path}")
        actual = receipts.sha256_file(staged_path)
        if actual != digest:
            raise PackError(
                f"staged file changed since the run hashed it: {out} "
                f"(run {digest}, disk {actual})"
            )

    pack_dir = repo_root / "data" / EVENTS_DIRNAME / event
    manifest_path = pack_dir / MANIFEST_FILENAME
    locked = _manifest_locked_paths(repo_root)

    # Locked-output guard (the _guard.py pattern) with reproduce-mode
    # semantics: staged bytes matching the committed manifest entry may land on
    # an absent (or identical) target — that is re-materialization of committed
    # evidence, not modification. A staged hash that DIFFERS from its manifest
    # entry is reproduction drift: collected across the whole run and refused
    # in one loud, per-file listing before a single byte is copied.
    copies: list[tuple[Path, Path, str]] = []
    drift: list[str] = []
    conflicts: list[str] = []
    for out, digest in sorted(staged.items()):
        rel = f"data/{EVENTS_DIRNAME}/{event}/{out}"
        dest = repo_root / rel
        dest_real = Path(os.path.realpath(os.fspath(dest)))
        locked_digest = locked.get(rel)
        if locked_digest is not None and locked_digest != digest and not update_manifest:
            drift.append(f"{rel}: manifest {locked_digest}, staged {digest}")
            continue
        if dest_real.exists():
            existing = receipts.sha256_file(dest_real)
            if existing == digest:
                continue
            if not update_manifest:
                conflicts.append(rel)
                continue
        copies.append((staging / out, dest, digest))
    if drift:
        raise PackError(REPRODUCTION_DRIFT_MESSAGE + ":\n  " + "\n  ".join(drift))
    if conflicts:
        raise PackError(
            "\n".join(LOCKED_OUTPUT_MESSAGE.format(path=rel) for rel in conflicts)
        )

    for src_path, dest, digest in copies:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_path, dest)
        actual = receipts.sha256_file(dest)
        if actual != digest:
            raise PackError(f"post-copy hash mismatch at {dest}: expected {digest}, got {actual}")

    # Extend (never silently rewrite) the per-event manifest.
    manifest_entries = _manifest_entries(manifest_path)
    for out, digest in staged.items():
        rel = f"data/{EVENTS_DIRNAME}/{event}/{out}"
        prior = manifest_entries.get(rel)
        if prior is not None and prior != digest and not update_manifest:
            raise PackError(
                f"manifest already locks {rel} at {prior}; refusing to move it to {digest} "
                "without update_manifest=True"
            )
        manifest_entries[rel] = digest
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(
        "".join(f"{digest}  {rel}\n" for rel, digest in sorted(manifest_entries.items())),
        encoding="utf-8",
    )
    manifest_sha256 = receipts.sha256_file(manifest_path)

    files = {f"data/{EVENTS_DIRNAME}/{event}/{out}": digest for out, digest in sorted(staged.items())}
    if receipts_dir is None:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
        receipts_dir = repo_root / "receipts" / "runs" / f"acquire_{event}_{stamp}"
    receipt_path = receipts_dir / "receipt.json"
    receipt: dict[str, Any] = {
        "kind": "acquisition_pack",
        "schema": "acquisition_pack_v1",
        "generated_at": receipts.generated_at(),
        "git_commit": receipts.git_commit(),
        "command": receipts.command_line(),
        "environment": receipts.environment_fingerprint(),
        "event": event,
        "pack_manifest": f"data/{EVENTS_DIRNAME}/{event}/{MANIFEST_FILENAME}",
        "pack_manifest_sha256": manifest_sha256,
        "files": files,
        **report.as_payload(),
    }
    receipts.write_receipt(receipt_path, receipt)

    return PackReceipt(
        event=event,
        pack_dir=pack_dir,
        manifest_path=manifest_path,
        manifest_sha256=manifest_sha256,
        files=files,
        receipt_path=receipt_path,
    )
