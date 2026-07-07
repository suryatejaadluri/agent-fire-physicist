from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "scripts" / "backup_data.sh"

pytestmark = pytest.mark.skipif(
    shutil.which("rsync") is None or shutil.which("shasum") is None,
    reason="backup_data.sh requires rsync and shasum",
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_source(root: Path, files: dict[str, bytes]) -> Path:
    src = root / "src"
    (src / "data").mkdir(parents=True)
    for rel, content in files.items():
        target = src / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    return src


def _write_manifest(
    src: Path,
    entries: dict[str, str],
    *,
    manifest_rel: str = "data/MANIFEST.sha256",
) -> None:
    lines = [f"{digest}  {rel}" for rel, digest in entries.items()]
    manifest = src / manifest_rel
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _run(src: Path, dest: Path) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ, BACKUP_SOURCE=str(src), BACKUP_DEST=str(dest))
    return subprocess.run(
        ["sh", str(SCRIPT)],
        env=env,
        capture_output=True,
        text=True,
    )


def _snapshot_dir(dest: Path) -> Path:
    snaps = [p for p in dest.iterdir() if p.is_dir()]
    assert len(snaps) == 1, f"expected exactly one snapshot, found {snaps}"
    return snaps[0]


def test_backup_regular_files_ok(tmp_path: Path) -> None:
    src = _make_source(tmp_path, {"data/a.bin": b"alpha", "data/sub/b.bin": b"beta"})
    _write_manifest(
        src,
        {
            "data/a.bin": _sha256(src / "data/a.bin"),
            "data/sub/b.bin": _sha256(src / "data/sub/b.bin"),
        },
    )
    result = _run(src, tmp_path / "dest")
    assert result.returncode == 0, result.stdout + result.stderr

    snap = _snapshot_dir(tmp_path / "dest")
    copied = snap / "data" / "a.bin"
    assert copied.is_file()
    assert not copied.is_symlink()
    assert copied.read_bytes() == b"alpha"


def test_backup_events_layout_pack_manifest(tmp_path: Path) -> None:
    """The migrated tree's camp2018 pack manifest must drive the verify loop."""
    src = _make_source(
        tmp_path, {"data/events/camp2018/a.bin": b"alpha", "data/events/la2025/c.bin": b"gamma"}
    )
    _write_manifest(
        src,
        {"data/events/camp2018/a.bin": _sha256(src / "data/events/camp2018/a.bin")},
        manifest_rel="data/events/camp2018/MANIFEST.sha256",
    )
    result = _run(src, tmp_path / "dest")
    assert result.returncode == 0, result.stdout + result.stderr

    snap = _snapshot_dir(tmp_path / "dest")
    copied = snap / "data" / "events" / "camp2018" / "a.bin"
    assert copied.is_file()
    assert copied.read_bytes() == b"alpha"


def test_backup_verifies_pack_manifest_against_legacy_tree(tmp_path: Path) -> None:
    """Dual layout, direction 1: pack-form manifest entries on a legacy flat
    tree must verify through the legacy-fallback mapping (src/data_paths.py
    semantics: camp2018 owns the flat tree)."""
    src = _make_source(tmp_path, {"data/a.bin": b"alpha", "data/sub/b.bin": b"beta"})
    _write_manifest(
        src,
        {
            "data/events/camp2018/a.bin": _sha256(src / "data/a.bin"),
            "data/events/camp2018/sub/b.bin": _sha256(src / "data/sub/b.bin"),
        },
        manifest_rel="data/events/camp2018/MANIFEST.sha256",
    )
    result = _run(src, tmp_path / "dest")
    assert result.returncode == 0, result.stdout + result.stderr


def test_backup_verifies_legacy_manifest_against_pack_tree(tmp_path: Path) -> None:
    """Dual layout, direction 2: legacy-form manifest entries on a migrated
    tree must verify at the event-pack location."""
    src = _make_source(
        tmp_path,
        {
            "data/events/camp2018/a.bin": b"alpha",
            "data/events/la2025/eaton/c.bin": b"gamma",
        },
    )
    _write_manifest(
        src,
        {
            "data/a.bin": _sha256(src / "data/events/camp2018/a.bin"),
            "data/external/la2025/eaton/c.bin": _sha256(src / "data/events/la2025/eaton/c.bin"),
        },
    )
    result = _run(src, tmp_path / "dest")
    assert result.returncode == 0, result.stdout + result.stderr


def test_backup_fallback_still_fails_on_wrong_bytes(tmp_path: Path) -> None:
    """The fallback maps paths, never weakens hashing: wrong bytes at the
    alternate location must still fail the verify loop."""
    src = _make_source(tmp_path, {"data/a.bin": b"tampered"})
    _write_manifest(
        src,
        {"data/events/camp2018/a.bin": hashlib.sha256(b"alpha").hexdigest()},
        manifest_rel="data/events/camp2018/MANIFEST.sha256",
    )
    result = _run(src, tmp_path / "dest")
    assert result.returncode != 0
    assert "hash mismatch" in result.stderr


def test_backup_missing_in_both_layouts_fails(tmp_path: Path) -> None:
    src = _make_source(tmp_path, {"data/a.bin": b"alpha"})
    _write_manifest(
        src,
        {
            "data/a.bin": _sha256(src / "data/a.bin"),
            "data/events/camp2018/ghost.bin": "0" * 64,
        },
        manifest_rel="data/events/camp2018/MANIFEST.sha256",
    )
    result = _run(src, tmp_path / "dest")
    assert result.returncode != 0
    assert "not a regular file" in result.stderr


def test_backup_rsync_failure_is_loud(tmp_path: Path) -> None:
    """macOS openrsync exits 23 silently on a dangling symlink; the script must
    name the failure and the offending links instead of dying mutely."""
    src = _make_source(tmp_path, {"data/a.bin": b"alpha"})
    os.symlink("/nonexistent/ghost-target", src / "data" / "ghost.bin")
    _write_manifest(src, {"data/a.bin": _sha256(src / "data/a.bin")})

    result = _run(src, tmp_path / "dest")
    assert result.returncode != 0
    assert "backup rsync failed" in result.stderr
    assert "ghost.bin" in result.stderr


def test_backup_dereferences_symlinked_source(tmp_path: Path) -> None:
    """A symlinked source file must land in the snapshot as real dereferenced bytes.

    Under a bare ``rsync -a`` the snapshot entry would be a symlink and the verify
    step would hash through it, protecting zero stored bytes. ``rsync -aL`` stores
    the real bytes; the snapshot entry is a regular, non-symlink file.
    """
    payload = b"payload-bytes-that-must-be-stored"
    src = _make_source(tmp_path, {"data/real.bin": payload})
    os.symlink("real.bin", src / "data" / "link.bin")

    _write_manifest(
        src,
        {
            "data/real.bin": hashlib.sha256(payload).hexdigest(),
            "data/link.bin": hashlib.sha256(payload).hexdigest(),
        },
    )
    result = _run(src, tmp_path / "dest")
    assert result.returncode == 0, result.stdout + result.stderr

    snap = _snapshot_dir(tmp_path / "dest")
    stored = snap / "data" / "link.bin"
    assert stored.is_file()
    assert not stored.is_symlink(), "snapshot kept a symlink instead of dereferencing"
    assert stored.read_bytes() == payload


def test_backup_fails_on_broken_symlink(tmp_path: Path) -> None:
    """A dangling symlink in the source data tree must fail the backup, not pass silently."""
    src = _make_source(tmp_path, {"data/a.bin": b"alpha"})
    os.symlink("/nonexistent/ghost-target", src / "data" / "ghost.bin")
    _write_manifest(src, {"data/a.bin": _sha256(src / "data/a.bin")})

    result = _run(src, tmp_path / "dest")
    assert result.returncode != 0, "backup should fail on a broken/dangling symlink"


def test_backup_script_uses_dereference_and_regular_file_assertion() -> None:
    text = SCRIPT.read_text(encoding="utf-8")
    assert "rsync -aL" in text, "backup must dereference symlinks with rsync -aL"
    assert "rsync -a " not in text, "backup must not use a bare non-dereferencing rsync -a"
    assert '[ -L "$copied" ]' in text, "backup must assert snapshot entries are not symlinks"
