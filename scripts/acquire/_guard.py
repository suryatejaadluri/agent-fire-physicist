"""Shared manifest-lock guard for acquisition helpers."""

from __future__ import annotations

import argparse
import os
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST = REPO_ROOT / "data" / "MANIFEST.sha256"
LOCKED_OUTPUT_MESSAGE = (
    "Refusing to overwrite manifest-locked output {path}. "
    "Write to derived/ by default, or pass --update-manifest only as part of the "
    "documented data-lock procedure."
)


def resolve_repo_path(path: Path | str, *, repo_root: Path = REPO_ROOT) -> Path:
    """Resolve a user path against the repo root without following symlinked data."""

    candidate = Path(path)
    return candidate if candidate.is_absolute() else repo_root / candidate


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
    """Refuse writes to manifest-listed paths unless the update flag is explicit."""

    if update_manifest:
        return

    manifest = manifest_path or repo_root / "data" / "MANIFEST.sha256"
    candidate = resolve_repo_path(output_path, repo_root=repo_root)
    candidate_real = os.path.realpath(os.fspath(candidate))

    for rel_path in _manifest_entries(manifest):
        locked_real = os.path.realpath(os.fspath(repo_root / rel_path))
        if candidate_real == locked_real:
            raise SystemExit(LOCKED_OUTPUT_MESSAGE.format(path=rel_path))


def add_update_manifest_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--update-manifest",
        action="store_true",
        help=(
            "Permit writing a manifest-locked output only during the documented "
            "data-lock procedure."
        ),
    )
