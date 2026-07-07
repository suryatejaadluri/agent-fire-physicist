"""Event-pack path resolution — the single source of truth for where locked
per-event data lives.

ADR-001 decision 2: "Data becomes event packs: ``data/events/<event>/`` with a
per-event ``MANIFEST.sha256`` (la2025 is already the template; camp2018 migrates
mechanically). Data is indexed by event, never by hypothesis."

This module owns the one mapping between a legacy data-relative path and its
event pack. Both the migration script (``scripts/migrate_data_events.py``) and
every runtime data-consumer import that mapping from here, so they agree by
construction and can never drift.

Resolution is event-pack-first with a legacy fallback: code keeps working before
the migration is applied (legacy flat layout) and after it is applied on the
canonical gate machine (event-pack layout). In the legacy layout the pack path
does not exist on disk, so resolution is byte-for-byte identical to the pre-M2
paths — there is no behaviour change until the data is actually migrated.
"""

from __future__ import annotations

import os
from pathlib import Path

from src.config import PROJECT_ROOT

# Directory (under the data root) that holds the event packs.
EVENTS_DIRNAME = "events"

# Ordered ``(event, legacy_prefix)`` rules; first match wins. Prefixes are
# relative to the data/ directory (no leading "data/"). la2025 already ships as a
# self-contained subtree under ``external/la2025/`` (ADR-001: "la2025 is already
# the template"); everything else in the legacy tree is Camp Fire 2018 data. The
# empty-prefix camp2018 rule is the catch-all and MUST stay last.
EVENT_PACK_RULES: tuple[tuple[str, str], ...] = (
    ("la2025", "external/la2025/"),
    ("camp2018", ""),
)

# The events, in declaration order, for callers that need to enumerate packs.
EVENTS: tuple[str, ...] = tuple(event for event, _ in EVENT_PACK_RULES)

# Pre-migration (legacy flat layout) top-level primary manifest per event. After
# the M2 migration each event's authoritative manifest is
# ``events/<event>/MANIFEST.sha256``; before it, these files at the data root
# played that role. ``resolve_manifest_path`` falls back to them so manifest
# consumers keep working on an unmigrated tree.
LEGACY_PRIMARY_MANIFESTS: dict[str, str] = {
    "camp2018": "MANIFEST.sha256",
    "la2025": "MANIFEST-la2025.sha256",
}


def _normalize(data_relpath: str | os.PathLike[str]) -> str:
    """Return a clean data-relative posix path, tolerating a leading ``data/``.

    Callers pass a path relative to the data/ directory (e.g.
    ``"external/landfire/fbfm40.tif"``). A leading ``data/`` is tolerated so that
    manifest-style strings (``"data/external/..."``) also work.
    """
    rel = Path(data_relpath).as_posix().lstrip("/")
    if rel == "data" or rel.startswith("data/"):
        rel = rel[len("data") :].lstrip("/")
    return rel


def classify_event(data_relpath: str | os.PathLike[str]) -> tuple[str, str]:
    """Map a legacy data-relative path to ``(event, pack_relpath)``.

    ``pack_relpath`` is the remainder that lives under ``data/events/<event>/``.
    Example: ``external/la2025/eaton/x.tif`` -> ``("la2025", "eaton/x.tif")``;
    ``processed/camp_fire_final.geojson`` ->
    ``("camp2018", "processed/camp_fire_final.geojson")``.
    """
    rel = _normalize(data_relpath)
    for event, prefix in EVENT_PACK_RULES:
        if rel.startswith(prefix):
            return event, rel[len(prefix) :]
    # Unreachable: the camp2018 rule has an empty prefix and matches everything.
    raise ValueError(f"no event rule matched {data_relpath!r}")


def is_pack_relpath(data_relpath: str | os.PathLike[str]) -> bool:
    """True if the path is already inside an event pack (``events/<event>/...``)."""
    rel = _normalize(data_relpath)
    return rel == EVENTS_DIRNAME or rel.startswith(f"{EVENTS_DIRNAME}/")


def event_pack_relpath(data_relpath: str | os.PathLike[str]) -> str:
    """The data-relative path of a file once it lives inside its event pack."""
    event, pack_rel = classify_event(data_relpath)
    return f"{EVENTS_DIRNAME}/{event}/{pack_rel}"


def legacy_relpath(data_relpath: str | os.PathLike[str]) -> str:
    """Inverse of ``event_pack_relpath``: ``events/<event>/<rest>`` -> legacy flat path.

    Paths that are not inside a known event pack come back unchanged (the
    resolver never guesses), so this is safe to apply to any manifest entry when
    comparing against legacy-form path sets.
    """
    rel = _normalize(data_relpath)
    parts = rel.split("/", 2)
    if len(parts) < 3 or parts[0] != EVENTS_DIRNAME:
        return rel
    _, event, rest = parts
    prefix = dict(EVENT_PACK_RULES).get(event)
    if prefix is None:
        return rel
    return prefix + rest


def data_dir(override: str | os.PathLike[str] | None = None) -> Path:
    """The active data root.

    Mirrors ``src.config.DATA_DIR``'s env contract but is evaluated per call, so a
    runtime ``os.environ["DATA_DIR"]`` override (e.g. set by
    ``scripts/analyze_intermediate_damage.py``) is always honoured.
    """
    if override is not None:
        return Path(override)
    return PROJECT_ROOT / os.getenv("DATA_DIR", "data")


def resolve_data_path(
    data_relpath: str | os.PathLike[str],
    *,
    root: str | os.PathLike[str] | None = None,
) -> Path:
    """Resolve a locked data file, event-pack-first with a legacy fallback.

    Returns the event-pack path (``data/events/<event>/...``) when it exists on
    disk, else the legacy flat path (``data/...``). Pass a path relative to the
    data/ directory, e.g. ``resolve_data_path("external/landfire/fbfm40.tif")``.
    """
    base = data_dir(root)
    rel = _normalize(data_relpath)
    if is_pack_relpath(rel):
        # Already an event-pack path: prefer it, but fall back to the legacy
        # location so pack-form manifest entries also resolve on a tree that
        # has not been migrated yet (the mirror image of the branch below).
        pack_path = base / rel
        if pack_path.exists():
            return pack_path
        legacy_path = base / legacy_relpath(rel)
        if legacy_path.exists():
            return legacy_path
        return pack_path
    pack_path = base / event_pack_relpath(rel)
    if pack_path.exists():
        return pack_path
    return base / rel


def resolve_manifest_path(
    event: str,
    *,
    root: str | os.PathLike[str] | None = None,
) -> Path:
    """Resolve an event's locked data manifest, event-pack-first with legacy fallback.

    Returns ``<data>/events/<event>/MANIFEST.sha256`` when it exists on disk,
    else the event's legacy top-level manifest (``MANIFEST.sha256`` for
    camp2018, ``MANIFEST-la2025.sha256`` for la2025). The pack path is returned
    for a fully absent event so callers get the canonical location in errors.
    """
    base = data_dir(root)
    pack = base / EVENTS_DIRNAME / event / "MANIFEST.sha256"
    if pack.exists():
        return pack
    legacy_name = LEGACY_PRIMARY_MANIFESTS.get(event)
    if legacy_name is not None:
        legacy = base / legacy_name
        if legacy.exists():
            return legacy
    return pack
