"""Contracts for src/fetch/types.py: frozen values, computed temporal class, receipts."""

from __future__ import annotations

import dataclasses
from datetime import datetime, timezone
from pathlib import Path

import pytest

from src import receipts
from src.fetch.types import (
    AcquisitionPlan,
    FetchRequest,
    FetchResult,
    SourceSpec,
    TemporalSpec,
    UpstreamProvenance,
    compute_temporal_class,
    fetch_result_from_files,
    write_fetch_receipt,
)


def utc(*args: int) -> datetime:
    return datetime(*args, tzinfo=timezone.utc)


# Camp Fire-shaped event window, used purely as test coordinates.
EVENT_START = utc(2018, 11, 8, 14)
EVENT_END = utc(2018, 11, 25, 0)

ARCHIVE_1H = TemporalSpec(model="archive_cycled", publication_lag_hours=1)
ARCHIVE_UNPINNED = TemporalSpec(model="archive_cycled", publication_lag_hours=None)
REVISIONED_UNPINNED = TemporalSpec(model="revisioned")
LIVE = TemporalSpec(model="live_service")


def request(**overrides):
    base = dict(
        variable="smoke_density",
        source_id="noaa_hrrr_conus",
        bbox=(-121.7, 39.65, -121.3, 39.85),
        time_window=(utc(2018, 11, 1), utc(2018, 11, 2)),
    )
    base.update(overrides)
    return FetchRequest(**base)


# ---------------------------------------------------------------------------
# temporal_class computation (ADR-002 decision 3)
# ---------------------------------------------------------------------------

def test_archive_cycled_available_before_ignition_is_forecast_clean() -> None:
    # Last cycle 12h before ignition; +1h lag still lands pre-event.
    assert compute_temporal_class(
        ARCHIVE_1H,
        data_window=(utc(2018, 11, 7, 0), utc(2018, 11, 8, 2)),
        event_start=EVENT_START,
        event_end=EVENT_END,
    ) == "forecast_clean"


def test_archive_cycled_available_during_event_is_event_window() -> None:
    assert compute_temporal_class(
        ARCHIVE_1H,
        data_window=(utc(2018, 11, 8, 14), utc(2018, 11, 15, 0)),
        event_start=EVENT_START,
        event_end=EVENT_END,
    ) == "event_window"


def test_archive_cycled_lag_pushes_boundary_cycle_into_event_window() -> None:
    # The cycle at ignition time itself only becomes available at T+1h.
    assert compute_temporal_class(
        ARCHIVE_1H,
        data_window=(utc(2018, 11, 8, 0), EVENT_START),
        event_start=EVENT_START,
        event_end=EVENT_END,
    ) == "event_window"


def test_archive_cycled_after_containment_is_evaluation_only() -> None:
    assert compute_temporal_class(
        ARCHIVE_1H,
        data_window=(utc(2018, 11, 26, 0), utc(2018, 11, 27, 0)),
        event_start=EVENT_START,
        event_end=EVENT_END,
    ) == "post_event_evaluation_only"


def test_archive_cycled_unpinned_lag_degrades_to_evaluation_only() -> None:
    # Unprovable availability never upgrades itself (honesty over convenience).
    assert compute_temporal_class(
        ARCHIVE_UNPINNED,
        data_window=(utc(2018, 11, 1), utc(2018, 11, 2)),
        event_start=EVENT_START,
        event_end=EVENT_END,
    ) == "post_event_evaluation_only"


def test_revisioned_version_published_before_event_is_forecast_clean() -> None:
    spec = TemporalSpec(model="revisioned", version_published=utc(2018, 6, 1))
    assert compute_temporal_class(
        spec,
        data_window=(utc(2018, 11, 1), utc(2018, 11, 2)),
        event_start=EVENT_START,
        event_end=EVENT_END,
    ) == "forecast_clean"


def test_revisioned_per_fetch_date_overrides_spec_and_classifies_event_window() -> None:
    spec = TemporalSpec(model="revisioned", version_published=utc(2018, 6, 1))
    assert compute_temporal_class(
        spec,
        data_window=(utc(2018, 11, 1), utc(2018, 11, 2)),
        event_start=EVENT_START,
        event_end=EVENT_END,
        version_published=utc(2018, 11, 10),
    ) == "event_window"


def test_revisioned_published_after_event_is_evaluation_only() -> None:
    assert compute_temporal_class(
        REVISIONED_UNPINNED,
        data_window=(utc(2018, 11, 1), utc(2018, 11, 2)),
        event_start=EVENT_START,
        event_end=EVENT_END,
        version_published=utc(2019, 3, 1),
    ) == "post_event_evaluation_only"


def test_revisioned_unknown_publication_degrades_to_evaluation_only() -> None:
    assert compute_temporal_class(
        REVISIONED_UNPINNED,
        data_window=(utc(2018, 11, 1), utc(2018, 11, 2)),
        event_start=EVENT_START,
        event_end=EVENT_END,
    ) == "post_event_evaluation_only"


def test_live_service_is_evaluation_only_in_p0() -> None:
    # P0 has no retrieval-time proof lane; live snapshots cannot prove availability.
    assert compute_temporal_class(
        LIVE,
        data_window=(utc(2018, 11, 8), utc(2018, 11, 9)),
        event_start=EVENT_START,
        event_end=EVENT_END,
    ) == "post_event_evaluation_only"


def test_naive_datetimes_are_refused() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        compute_temporal_class(
            ARCHIVE_1H,
            data_window=(datetime(2018, 11, 1), datetime(2018, 11, 2)),
            event_start=EVENT_START,
            event_end=EVENT_END,
        )


def test_temporal_spec_rejects_lag_on_non_archive_models() -> None:
    with pytest.raises(ValueError):
        TemporalSpec(model="revisioned", publication_lag_hours=1)
    with pytest.raises(ValueError):
        TemporalSpec(model="archive_cycled", version_published=utc(2018, 1, 1))
    with pytest.raises(ValueError):
        TemporalSpec(model="streaming")  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# Request/plan validation and immutability
# ---------------------------------------------------------------------------

def test_fetch_request_is_frozen_and_validated() -> None:
    req = request()
    with pytest.raises(dataclasses.FrozenInstanceError):
        req.variable = "dem"  # type: ignore[misc]
    with pytest.raises(ValueError, match="longitudes"):
        request(bbox=(-121.3, 39.65, -121.7, 39.85))
    with pytest.raises(ValueError, match="latitudes"):
        request(bbox=(-121.7, 39.85, -121.3, 39.65))
    with pytest.raises(ValueError, match="before start"):
        request(time_window=(utc(2018, 11, 2), utc(2018, 11, 1)))
    with pytest.raises(ValueError, match="resolution_m"):
        request(resolution_m=0)


def test_plan_needs_event_and_requests() -> None:
    with pytest.raises(ValueError, match="no fetch requests"):
        AcquisitionPlan(event="camp2018", event_window=(EVENT_START, EVENT_END), requests=())
    plan = AcquisitionPlan(
        event="camp2018", event_window=(EVENT_START, EVENT_END), requests=(request(),)
    )
    assert plan.requests[0].source_id == "noaa_hrrr_conus"


# ---------------------------------------------------------------------------
# FetchResult + receipt serialization through src/receipts.py (M5)
# ---------------------------------------------------------------------------

def _provenance() -> UpstreamProvenance:
    return UpstreamProvenance(
        source_id="noaa_hrrr_conus",
        urls=("https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.20181101/conus/x.grib2",),
        retrieved_at="2026-07-07T00:00:00+00:00",
        license="federal data; attribution required",
    )


def test_fetch_result_refuses_hash_file_mismatch(tmp_path: Path) -> None:
    artifact = tmp_path / "a.bin"
    artifact.write_bytes(b"payload")
    with pytest.raises(ValueError, match="must match exactly"):
        FetchResult(
            request=request(),
            files=(artifact,),
            sha256={"something/else": "0" * 64},
            upstream=_provenance(),
            temporal_class="event_window",
        )
    with pytest.raises(ValueError, match="invalid sha256"):
        FetchResult(
            request=request(),
            files=(artifact,),
            sha256={str(artifact): "not-a-digest"},
            upstream=_provenance(),
            temporal_class="event_window",
        )


def test_fetch_receipt_serializes_through_shared_writer(tmp_path: Path) -> None:
    artifact = tmp_path / "fragment.grib2"
    artifact.write_bytes(b"grib-bytes")
    result = fetch_result_from_files(request(), (artifact,), _provenance(), "forecast_clean")

    assert result.sha256[str(artifact)] == receipts.sha256_file(artifact)

    receipt_path = tmp_path / "receipt.json"
    written = write_fetch_receipt(result, receipt_path)
    loaded = receipts.load_receipt(receipt_path)

    assert loaded == written
    assert loaded["kind"] == "acquisition_fetch_result"
    assert loaded["schema"] == "acquisition_fetch_result_v1"
    assert loaded["temporal_class"] == "forecast_clean"
    assert loaded["files"] == [{"path": str(artifact), "sha256": receipts.sha256_file(artifact)}]
    assert loaded["request"]["source_id"] == "noaa_hrrr_conus"
    assert loaded["upstream"]["urls"] == list(result.upstream.urls)
    # Shared metadata comes from src/receipts.py, computed by code, never asserted.
    for key in ("generated_at", "git_commit", "command", "environment"):
        assert key in loaded


# ---------------------------------------------------------------------------
# SourceSpec endpoint templating (free-form URLs are refused)
# ---------------------------------------------------------------------------

def _template_spec(**overrides) -> SourceSpec:
    base = dict(
        source_id="demo",
        name="Demo",
        connector="http_tile",
        protocol="http_get",
        endpoint="https://example.com/{res}/{tile}.tif",
        variables=("dem",),
        license="TODO",
        temporal=REVISIONED_UNPINNED,
        negative_control="TODO",
        replayable=True,
        endpoint_params={
            "res": {"choices": ["13", "1"]},
            "tile": {"pattern": r"^[ns]\d{2}[ew]\d{3}$"},
        },
    )
    base.update(overrides)
    return SourceSpec(**base)


def test_render_endpoint_validates_choices_and_patterns() -> None:
    spec = _template_spec()
    assert spec.render_endpoint({"res": "13", "tile": "n40w122"}) == (
        "https://example.com/13/n40w122.tif"
    )
    with pytest.raises(ValueError, match="not in"):
        spec.render_endpoint({"res": "9", "tile": "n40w122"})
    with pytest.raises(ValueError, match="pattern"):
        spec.render_endpoint({"res": "13", "tile": "not-a-tile"})
    with pytest.raises(ValueError, match="expected params"):
        spec.render_endpoint({"res": "13"})
    with pytest.raises(ValueError, match="expected params"):
        spec.render_endpoint({"res": "13", "tile": "n40w122", "extra": "x"})


def test_endpoint_placeholders_must_match_declared_params() -> None:
    with pytest.raises(ValueError, match="do not match"):
        _template_spec(endpoint="https://example.com/{undeclared}").render_endpoint(
            {"res": "13", "tile": "n40w122"}
        )


def test_negative_control_is_spec_or_explicit_todo() -> None:
    with pytest.raises(ValueError, match="negative_control"):
        _template_spec(negative_control="maybe later")
    with pytest.raises(ValueError, match="kind"):
        _template_spec(negative_control={"probe": "x"})
    assert _template_spec(negative_control="TODO").has_negative_control is False
    assert _template_spec(negative_control={"kind": "probe"}).has_negative_control is True
