"""Tests for the combined scoring pipeline."""

import pytest
import pandas as pd

from src.engine.scorer import score_buildings


class TestScorer:
    def test_score_buildings_basic(self, sample_perimeter):
        """Score a small set of buildings."""
        buildings = pd.DataFrame({
            "lat": [39.75, 39.85],
            "lon": [-121.60, -121.60],
        })

        result = score_buildings(buildings, sample_perimeter)
        assert len(result) == 2
        assert "physics_score" in result.columns
        assert "adjusted_score" in result.columns
        assert "confidence" in result.columns

    def test_inside_scores_higher(self, sample_perimeter):
        """Building inside should score higher than outside."""
        buildings = pd.DataFrame({
            "lat": [39.75, 39.85],  # inside, outside
            "lon": [-121.60, -121.60],
        })

        result = score_buildings(buildings, sample_perimeter)
        inside_score = result.iloc[0]["physics_score"]
        outside_score = result.iloc[1]["physics_score"]
        assert inside_score > outside_score

    def test_scores_in_range(self, sample_perimeter):
        """All scores should be 0-1."""
        buildings = pd.DataFrame({
            "lat": [39.72, 39.75, 39.78, 39.85],
            "lon": [-121.60, -121.58, -121.62, -121.60],
        })

        result = score_buildings(buildings, sample_perimeter)
        assert (result["physics_score"] >= 0).all()
        assert (result["physics_score"] <= 1).all()
        assert (result["adjusted_score"] >= 0).all()
        assert (result["adjusted_score"] <= 1).all()
