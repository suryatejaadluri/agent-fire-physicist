#!/usr/bin/env python3
"""Quarantined archived VIIRS perimeter constructor.

This script was salvaged from `archive/main-20260702:scripts/construct_viirs_perimeters.py`,
but it depends on old `src/tools/gis_tools.py` and `src/tools/advanced_gis_tools.py` modules that
are not present in the clean R2 data layer. Port it when the R3 physics/tool layer restores those
APIs; until then, keeping it runnable-looking would create a false acquisition surface.
"""

from __future__ import annotations


def main() -> int:
    raise SystemExit(
        "construct_viirs_perimeters.py is quarantined until the R3 physics/tool layer ports "
        "the old gis_tools and advanced_gis_tools dependencies."
    )


if __name__ == "__main__":
    raise SystemExit(main())
