"""Locked-data manifest primitives (``<sha256>  <path>`` lines).

Promoted to the spine from ``scripts/acquire_verify.py`` (ADR-001 decision 4:
anything two consumers need is spine): the acquire-verify gate entrypoint and
the agent run harness both parse and hash-check the same manifests, and the
spine may not import from ``scripts/``.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from src.data_paths import legacy_relpath, resolve_data_path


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


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
