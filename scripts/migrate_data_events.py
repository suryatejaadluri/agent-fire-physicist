#!/usr/bin/env python3
"""Migrate a data root into ADR-001 event packs (``data/events/<event>/``).

ADR-001 decision 2: "Data becomes event packs: ``data/events/<event>/`` with a
per-event ``MANIFEST.sha256`` (la2025 is already the template; camp2018 migrates
mechanically). Data is indexed by event, never by hypothesis."

The event <-> path mapping is owned by ``src/data_paths.py`` and imported here, so
this script and the runtime resolver can never drift.

Contract (every one of these is a hard invariant):
  * Dry-run by DEFAULT — prints the full move + manifest plan and changes nothing.
    ``--apply`` executes it.
  * Manifest-driven — only files listed in a manifest are moved. Files on disk
    that no manifest locks are reported and LEFT IN PLACE (never guessed into an
    event).
  * Hashes are receipts, never altered. Every file's sha256 is re-verified
    against its manifest entry; the script only remaps the *path* an entry
    points at. If any file's bytes do not match its manifest hash — i.e. a
    content change would be required — it ABORTS loudly and moves nothing.
  * Idempotent — re-running on an already-migrated tree is a safe no-op. Both
    top-level manifests and per-event pack manifests are discovered, so a second
    run finds every file already in place and does nothing.

Usage:
    python scripts/migrate_data_events.py [--root DATA_DIR]      # dry-run plan
    python scripts/migrate_data_events.py [--root DATA_DIR] --apply
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.data_paths import (  # noqa: E402  (path bootstrap must precede import)
    EVENTS_DIRNAME,
    event_pack_relpath,
    is_pack_relpath,
)

# Roles of the top-level manifests the migration knows how to handle. Any
# top-level *.sha256 not declared here aborts the run: an undeclared manifest is
# a founder decision, never a guess.
ROLE_PRIMARY = "primary"  # canonical full listing for an event; superseded by the per-event pack manifest
ROLE_CURATED = "curated"  # a named cross-cutting subset; remapped in place, kept at the top level

MANIFEST_SPECS: dict[str, str] = {
    "MANIFEST.sha256": ROLE_PRIMARY,
    "MANIFEST-la2025.sha256": ROLE_PRIMARY,
    "MANIFEST-r4.sha256": ROLE_CURATED,
}


class MigrationAbort(RuntimeError):
    """Raised (and reported loudly) when the tree is not safe to migrate."""


@dataclass
class Move:
    event: str
    src: Path  # legacy location on disk
    dst: Path  # event-pack location on disk
    sha: str


@dataclass
class InPlace:
    event: str
    path: Path  # already at its event-pack location
    sha: str


@dataclass
class Plan:
    root: Path
    moves: list[Move] = field(default_factory=list)
    in_place: list[InPlace] = field(default_factory=list)
    per_event_manifests: dict[Path, str] = field(default_factory=dict)  # path -> content
    curated_rewrites: dict[Path, str] = field(default_factory=dict)  # path -> content
    primary_removals: list[Path] = field(default_factory=list)
    unmapped: list[Path] = field(default_factory=list)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_manifest(path: Path) -> list[tuple[str, str]]:
    """Return ``[(sha256, repo_relative_path)]`` for a ``<hash>␠␠data/...`` file."""
    entries: list[tuple[str, str]] = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            digest, rel_path = line.split(maxsplit=1)
        except ValueError as exc:  # pragma: no cover - malformed manifest
            raise MigrationAbort(f"{path.name}:{lineno}: cannot parse manifest line: {line!r}") from exc
        rel_path = rel_path.strip()
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise MigrationAbort(f"{path.name}:{lineno}: not a sha256 digest: {digest!r}")
        if not rel_path.startswith("data/"):
            raise MigrationAbort(
                f"{path.name}:{lineno}: manifest entry must be repo-relative under data/: {rel_path!r}"
            )
        entries.append((digest, rel_path))
    return entries


def _data_relpath(repo_relpath: str) -> str:
    """Strip the leading ``data/`` from a manifest entry path."""
    return repo_relpath[len("data/") :]


def _event_of_canonical(canonical_data: str) -> str:
    """``data/events/<event>/...`` -> ``<event>``."""
    parts = canonical_data.split("/")
    # ["data", "events", "<event>", ...]
    return parts[2]


def discover_manifests(root: Path) -> list[Path]:
    """Top-level ``*.sha256`` plus per-event pack ``events/*/MANIFEST.sha256``."""
    top = sorted(root.glob("*.sha256"))
    packs = sorted(root.glob(f"{EVENTS_DIRNAME}/*/MANIFEST.sha256"))
    return top + packs


def build_plan(root: Path) -> Plan:
    root = root.resolve()
    plan = Plan(root=root)

    manifests = discover_manifests(root)
    if not manifests:
        raise MigrationAbort(f"no manifests (*.sha256) found under {root}")

    # canonical_data ("data/events/<event>/<rel>") -> sha256
    file_hash: dict[str, str] = {}
    # canonical_data -> legacy data-relative path (only when a legacy entry was seen)
    legacy_of: dict[str, str] = {}
    # top-level curated manifests to rewrite in place
    curated: list[Path] = []
    # top-level primary manifests to remove (superseded by per-event manifests)
    primaries: list[Path] = []

    for manifest in manifests:
        top_level = manifest.parent == root
        if top_level:
            role = MANIFEST_SPECS.get(manifest.name)
            if role is None:
                raise MigrationAbort(
                    f"unknown top-level manifest {manifest.name!r}: declare its role in "
                    f"MANIFEST_SPECS (primary vs curated) — founder decides, do not guess"
                )
            if role == ROLE_CURATED:
                curated.append(manifest)
            elif role == ROLE_PRIMARY:
                primaries.append(manifest)

        for digest, repo_rel in parse_manifest(manifest):
            rel = _data_relpath(repo_rel)
            if is_pack_relpath(rel):
                canonical_data = f"data/{rel}"  # already in event-pack form
            else:
                canonical_data = f"data/{event_pack_relpath(rel)}"
                legacy_of.setdefault(canonical_data, rel)
            prior = file_hash.get(canonical_data)
            if prior is not None and prior != digest:
                raise MigrationAbort(
                    f"hash conflict for {canonical_data}: {prior} vs {digest} "
                    f"(seen across manifests) — receipts disagree, refusing"
                )
            file_hash[canonical_data] = digest

    # Resolve each canonical file to a concrete action, verifying hashes.
    for canonical_data in sorted(file_hash):
        sha = file_hash[canonical_data]
        event = _event_of_canonical(canonical_data)
        pack_fs = root / canonical_data[len("data/") :]
        if pack_fs.exists():
            actual = sha256_file(pack_fs)
            if actual != sha:
                raise MigrationAbort(
                    f"hash mismatch at pack path {pack_fs}: manifest {sha} != actual {actual} "
                    f"— a content change would be required, refusing (hashes are receipts)"
                )
            plan.in_place.append(InPlace(event=event, path=pack_fs, sha=sha))
            continue
        legacy_rel = legacy_of.get(canonical_data)
        legacy_fs = root / legacy_rel if legacy_rel is not None else None
        if legacy_fs is not None and legacy_fs.exists():
            actual = sha256_file(legacy_fs)
            if actual != sha:
                raise MigrationAbort(
                    f"hash mismatch at legacy path {legacy_fs}: manifest {sha} != actual {actual} "
                    f"— a content change would be required, refusing (hashes are receipts)"
                )
            plan.moves.append(Move(event=event, src=legacy_fs, dst=pack_fs, sha=sha))
            continue
        searched = pack_fs if legacy_fs is None else f"{legacy_fs} nor {pack_fs}"
        raise MigrationAbort(
            f"file for manifest entry {canonical_data} not found (looked at {searched})"
        )

    # Per-event pack manifests: authoritative post-migration receipt for the pack.
    per_event: dict[str, dict[str, str]] = {}
    for canonical_data, sha in file_hash.items():
        per_event.setdefault(_event_of_canonical(canonical_data), {})[canonical_data] = sha
    for event, files in per_event.items():
        manifest_path = root / EVENTS_DIRNAME / event / "MANIFEST.sha256"
        lines = [f"{files[p]}  {p}" for p in sorted(files)]
        plan.per_event_manifests[manifest_path] = "\n".join(lines) + "\n"

    # Curated manifests: rewrite paths in place, hashes untouched, kept top-level.
    for manifest in curated:
        new_lines: list[str] = []
        for digest, repo_rel in parse_manifest(manifest):
            rel = _data_relpath(repo_rel)
            canonical = f"data/{rel}" if is_pack_relpath(rel) else f"data/{event_pack_relpath(rel)}"
            new_lines.append(f"{digest}  {canonical}")
        plan.curated_rewrites[manifest] = "\n".join(sorted(new_lines)) + "\n"

    # Primary top-level manifests are superseded by the per-event manifests.
    plan.primary_removals = list(primaries)

    plan.unmapped = _find_unmapped(plan, manifests)
    return plan


def _find_unmapped(plan: Plan, manifests: list[Path]) -> list[Path]:
    """Files physically under root that no manifest locks (left in place)."""
    accounted: set[Path] = set(m.resolve() for m in manifests)
    accounted |= {mv.src.resolve() for mv in plan.moves}
    accounted |= {mv.dst.resolve() for mv in plan.moves}
    accounted |= {ip.path.resolve() for ip in plan.in_place}
    accounted |= {p.resolve() for p in plan.per_event_manifests}
    unmapped: list[Path] = []
    for path in sorted(plan.root.rglob("*")):
        if path.is_dir() or path.is_symlink():
            continue
        if path.resolve() not in accounted:
            unmapped.append(path)
    return unmapped


def _rel(root: Path, path: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def print_plan(plan: Plan, *, apply: bool) -> None:
    root = plan.root
    mode = "APPLY" if apply else "DRY-RUN (no changes; pass --apply to execute)"
    print(f"== migrate_data_events :: {mode} ==")
    print(f"root: {root}")
    print()

    print(f"MOVES ({len(plan.moves)} file(s) -> event packs, sha256 verified):")
    for mv in plan.moves:
        print(f"  [{mv.event}] {_rel(root, mv.src)}  ->  {_rel(root, mv.dst)}")
    if not plan.moves:
        print("  (none)")
    print()

    if plan.in_place:
        print(f"ALREADY MIGRATED ({len(plan.in_place)} file(s) verified in place):")
        for ip in plan.in_place:
            print(f"  [{ip.event}] {_rel(root, ip.path)}")
        print()

    print(f"PER-EVENT MANIFESTS ({len(plan.per_event_manifests)}):")
    for path, content in sorted(plan.per_event_manifests.items()):
        print(f"  write {_rel(root, path)}  ({len(content.splitlines())} entries)")
    print()

    if plan.curated_rewrites:
        print(f"CURATED MANIFESTS remapped in place ({len(plan.curated_rewrites)}):")
        for path in sorted(plan.curated_rewrites):
            print(f"  rewrite {_rel(root, path)}")
        print()

    if plan.primary_removals:
        print(f"SUPERSEDED MANIFESTS removed ({len(plan.primary_removals)}):")
        for path in sorted(plan.primary_removals):
            print(f"  remove {_rel(root, path)}  (replaced by its per-event pack manifest)")
        print()

    print(f"UNMAPPED ({len(plan.unmapped)} file(s) in no manifest — LEFT IN PLACE):")
    for path in plan.unmapped[:20]:
        print(f"  keep {_rel(root, path)}")
    if len(plan.unmapped) > 20:
        print(f"  ... and {len(plan.unmapped) - 20} more")
    print()


def apply_plan(plan: Plan) -> None:
    # Verify-all-then-move: every source hash was already checked in build_plan.
    for mv in plan.moves:
        mv.dst.parent.mkdir(parents=True, exist_ok=True)
        if mv.dst.exists():  # pragma: no cover - build_plan forbids this state
            raise MigrationAbort(f"destination already exists, refusing to overwrite: {mv.dst}")
        mv.src.replace(mv.dst)
        actual = sha256_file(mv.dst)
        if actual != mv.sha:  # pragma: no cover - would mean an fs-level corruption
            raise MigrationAbort(
                f"post-move hash mismatch at {mv.dst}: expected {mv.sha}, got {actual}"
            )
    for path, content in plan.per_event_manifests.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    for path, content in plan.curated_rewrites.items():
        path.write_text(content, encoding="utf-8")
    for path in plan.primary_removals:
        if path.exists():
            path.unlink()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "data",
        help="the data root to migrate (defaults to the repo's data/ dir)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="execute the plan (default is a dry run that changes nothing)",
    )
    args = parser.parse_args(argv)

    if not args.root.exists():
        print(f"ABORT: data root does not exist: {args.root}", file=sys.stderr)
        return 2

    try:
        plan = build_plan(args.root)
    except MigrationAbort as exc:
        print(f"ABORT: {exc}", file=sys.stderr)
        return 1

    print_plan(plan, apply=args.apply)

    if not args.apply:
        if plan.moves:
            print("Dry run only. Re-run with --apply to execute the plan above.")
        else:
            print("Nothing to migrate: every manifest-locked file is already in its event pack.")
        return 0

    try:
        apply_plan(plan)
    except MigrationAbort as exc:
        print(f"ABORT during apply: {exc}", file=sys.stderr)
        return 1
    print(f"Applied: moved {len(plan.moves)} file(s); wrote {len(plan.per_event_manifests)} "
          f"per-event manifest(s); removed {len(plan.primary_removals)} superseded manifest(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
