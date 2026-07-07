"""Shared manifest-lock guard for acquisition helpers."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from src.data_paths import (  # noqa: E402  (path bootstrap must precede import)
    EVENTS_DIRNAME,
    event_pack_relpath,
    legacy_relpath,
)

LOCKED_OUTPUT_MESSAGE = (
    "Refusing to overwrite manifest-locked output {path}. "
    "Write to derived/ by default, or pass --update-manifest only as part of the "
    "documented data-lock procedure."
)


def resolve_repo_path(path: Path | str, *, repo_root: Path = REPO_ROOT) -> Path:
    """Resolve a user path against the repo root without following symlinked data."""

    candidate = Path(path)
    return candidate if candidate.is_absolute() else repo_root / candidate


def _discover_manifests(data_root: Path) -> list[Path]:
    """Every locked-data manifest in either layout (ADR-001 M2).

    Top-level ``*.sha256`` (legacy primaries + curated subsets) plus per-event
    pack manifests ``events/<event>/MANIFEST.sha256``. Missing globs are simply
    empty, so the guard covers whichever layout the tree is in.
    """
    top = sorted(data_root.glob("*.sha256"))
    packs = sorted(data_root.glob(f"{EVENTS_DIRNAME}/*/MANIFEST.sha256"))
    return top + packs


def _manifest_entries(manifest_path: Path) -> list[str]:
    if not manifest_path.exists():
        return []
    entries = []
    for line in manifest_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        parts = line.split(maxsplit=1)
        if len(parts) != 2:
            continue
        entries.append(parts[1])
    return entries


def guard_manifest_locked_output(
    output_path: Path | str,
    *,
    update_manifest: bool,
    repo_root: Path = REPO_ROOT,
    manifest_path: Path | None = None,
) -> None:
    """Refuse writes to manifest-listed paths unless the update flag is explicit.

    A locked file is refused at BOTH of its dual-layout locations (legacy flat
    path and event-pack path), whichever layout the manifest entries use.
    """

    if update_manifest:
        return

    data_root = repo_root / "data"
    manifests = [manifest_path] if manifest_path is not None else _discover_manifests(data_root)
    candidate = resolve_repo_path(output_path, repo_root=repo_root)
    candidate_real = os.path.realpath(os.fspath(candidate))

    for manifest in manifests:
        for rel_path in _manifest_entries(manifest):
            data_rel = rel_path[len("data/") :] if rel_path.startswith("data/") else rel_path
            legacy = legacy_relpath(data_rel)
            for form in {data_rel, legacy, event_pack_relpath(legacy)}:
                locked_real = os.path.realpath(os.fspath(data_root / form))
                if candidate_real == locked_real:
                    raise SystemExit(LOCKED_OUTPUT_MESSAGE.format(path=f"data/{legacy}"))


def add_update_manifest_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--update-manifest",
        action="store_true",
        help=(
            "Permit writing a manifest-locked output only during the documented "
            "data-lock procedure."
        ),
    )
