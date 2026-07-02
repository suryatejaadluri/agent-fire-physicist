#!/usr/bin/env python3
"""Download OpenStreetMap road data for the Camp Fire area via Overpass."""

from __future__ import annotations

import time
import urllib.parse
import urllib.request
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = REPO_ROOT / "data" / "external" / "osm"
OUTPUT_PATH = OUTPUT_DIR / "camp_fire.osm"
SERVERS = [
    "https://overpass-api.de/api/interpreter",
    "https://z.overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
QUERY = """
[out:xml][timeout:120];
(
  way["highway"](39.62,-121.85,39.83,-121.38);
  >;
);
out body;
"""


def download_overpass(query: str) -> bytes:
    data = urllib.parse.urlencode({"data": query}).encode()
    errors: list[str] = []
    for server in SERVERS:
        try:
            request = urllib.request.Request(server, data=data)
            with urllib.request.urlopen(request, timeout=180) as response:
                return response.read()
        except Exception as exc:  # pragma: no cover - network fallback
            errors.append(f"{server}: {exc}")
            time.sleep(2)
    raise RuntimeError("All Overpass downloads failed: " + "; ".join(errors))


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if OUTPUT_PATH.exists():
        print(f"already exists: {OUTPUT_PATH}")
        return 0

    payload = download_overpass(QUERY)
    OUTPUT_PATH.write_bytes(payload)
    print(f"saved {len(payload)} bytes to {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
