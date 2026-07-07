"""Shared receipt writer/verifier for the measurement lab (ADR-001 decision 7b).

Four receipt schemas were hand-rolled across the repo (the benchmark reference
receipts, the agent validation receipt, the intermediate-damage receipt, and
the LA generalization receipts). They repeat one common structure:

  - metadata: git commit, command line, environment fingerprint, sha256 data
    hashes bound to the locked manifest
  - payload: the schema-specific computed-metrics dict
  - history: reference receipts carry a ``receipt_history`` supersession list

This module is the single implementation of that common structure, plus the
verifier lane the benchmark gate runs against reference receipts (tolerance
cap, manifest binding, expected-vs-actual comparison).

Committed receipt artifacts are frozen evidence: this code reads and verifies
old receipts unchanged and never rewrites them. Writer call sites keep their
schema-specific fields; only the shared plumbing lives here.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.config import PROJECT_ROOT
from src.data_paths import legacy_relpath, resolve_data_path, resolve_manifest_path


# Hard ceiling on a reference receipt's pass/fail tolerance. The receipt is
# PR-editable, so it may request a *tighter* tolerance but never a looser one:
# widening the tolerance is a way to smuggle a drifted metric past the frozen
# benchmark.
MAX_TOLERANCE = 0.005

# Pre-M2 legacy manifest location, kept for callers that pin it explicitly. The
# DEFAULT binding manifest resolves dual-layout (ADR-001 M2): the camp2018
# event-pack manifest when the events layout exists, else this legacy path.
MANIFEST_REL = Path("data") / "MANIFEST.sha256"


# ---------------------------------------------------------------------------
# Shared metadata (writer side)
# ---------------------------------------------------------------------------

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def git_commit(root: Path = PROJECT_ROOT) -> str | None:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def command_line() -> str:
    return " ".join(sys.argv)


def generated_at() -> str:
    return datetime.now(timezone.utc).isoformat()


def environment_fingerprint() -> dict[str, str]:
    return {
        "python": sys.version,
        "executable": sys.executable,
        "platform": platform.platform(),
        "cwd": os.getcwd(),
    }


def data_hashes(paths: list[Path], root: Path = PROJECT_ROOT) -> dict[str, str]:
    """sha256 per existing input file, keyed by its root-relative path."""
    hashes: dict[str, str] = {}
    for path in paths:
        if not path.exists():
            continue
        resolved = path.resolve()
        try:
            rel = str(resolved.relative_to(root.resolve()))
        except ValueError:
            rel = str(resolved)
        hashes[rel] = sha256_file(resolved)
    return hashes


def write_receipt(
    path: Path,
    receipt: dict[str, Any],
    *,
    sort_keys: bool = True,
    trailing_newline: bool = True,
    default: Any = None,
) -> None:
    """Serialize a receipt exactly as the historical writers did.

    ``sort_keys``/``trailing_newline``/``default`` exist because the four
    schemas froze slightly different serialization styles; new call sites
    should keep the defaults (fail loud on non-JSON values).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(receipt, indent=2, sort_keys=sort_keys, default=default)
    if trailing_newline:
        text += "\n"
    path.write_text(text, encoding="utf-8")


def load_receipt(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Locked-data manifest core
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ManifestEntry:
    sha256: str
    path: str

    @property
    def absolute_path(self) -> Path:
        # Dual-layout: an event-pack entry (data/events/<event>/...) also
        # resolves at its legacy flat location on an unmigrated tree, and vice
        # versa; the hash check still pins the exact bytes either way.
        return resolve_data_path(self.path)

    @property
    def legacy_path(self) -> str:
        """The entry's legacy-form repo path, for layout-independent matching."""
        return "data/" + legacy_relpath(self.path)


def parse_manifest(path: Path) -> list[ManifestEntry]:
    entries: list[ManifestEntry] = []
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        try:
            digest, rel_path = line.split(maxsplit=1)
        except ValueError as exc:
            raise ValueError(f"{path}:{line_number}: expected '<sha256>  <path>'") from exc

        if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
            raise ValueError(f"{path}:{line_number}: invalid sha256 digest")
        if rel_path.startswith("/") or ".." in Path(rel_path).parts:
            raise ValueError(f"{path}:{line_number}: manifest path must stay under repo root")
        if not rel_path.startswith("data/"):
            raise ValueError(f"{path}:{line_number}: manifest path must start with data/")
        entries.append(ManifestEntry(sha256=digest, path=rel_path))

    if not entries:
        raise ValueError(f"{path}: manifest has no entries")
    return entries


def manifest_hashes(path: Path) -> dict[str, str]:
    """The manifest as a ``{root-relative path: sha256}`` lookup."""
    return {entry.path: entry.sha256 for entry in parse_manifest(path)}


def binding_manifest_path(root: Path = PROJECT_ROOT) -> Path:
    """The Camp manifest reference receipts bind to, resolved dual-layout."""
    return resolve_manifest_path("camp2018", root=root / "data")


def manifest_digest(root: Path = PROJECT_ROOT, manifest_rel: Path | None = None) -> str:
    """SHA-256 of the locked data manifest file itself at run time.

    ``manifest_rel`` pins an explicit root-relative manifest; the default
    resolves dual-layout via ``binding_manifest_path``.
    """
    path = root / manifest_rel if manifest_rel is not None else binding_manifest_path(root)
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# Reference-receipt verifier (the benchmark gate's guard lane)
# ---------------------------------------------------------------------------

def receipt_tolerance(receipt: dict[str, Any]) -> float:
    """Tolerance requested by the receipt itself."""
    return float(receipt["expected"]["tolerance"])


def tolerance_error(receipt: dict[str, Any]) -> str | None:
    """Return a failure reason if the receipt requests a looser tolerance than the cap."""
    requested = receipt_tolerance(receipt)
    if requested > MAX_TOLERANCE:
        return (
            f"receipt tolerance {requested:g} exceeds hard cap {MAX_TOLERANCE:g}; "
            "the gate refuses to loosen the frozen-metric tolerance"
        )
    return None


def effective_tolerance(receipt: dict[str, Any]) -> float:
    """Tolerance actually used for comparison: never looser than the hard cap."""
    return min(receipt_tolerance(receipt), MAX_TOLERANCE)


def manifest_binding_error(
    receipt: dict[str, Any],
    root: Path = PROJECT_ROOT,
    manifest_rel: Path | None = None,
) -> str | None:
    """Return a failure reason if the receipt is not bound to the current manifest.

    The receipt names the exact ``data_manifest_sha256`` it was measured against.
    If that digest is missing, or does not match the SHA-256 of the manifest file
    on disk, the receipt and the data have drifted apart and the gate must fail.
    The manifest resolves dual-layout by default (see ``binding_manifest_path``).
    """
    expected = receipt.get("data_manifest_sha256")
    if not expected:
        return "receipt is missing data_manifest_sha256; cannot bind receipt to locked data"
    manifest_path = root / manifest_rel if manifest_rel is not None else binding_manifest_path(root)
    if not manifest_path.exists():
        return f"data manifest not found for binding check: {manifest_path}"
    actual = manifest_digest(root, manifest_rel)
    if expected != actual:
        return (
            "receipt data_manifest_sha256 does not match the manifest on disk "
            f"({manifest_path}): receipt={expected} actual={actual}"
        )
    return None


@dataclass(frozen=True)
class GateResult:
    name: str
    actual: float
    expected: float
    tolerance: float

    @property
    def delta(self) -> float:
        return abs(self.actual - self.expected)

    @property
    def passed(self) -> bool:
        return self.delta <= self.tolerance


def compare_expected(receipt: dict[str, Any], actuals: dict[str, float]) -> list[GateResult]:
    """Compare fresh metric values against the receipt's frozen ``expected`` block.

    ``actuals`` maps metric names to freshly computed values; every name must
    exist in ``receipt["expected"]``. The comparison uses the capped tolerance.
    """
    expected = receipt["expected"]
    tolerance = effective_tolerance(receipt)
    return [
        GateResult(
            name=name,
            actual=float(value),
            expected=float(expected[name]),
            tolerance=tolerance,
        )
        for name, value in actuals.items()
    ]


# ---------------------------------------------------------------------------
# receipt_history supersession
# ---------------------------------------------------------------------------

def supersede_expected(
    receipt: dict[str, Any],
    new_expected: dict[str, Any],
    *,
    label: str,
    reason_superseded: str,
) -> dict[str, Any]:
    """Move the current ``expected`` block into ``receipt_history`` and install a new one.

    This is the supersession pattern the committed reference receipts carry:
    each superseded benchmark keeps its numbers plus the reason it was
    replaced, so the receipt is the engine's audit trail. Returns the receipt
    for chaining; committed artifacts are only ever rewritten through the
    heavy gate lane with founder sign-off.
    """
    history = list(receipt.get("receipt_history") or [])
    history.append(
        {
            "label": label,
            **{key: value for key, value in receipt["expected"].items()},
            "reason_superseded": reason_superseded,
        }
    )
    receipt["receipt_history"] = history
    receipt["expected"] = dict(new_expected)
    return receipt
