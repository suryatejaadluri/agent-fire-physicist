"""
NAIP crop loader for the zero-shot vulnerability vision pass.

Loads a single pre-fire NAIP 1m RGB crop for one building, base64-encodes it,
and builds an Anthropic vision content block. Stdlib only — no new
dependencies, no image libraries, no network calls. The crops are produced
offline by data/external/naip/crop_naip_2018_150.py and live on disk as
JPEGs named ``{building_id}_{size_m}m_pre.jpg``.

Two crop sizes exist per building: a 50m and a 100m window. The 100m crop is
the default for vulnerability extraction (more context around the structure).

This module deliberately knows nothing about fire/perimeter/weather/outcome —
it only locates, reads, and packages a pre-fire aerial image.
"""

import base64
from pathlib import Path

# Default crop directory, relative to the repo root (parent of src/).
# Mirrors crop_naip_2018_150.py output layout: data/external/naip/crops_2018_150.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_CROP_DIR = _PROJECT_ROOT / "data" / "external" / "naip" / "crops_2018_150"

# Supported crop window sizes in meters. 100m is the default (more context).
SUPPORTED_SIZES_M = (50, 100)
DEFAULT_SIZE_M = 100

# JPEG magic bytes. NAIP crops are written as quality-92 JPEGs.
_JPEG_MAGIC = b"\xff\xd8\xff"
# media type reported in the Anthropic image block.
_MEDIA_TYPE = "image/jpeg"


def _normalize_size(size_m=None) -> int:
    """Return a supported crop size, defaulting to DEFAULT_SIZE_M.

    Raises ValueError for an unsupported size so callers fail loudly rather
    than silently building a path that can never exist.
    """
    if size_m is None:
        return DEFAULT_SIZE_M
    try:
        size_int = int(size_m)
    except (TypeError, ValueError):
        raise ValueError(f"size_m must be an integer, got {size_m!r}")
    if size_int not in SUPPORTED_SIZES_M:
        raise ValueError(
            f"unsupported size_m {size_int}; supported: {list(SUPPORTED_SIZES_M)}"
        )
    return size_int


def crop_filename(building_id: str, size_m=None) -> str:
    """Build the crop filename for a building/size, e.g. 'B001_100m_pre.jpg'."""
    if not building_id:
        raise ValueError("building_id is required")
    size_int = _normalize_size(size_m)
    return f"{building_id}_{size_int}m_pre.jpg"


def crop_path(building_id: str, size_m=None, crop_dir=None) -> Path:
    """Build the absolute path to a building's NAIP crop.

    Does not check existence — use load_naip_crop / image_exists for that.
    """
    base = Path(crop_dir) if crop_dir is not None else DEFAULT_CROP_DIR
    return base / crop_filename(building_id, size_m)


def image_exists(building_id: str, size_m=None, crop_dir=None) -> bool:
    """True if a readable crop file exists for this building/size."""
    p = crop_path(building_id, size_m, crop_dir)
    return p.is_file()


def load_naip_crop(building_id: str, size_m=None, crop_dir=None) -> dict:
    """Load and base64-encode one NAIP crop.

    Returns a dict describing the load. On success::

        {
            "ok": True,
            "building_id": ...,
            "size_m": 100,
            "path": "/abs/path/B001_100m_pre.jpg",
            "media_type": "image/jpeg",
            "data": "<base64 string>",
            "size_bytes": 12345,
        }

    On a missing or invalid (non-JPEG / empty) file, returns ``ok=False`` with
    an ``error`` string and no ``data`` key — callers get clean handling
    instead of an exception. ValueError is still raised for a bad/unsupported
    ``size_m`` or empty ``building_id`` (programming errors, not data gaps).
    """
    size_int = _normalize_size(size_m)
    path = crop_path(building_id, size_int, crop_dir)

    base = {
        "ok": False,
        "building_id": building_id,
        "size_m": size_int,
        "path": str(path),
        "media_type": _MEDIA_TYPE,
    }

    if not path.is_file():
        return {**base, "error": f"crop not found: {path}"}

    try:
        raw = path.read_bytes()
    except OSError as e:
        return {**base, "error": f"could not read crop {path}: {e}"}

    if not raw:
        return {**base, "error": f"crop is empty: {path}"}

    if not raw.startswith(_JPEG_MAGIC):
        return {**base, "error": f"crop is not a valid JPEG: {path}"}

    encoded = base64.standard_b64encode(raw).decode("ascii")
    return {
        **base,
        "ok": True,
        "data": encoded,
        "size_bytes": len(raw),
    }


def build_image_block(building_id: str, size_m=None, crop_dir=None):
    """Build an Anthropic vision content block for one NAIP crop.

    Returns a dict shaped for the Anthropic Messages API content list::

        {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/jpeg",
                "data": "<base64>",
            },
        }

    Returns ``None`` when the crop is missing or invalid, so an orchestrator
    can skip the vision pass cleanly rather than sending a broken block.
    """
    loaded = load_naip_crop(building_id, size_m, crop_dir)
    if not loaded.get("ok"):
        return None
    return {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": loaded["media_type"],
            "data": loaded["data"],
        },
    }
