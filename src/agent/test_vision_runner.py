"""Offline unit tests for vision_runner (no live model calls)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from src.agent import vision_runner as vr
from src.agent.schemas import VISION_FEATURE_GROUPS


def test_strip_fences():
    assert vr._strip_fences('```json\n{"a":1}\n```') == '{"a":1}'
    assert vr._strip_fences('{"a":1}') == '{"a":1}'


def test_parse_extraction():
    assert vr._parse_extraction('{"a": 1}') == {"a": 1}
    assert vr._parse_extraction('not json') is None
    assert vr._parse_extraction(None) is None
    assert vr._parse_extraction('[1,2]') is None  # not a dict


def test_fallback_shape():
    fb = vr._fallback_extraction("x")
    for g in VISION_FEATURE_GROUPS:
        assert g in fb
    assert fb["confidence"] == "low"
    assert fb["limitations"]


def test_crop_not_found():
    rec = vr.run_vision_on_building("NO_SUCH_BLDG_ZZZ")
    assert rec["ok"] is False
    assert "crop not found" in rec["errors"][0]


def test_invalid_then_fallback():
    orig_call, orig_exists = vr._call_vision, vr.image_exists
    vr._call_vision = lambda *a, **k: "not json at all"
    vr.image_exists = lambda *a, **k: True
    try:
        rec = vr.run_vision_on_building("B001")
        assert rec["ok"] is False
        assert rec["extraction"]["confidence"] == "low"
    finally:
        vr._call_vision, vr.image_exists = orig_call, orig_exists


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items())
           if k.startswith("test_") and callable(v)]
    for fn in fns:
        fn()
        print(f"  PASS {fn.__name__}")
    print(f"{len(fns)}/{len(fns)} unit tests passed")
