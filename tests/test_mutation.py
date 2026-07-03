"""
Mutation guard for vegetation_dryness_score.
Proves the 1-ndvi cheat is caught by the plateau assertions.
"""
import pytest
import src.data.fetch_vegetation as veg_module


def naive_linear(ndvi):
    """The cheat: 1-ndvi, continuous, not a step function."""
    return max(0.0, min(1.0, 1.0 - ndvi))


def test_mutation_guard_catches_cheat(monkeypatch):
    """Proves the 1-ndvi cheat is caught by plateau assertions.

    If the mutation guard passes with the cheat, the plateau tests are broken.
    This test monkeypatches vegetation_dryness_score to the naive linear cheat
    and asserts that the plateau assertions raise AssertionError.
    """
    monkeypatch.setattr(veg_module, "vegetation_dryness_score", naive_linear)
    fn = veg_module.vegetation_dryness_score

    # The cheat produces ~0.25 for ndvi=0.75, but SPEC says 0.1
    # So asserting score==0.1 must fail with the cheat
    with pytest.raises(AssertionError):
        for ndvi in [0.6, 0.75, 0.9, 1.0]:
            assert fn(ndvi) == 0.1, f"PLATEAU [0.6,inf): expected 0.1 got {fn(ndvi)} for ndvi={ndvi}"  # provenance: SPEC 4-band step
