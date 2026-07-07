"""Typed contracts for the acquisition spine (ADR-002, phase P0).

Frozen dataclasses only: a request/result/plan is a value, never a mutable
record an agent could edit after the fact. Receipts serialize through the
shared ``src/receipts.py`` writer (ADR-001 decision 7b) so acquisition
receipts are the fifth schema on the common plumbing, not a sixth hand-roll.

Temporal availability (ADR-002 decision 3): every source declares exactly one
``temporal_model``; every fetch result carries a ``temporal_class`` that is
COMPUTED here from that model plus the event window. Where availability
cannot be proven, the class degrades to ``post_event_evaluation_only`` —
honesty over convenience.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Literal, Mapping

from src import receipts

TemporalClass = Literal["forecast_clean", "event_window", "post_event_evaluation_only"]
TemporalModel = Literal["archive_cycled", "revisioned", "live_service"]

TEMPORAL_CLASSES: tuple[TemporalClass, ...] = (
    "forecast_clean",
    "event_window",
    "post_event_evaluation_only",
)
TEMPORAL_MODELS: tuple[TemporalModel, ...] = ("archive_cycled", "revisioned", "live_service")

# The explicit "no negative control registered yet" marker (ADR-002 decision 4:
# a missing control is declared, never silently invented).
NEGATIVE_CONTROL_TODO = "TODO"


def _require_utc(value: datetime, label: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{label} must be timezone-aware UTC, got naive {value!r}")


def _require_window(window: tuple[datetime, datetime], label: str) -> None:
    start, end = window
    _require_utc(start, f"{label} start")
    _require_utc(end, f"{label} end")
    if end < start:
        raise ValueError(f"{label} end {end.isoformat()} is before start {start.isoformat()}")


@dataclass(frozen=True)
class TemporalSpec:
    """How one source behaves over time (ADR-002 decision 3).

    * ``archive_cycled``: production time is baked into the storage key;
      ``publication_lag_hours`` records when a cycle becomes publicly
      available (e.g. HRRR f00 at roughly T+1h). A ``None`` lag means the
      lag has not been pinned yet, so availability is unprovable.
    * ``revisioned``: a specific upstream version with a publication date;
      ``version_published`` may be pinned here (when the version is knowable
      in advance, e.g. a snapshot-dated service) or supplied per fetch from
      upstream metadata. ``None`` at compute time means unprovable.
    * ``live_service``: the retrieval timestamp is the only proof. P0 carries
      no retrieval-time proof machinery (that is P1's availability-probe
      lane), so live-service fetches classify as evaluation-only for now.
    """

    model: TemporalModel
    publication_lag_hours: float | None = None
    version_published: datetime | None = None

    def __post_init__(self) -> None:
        if self.model not in TEMPORAL_MODELS:
            raise ValueError(f"unknown temporal model {self.model!r}; expected {TEMPORAL_MODELS}")
        if self.publication_lag_hours is not None and self.model != "archive_cycled":
            raise ValueError("publication_lag_hours applies only to archive_cycled sources")
        if self.publication_lag_hours is not None and self.publication_lag_hours < 0:
            raise ValueError("publication_lag_hours must be non-negative")
        if self.version_published is not None:
            if self.model != "revisioned":
                raise ValueError("version_published applies only to revisioned sources")
            _require_utc(self.version_published, "version_published")


def compute_temporal_class(
    temporal: TemporalSpec,
    *,
    data_window: tuple[datetime, datetime],
    event_start: datetime,
    event_end: datetime,
    version_published: datetime | None = None,
) -> TemporalClass:
    """Compute when fetched data truly became available, relative to the event.

    ``data_window`` is the validity window of the fetched data (for
    archive-cycled sources: first and last cycle time). ``version_published``
    is the per-fetch upstream publication date for revisioned sources and
    overrides any date pinned on the spec.

    Classification (ADR-002 decision 3):

    * available on or before ignition          -> ``forecast_clean``
    * became available during the event window -> ``event_window``
    * only available after containment, or the
      availability cannot be proven at all     -> ``post_event_evaluation_only``
    """

    _require_window(data_window, "data_window")
    _require_window((event_start, event_end), "event window")

    if temporal.model == "archive_cycled":
        if temporal.publication_lag_hours is None:
            return "post_event_evaluation_only"
        available_at = data_window[1] + timedelta(hours=temporal.publication_lag_hours)
    elif temporal.model == "revisioned":
        published = version_published or temporal.version_published
        if published is None:
            return "post_event_evaluation_only"
        _require_utc(published, "version_published")
        available_at = published
    else:  # live_service: no retrieval-time proof machinery in P0.
        return "post_event_evaluation_only"

    if available_at <= event_start:
        return "forecast_clean"
    if available_at <= event_end:
        return "event_window"
    return "post_event_evaluation_only"


@dataclass(frozen=True)
class VariableSpec:
    """One canonical variable name in ``catalog/variables.yaml``.

    ``checks`` is the variable's expected-shape contract for ``verify.py``
    (P1): raster ``dtype``/``max_nodata_fraction``, vector ``required_fields``
    and ``geometry`` types. Absent keys mean the check reports SKIP — an
    unchecked shape is declared, never silently passed.
    """

    name: str
    description: str
    eval_only: bool = False
    checks: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.name:
            raise ValueError("variable name must be non-empty")
        if not self.description:
            raise ValueError(f"variable {self.name!r} needs a description")
        unknown = set(self.checks) - {"dtype", "max_nodata_fraction", "required_fields", "geometry"}
        if unknown:
            raise ValueError(f"variable {self.name!r}: unknown checks keys {sorted(unknown)}")


@dataclass(frozen=True)
class SourceSpec:
    """One registered data source in ``catalog/sources.yaml`` (ADR-002 decision 4).

    ``endpoint`` is a URL template; connectors may only contact URLs rendered
    from it through :meth:`render_endpoint`, with placeholders validated
    against ``endpoint_params`` — the executor-refuses-free-form-URLs rule.
    ``negative_control`` is either a machine-readable control spec or the
    literal string ``"TODO"`` (explicitly unregistered, never invented).
    """

    source_id: str
    name: str
    connector: str
    protocol: str
    endpoint: str
    variables: tuple[str, ...]
    license: str
    temporal: TemporalSpec
    negative_control: Mapping[str, Any] | str
    replayable: bool
    role: Literal["data", "discovery"] = "data"
    status: Literal["harvested", "registered_only"] = "harvested"
    endpoint_params: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    mirrors: tuple[str, ...] = ()
    harvested_from: tuple[str, ...] = ()
    notes: str = ""
    # Per-source expected-shape overrides (P2 harvest): variable checks are
    # calibrated to one upstream's schema (la2025 DINS), so a source serving
    # the same variable with a different attribute layout declares its own
    # contract here. Keys as VariableSpec.checks; merged over the variable's.
    checks: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for label, value in (
            ("source_id", self.source_id),
            ("name", self.name),
            ("connector", self.connector),
            ("protocol", self.protocol),
            ("endpoint", self.endpoint),
            ("license", self.license),
        ):
            if not value:
                raise ValueError(f"source {self.source_id!r}: {label} must be non-empty")
        if self.role == "data" and not self.variables:
            raise ValueError(f"source {self.source_id!r}: data sources must serve >=1 variable")
        if isinstance(self.negative_control, str):
            if self.negative_control != NEGATIVE_CONTROL_TODO:
                raise ValueError(
                    f"source {self.source_id!r}: negative_control must be a mapping or "
                    f"the literal {NEGATIVE_CONTROL_TODO!r}"
                )
        elif "kind" not in self.negative_control:
            raise ValueError(f"source {self.source_id!r}: negative_control spec needs a 'kind'")
        unknown_checks = set(self.checks) - {
            "dtype",
            "max_nodata_fraction",
            "required_fields",
            "geometry",
        }
        if unknown_checks:
            raise ValueError(
                f"source {self.source_id!r}: unknown checks keys {sorted(unknown_checks)}"
            )

    @property
    def has_negative_control(self) -> bool:
        return not isinstance(self.negative_control, str)

    def render_endpoint(self, params: Mapping[str, str] | None = None) -> str:
        """Render the endpoint template; refuse anything not declared in the spec."""

        params = dict(params or {})
        placeholders = set(re.findall(r"{(\w+)}", self.endpoint))
        declared = set(self.endpoint_params)
        if placeholders != declared:
            raise ValueError(
                f"source {self.source_id!r}: endpoint placeholders {sorted(placeholders)} "
                f"do not match declared endpoint_params {sorted(declared)}"
            )
        if set(params) != placeholders:
            raise ValueError(
                f"source {self.source_id!r}: expected params {sorted(placeholders)}, "
                f"got {sorted(params)}"
            )
        for key, value in params.items():
            rule = self.endpoint_params[key]
            choices = rule.get("choices")
            pattern = rule.get("pattern")
            if choices is not None and value not in choices:
                raise ValueError(
                    f"source {self.source_id!r}: param {key}={value!r} not in {list(choices)}"
                )
            if pattern is not None and re.fullmatch(pattern, value) is None:
                raise ValueError(
                    f"source {self.source_id!r}: param {key}={value!r} fails pattern {pattern!r}"
                )
        return self.endpoint.format(**params)


@dataclass(frozen=True)
class FetchRequest:
    """What to fetch: one variable from one registered source (ADR-002 decision 1).

    ``bbox`` is WGS84 ``(min_lon, min_lat, max_lon, max_lat)``; ``time_window``
    is the UTC validity window the data must cover. ``params`` carries
    per-protocol values (where-clause, tile id, pixel type, ...) that plans
    supply — connectors themselves stay event-agnostic.
    """

    variable: str
    source_id: str
    bbox: tuple[float, float, float, float]
    time_window: tuple[datetime, datetime]
    resolution_m: float | None = None
    params: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.variable or not self.source_id:
            raise ValueError("FetchRequest needs both a variable and a source_id")
        min_lon, min_lat, max_lon, max_lat = self.bbox
        if not (-180.0 <= min_lon < max_lon <= 180.0):
            raise ValueError(f"bbox longitudes invalid: {self.bbox}")
        if not (-90.0 <= min_lat < max_lat <= 90.0):
            raise ValueError(f"bbox latitudes invalid: {self.bbox}")
        _require_window(self.time_window, "time_window")
        if self.resolution_m is not None and self.resolution_m <= 0:
            raise ValueError("resolution_m must be positive")

    def as_payload(self) -> dict[str, Any]:
        return {
            "variable": self.variable,
            "source_id": self.source_id,
            "bbox_wgs84": list(self.bbox),
            "time_window_utc": [t.isoformat() for t in self.time_window],
            "resolution_m": self.resolution_m,
            "params": dict(self.params),
        }


@dataclass(frozen=True)
class UpstreamProvenance:
    """Exactly where the bytes came from — every field computed by code, none by an AI."""

    source_id: str
    urls: tuple[str, ...]
    retrieved_at: str
    license: str
    upstream_version: str | None = None
    extra: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.urls:
            raise ValueError("UpstreamProvenance needs at least one exact request URL")
        if not self.retrieved_at:
            raise ValueError("UpstreamProvenance needs a retrieval timestamp")

    def as_payload(self) -> dict[str, Any]:
        return {
            "source_id": self.source_id,
            "urls": list(self.urls),
            "retrieved_at": self.retrieved_at,
            "license": self.license,
            "upstream_version": self.upstream_version,
            "extra": dict(self.extra),
        }


@dataclass(frozen=True)
class FetchResult:
    """One completed fetch: files on disk, their hashes, provenance, temporal class."""

    request: FetchRequest
    files: tuple[Path, ...]
    sha256: Mapping[str, str]
    upstream: UpstreamProvenance
    temporal_class: TemporalClass

    def __post_init__(self) -> None:
        if self.temporal_class not in TEMPORAL_CLASSES:
            raise ValueError(f"unknown temporal_class {self.temporal_class!r}")
        hashed = set(self.sha256)
        listed = {_logical_path(path) for path in self.files}
        if hashed != listed:
            raise ValueError(
                f"sha256 keys and files must match exactly; only-hashed={sorted(hashed - listed)} "
                f"only-listed={sorted(listed - hashed)}"
            )
        for path, digest in self.sha256.items():
            if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
                raise ValueError(f"invalid sha256 for {path}: {digest!r}")

    def receipt_payload(self) -> dict[str, Any]:
        return {
            "schema": "acquisition_fetch_result_v1",
            "request": self.request.as_payload(),
            "files": [
                {"path": _logical_path(path), "sha256": self.sha256[_logical_path(path)]}
                for path in self.files
            ],
            "upstream": self.upstream.as_payload(),
            "temporal_class": self.temporal_class,
        }


def fetch_result_from_files(
    request: FetchRequest,
    files: tuple[Path, ...],
    upstream: UpstreamProvenance,
    temporal_class: TemporalClass,
) -> FetchResult:
    """Build a FetchResult by hashing files on disk (the only hash authority)."""

    digests = {_logical_path(path): receipts.sha256_file(path) for path in files}
    return FetchResult(
        request=request,
        files=files,
        sha256=digests,
        upstream=upstream,
        temporal_class=temporal_class,
    )


def write_fetch_receipt(result: FetchResult, path: Path) -> dict[str, Any]:
    """Serialize a FetchResult through the shared receipt writer (src/receipts.py, M5)."""

    receipt = {
        "kind": "acquisition_fetch_result",
        "generated_at": receipts.generated_at(),
        "git_commit": receipts.git_commit(),
        "command": receipts.command_line(),
        "environment": receipts.environment_fingerprint(),
        **result.receipt_payload(),
    }
    receipts.write_receipt(path, receipt)
    return receipt


def _logical_path(path: Path) -> str:
    """Root-relative when under the repo, absolute otherwise (mirrors receipts.data_hashes)."""

    resolved = path if path.is_absolute() else receipts.PROJECT_ROOT / path
    try:
        return str(resolved.resolve().relative_to(receipts.PROJECT_ROOT.resolve()))
    except ValueError:
        return str(resolved)


@dataclass(frozen=True)
class AcquisitionPlan:
    """A committed, human-reviewable acquisition plan for one event (ADR-002 decision 1).

    P0 defines the contract only; the executor that runs plans is P1. The
    event window is what :func:`compute_temporal_class` classifies against.
    """

    event: str
    event_window: tuple[datetime, datetime]
    requests: tuple[FetchRequest, ...]

    def __post_init__(self) -> None:
        if not self.event:
            raise ValueError("AcquisitionPlan needs an event id")
        _require_window(self.event_window, "event_window")
        if not self.requests:
            raise ValueError(f"plan for {self.event!r} has no fetch requests")
