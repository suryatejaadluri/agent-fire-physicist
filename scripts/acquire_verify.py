#!/usr/bin/env python3
"""Verify the locked data manifest for the clean rebuild data layer."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = PROJECT_ROOT / "data" / "MANIFEST.sha256"


@dataclass(frozen=True)
class ManifestEntry:
    sha256: str
    path: str

    @property
    def absolute_path(self) -> Path:
        return PROJECT_ROOT / self.path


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


def verify_entries(entries: list[ManifestEntry], *, quick: bool) -> dict[str, object]:
    checked: list[dict[str, object]] = []
    missing: list[str] = []
    empty: list[str] = []
    mismatched: list[dict[str, str]] = []

    for entry in entries:
        path = entry.absolute_path
        if not path.exists():
            missing.append(entry.path)
            continue
        if not path.is_file():
            mismatched.append(
                {"path": entry.path, "expected": entry.sha256, "actual": "not-a-file"}
            )
            continue

        size = path.stat().st_size
        if size <= 0:
            empty.append(entry.path)

        actual = None
        if not quick:
            actual = sha256_file(path)
            if actual != entry.sha256:
                mismatched.append(
                    {"path": entry.path, "expected": entry.sha256, "actual": actual}
                )

        checked.append(
            {
                "path": entry.path,
                "bytes": size,
                "sha256": actual if actual is not None else entry.sha256,
            }
        )

    passed = not missing and not empty and not mismatched
    return {
        "mode": "quick" if quick else "full",
        "manifest_entries": len(entries),
        "checked": len(checked),
        "missing": missing,
        "empty": empty,
        "mismatched": mismatched,
        "passed": passed,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest",
        type=Path,
        default=DEFAULT_MANIFEST,
        help="Path to the sha256 manifest. Defaults to data/MANIFEST.sha256.",
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Check existence and non-empty file sizes only; skip sha256 hashing.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit only the machine-readable JSON report.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    manifest_path = args.manifest if args.manifest.is_absolute() else PROJECT_ROOT / args.manifest

    try:
        entries = parse_manifest(manifest_path)
        report = {
            "manifest": str(manifest_path.relative_to(PROJECT_ROOT)),
            **verify_entries(entries, quick=args.quick),
        }
    except Exception as exc:
        report = {
            "manifest": str(args.manifest),
            "mode": "quick" if args.quick else "full",
            "manifest_entries": 0,
            "checked": 0,
            "missing": [],
            "empty": [],
            "mismatched": [{"path": str(args.manifest), "expected": "parseable", "actual": str(exc)}],
            "passed": False,
        }

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        status = "PASS" if report["passed"] else "FAIL"
        print(f"data manifest verification: {status} ({report['mode']})")
        print(f"manifest: {report['manifest']}")
        print(f"entries: {report['manifest_entries']}; checked: {report['checked']}")
        if report["missing"]:
            print(f"missing: {len(report['missing'])}")
        if report["empty"]:
            print(f"empty: {len(report['empty'])}")
        if report["mismatched"]:
            print(f"mismatched: {len(report['mismatched'])}")
        print(json.dumps(report, indent=2))

    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
