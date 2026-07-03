#!/usr/bin/env python3
"""Inert quarantine stub for the archived VIIRS perimeter constructor."""

from __future__ import annotations

import argparse


MESSAGE = (
    "construct_viirs_perimeters.py is quarantined. The archived implementation imports old "
    "gis_tools and advanced_gis_tools modules and writes manifest-tracked processed outputs. "
    "It may only be ported after the R3 physics/tool layer restores those dependencies."
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--i-know-this-is-quarantined",
        action="store_true",
        help="Acknowledge that this script is quarantined. It still does not run archived writes.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.i_know_this_is_quarantined:
        print(MESSAGE)
        return 1
    print(MESSAGE)
    print("No archived imports or writes were executed.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
