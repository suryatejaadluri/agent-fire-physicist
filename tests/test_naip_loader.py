"""
Tests for the NAIP crop loader (src/agent/naip_loader.py).

Data-independent: data-bearing cases write a minimal fake JPEG (magic bytes)
into a tmp crop dir, so the suite runs without the ~1.1G data tree. Covers
path building, successful base64 load, image-block shape, missing/invalid
file handling, and the public tool registration (asserting size_m is absent
from the get_naip_image schema).
"""

import base64

import pytest

from src.agent import naip_loader as nl
from src.agent.schemas import TOOL_DEFINITIONS


# Smallest stand-in for a JPEG: the magic bytes plus a little payload.
_FAKE_JPEG = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00fake-bytes\xff\xd9"


def _write_crop(crop_dir, building_id, size_m):
    """Write a fake JPEG crop into crop_dir and return its Path."""
    p = crop_dir / f"{building_id}_{size_m}m_pre.jpg"
    p.write_bytes(_FAKE_JPEG)
    return p


# -----------------------------------------------------------------------
# Path building
# -----------------------------------------------------------------------

class TestPathBuilding:
    def test_crop_filename_default_size(self):
        assert nl.crop_filename("B001") == "B001_100m_pre.jpg"

    def test_crop_filename_explicit_50m(self):
        assert nl.crop_filename("B042", 50) == "B042_50m_pre.jpg"

    def test_crop_filename_explicit_100m(self):
        assert nl.crop_filename("B042", 100) == "B042_100m_pre.jpg"

    def test_crop_path_uses_custom_dir(self, tmp_path):
        p = nl.crop_path("B001", 100, crop_dir=tmp_path)
        assert p == tmp_path / "B001_100m_pre.jpg"

    def test_crop_path_default_dir_layout(self):
        p = nl.crop_path("B001")
        assert p.parent == nl.DEFAULT_CROP_DIR
        assert str(p).endswith("crops_2018_150/B001_100m_pre.jpg")

    def test_default_size_is_100(self):
        assert nl.DEFAULT_SIZE_M == 100

    def test_supported_sizes(self):
        assert set(nl.SUPPORTED_SIZES_M) == {50, 100}

    def test_unsupported_size_raises(self):
        with pytest.raises(ValueError):
            nl.crop_filename("B001", 75)

    def test_empty_building_id_raises(self):
        with pytest.raises(ValueError):
            nl.crop_filename("")


# -----------------------------------------------------------------------
# Successful load (data present)
# -----------------------------------------------------------------------

class TestSuccessfulLoad:
    def test_load_returns_ok_and_base64(self, tmp_path):
        _write_crop(tmp_path, "B001", 100)
        loaded = nl.load_naip_crop("B001", 100, crop_dir=tmp_path)
        assert loaded["ok"] is True
        assert loaded["building_id"] == "B001"
        assert loaded["size_m"] == 100
        assert loaded["media_type"] == "image/jpeg"
        assert loaded["size_bytes"] == len(_FAKE_JPEG)
        # Round-trips back to the original bytes (with JPEG magic).
        decoded = base64.standard_b64decode(loaded["data"])
        assert decoded == _FAKE_JPEG
        assert decoded.startswith(b"\xff\xd8\xff")

    def test_load_default_size_picks_100m(self, tmp_path):
        _write_crop(tmp_path, "B001", 100)
        loaded = nl.load_naip_crop("B001", crop_dir=tmp_path)
        assert loaded["ok"] is True
        assert loaded["size_m"] == 100

    def test_load_50m_window(self, tmp_path):
        _write_crop(tmp_path, "B007", 50)
        loaded = nl.load_naip_crop("B007", 50, crop_dir=tmp_path)
        assert loaded["ok"] is True
        assert loaded["size_m"] == 50

    def test_image_exists(self, tmp_path):
        _write_crop(tmp_path, "B001", 100)
        assert nl.image_exists("B001", 100, crop_dir=tmp_path) is True
        assert nl.image_exists("B999", 100, crop_dir=tmp_path) is False


# -----------------------------------------------------------------------
# Image block shape
# -----------------------------------------------------------------------

class TestImageBlock:
    def test_block_shape(self, tmp_path):
        _write_crop(tmp_path, "B001", 100)
        block = nl.build_image_block("B001", 100, crop_dir=tmp_path)
        assert block is not None
        assert block["type"] == "image"
        source = block["source"]
        assert source["type"] == "base64"
        assert source["media_type"] == "image/jpeg"
        assert base64.standard_b64decode(source["data"]) == _FAKE_JPEG

    def test_block_none_when_missing(self, tmp_path):
        block = nl.build_image_block("B404", 100, crop_dir=tmp_path)
        assert block is None


# -----------------------------------------------------------------------
# Missing / invalid file handling
# -----------------------------------------------------------------------

class TestMissingAndInvalid:
    def test_missing_file_returns_not_ok(self, tmp_path):
        loaded = nl.load_naip_crop("B404", 100, crop_dir=tmp_path)
        assert loaded["ok"] is False
        assert "error" in loaded
        assert "data" not in loaded
        assert loaded["building_id"] == "B404"
        assert loaded["size_m"] == 100

    def test_empty_file_returns_not_ok(self, tmp_path):
        (tmp_path / "B005_100m_pre.jpg").write_bytes(b"")
        loaded = nl.load_naip_crop("B005", 100, crop_dir=tmp_path)
        assert loaded["ok"] is False
        assert "empty" in loaded["error"].lower()
        assert "data" not in loaded

    def test_non_jpeg_returns_not_ok(self, tmp_path):
        (tmp_path / "B006_100m_pre.jpg").write_bytes(b"not a jpeg at all")
        loaded = nl.load_naip_crop("B006", 100, crop_dir=tmp_path)
        assert loaded["ok"] is False
        assert "jpeg" in loaded["error"].lower()
        assert "data" not in loaded

    def test_bad_size_still_raises(self, tmp_path):
        with pytest.raises(ValueError):
            nl.load_naip_crop("B001", 75, crop_dir=tmp_path)


# -----------------------------------------------------------------------
# Tool registration — public schema must not expose size_m
# -----------------------------------------------------------------------

class TestRegistration:
    def _get_naip_tool(self):
        tools = [t for t in TOOL_DEFINITIONS if t["name"] == "get_naip_image"]
        assert len(tools) == 1, "get_naip_image should be registered exactly once"
        return tools[0]

    def test_get_naip_image_registered(self):
        tool = self._get_naip_tool()
        assert "description" in tool
        assert "input_schema" in tool

    def test_requires_building_id_only(self):
        schema = self._get_naip_tool()["input_schema"]
        assert "building_id" in schema["properties"]
        assert schema["required"] == ["building_id"]

    def test_size_m_absent_from_public_schema(self):
        schema = self._get_naip_tool()["input_schema"]
        assert "size_m" not in schema["properties"]
        assert "size_m" not in schema.get("required", [])
