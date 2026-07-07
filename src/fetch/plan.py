"""PLAN.yaml — the committed, human-reviewable acquisition plan (ADR-002 decision 1).

A plan lives at ``data/events/<event>/PLAN.yaml`` and is the artifact a human
(or, in P3, the scout) writes and a reviewer judges. Executing the plan *is*
the reproduction command for the event pack. Everything below the plan line is
deterministic code; nothing in a plan can reach an endpoint that is not
rendered from a registered source's template.

Schema ``acquisition_plan_v1``:

.. code-block:: yaml

    schema: acquisition_plan_v1
    event: la2025
    event_window: {start: "...", end: "..."}   # UTC, tz-aware
    requests:
      - id: eaton_dins                # unique, [a-z0-9_]
        variable: damage_labels      # catalog variable served by the source
        source: calfire_dins_2025    # catalog source id
        endpoint_params: {fire: Eaton}
        bbox: [-118.23, 34.11, -117.98, 34.25]
        time_window: {start: "...", end: "..."}
        fetch: {where: "1=1"}        # per-protocol operation params
        outputs: [eaton/eaton_dins_raw.geojson]   # pack-relative
    transforms:                      # deterministic post-fetch derivations
      - id: eaton_dins_points
        kind: dins_points
        from: eaton_dins
        output: eaton/eaton_dins_points.csv
        params: {fire: eaton}
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any, Mapping

import yaml

from src import receipts
from src.fetch.registry import Catalog, load_catalog
from src.fetch.types import AcquisitionPlan, FetchRequest

PLAN_SCHEMA = "acquisition_plan_v1"
PLAN_FILENAME = "PLAN.yaml"

# The staging subdirectory the executor reserves for receipts; plan outputs
# may not collide with it.
RESERVED_OUTPUT_PREFIX = "receipts"

# Operation params each protocol accepts (required ones are checked below).
# A plan pins the full operation — no hidden defaults for required keys.
_FETCH_KEYS: dict[str, tuple[set[str], set[str]]] = {
    # protocol: (required fetch keys, allowed fetch keys)
    "arcgis_feature": ({"where"}, {"where", "out_fields"}),
    "arcgis_image": ({"cell_size_m"}, {"cell_size_m", "pixel_type"}),
    "http_get": (set(), {"query"}),
    "http_post_form": ({"form"}, {"form"}),
    "stac_search": ({"collection", "datetime"}, {"collection", "datetime", "cloud_cover_lt"}),
}

TRANSFORM_KINDS = frozenset({"dins_points", "damage_points", "geojson_zip_clip"})


class PlanError(ValueError):
    """The plan on disk violates the acquisition-plan contract."""


@dataclass(frozen=True)
class PlanEntry:
    """One fetch the plan pins: request + operation params + expected outputs."""

    request_id: str
    request: FetchRequest
    endpoint_params: Mapping[str, str]
    fetch: Mapping[str, Any]
    outputs: tuple[str, ...]


@dataclass(frozen=True)
class TransformSpec:
    """A deterministic post-fetch derivation declared by the plan."""

    transform_id: str
    kind: str
    source_request_id: str
    output: str
    params: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Plan:
    """A validated acquisition plan plus its provenance (path + sha256)."""

    event: str
    event_window: tuple[datetime, datetime]
    entries: tuple[PlanEntry, ...]
    transforms: tuple[TransformSpec, ...]
    source_path: Path | None = None
    source_sha256: str | None = None

    def acquisition_plan(self) -> AcquisitionPlan:
        """Bridge to the P0 contract type (receipt payloads reuse it)."""

        return AcquisitionPlan(
            event=self.event,
            event_window=self.event_window,
            requests=tuple(entry.request for entry in self.entries),
        )

    def entry(self, request_id: str) -> PlanEntry:
        for candidate in self.entries:
            if candidate.request_id == request_id:
                return candidate
        raise PlanError(f"plan has no request {request_id!r}")

    @property
    def all_outputs(self) -> tuple[str, ...]:
        fetched = [out for entry in self.entries for out in entry.outputs]
        derived = [transform.output for transform in self.transforms]
        return tuple(fetched + derived)


def _parse_datetime(value: Any, label: str) -> datetime:
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError as exc:
            raise PlanError(f"{label}: not an ISO datetime: {value!r}") from exc
    else:
        raise PlanError(f"{label}: expected an ISO datetime string, got {type(value).__name__}")
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise PlanError(f"{label}: datetime must be timezone-aware UTC, got naive {value!r}")
    return parsed


def _parse_window(body: Any, label: str) -> tuple[datetime, datetime]:
    if not isinstance(body, Mapping) or set(body) != {"start", "end"}:
        raise PlanError(f"{label}: expected a mapping with exactly 'start' and 'end'")
    return (_parse_datetime(body["start"], f"{label}.start"), _parse_datetime(body["end"], f"{label}.end"))


def _require_identifier(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise PlanError(f"{label}: must be a non-empty string")
    if not all(c.islower() or c.isdigit() or c == "_" for c in value):
        raise PlanError(f"{label}: {value!r} must be lowercase [a-z0-9_]")
    return value


def _require_output_path(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise PlanError(f"{label}: must be a non-empty string")
    pure = PurePosixPath(value)
    if pure.is_absolute() or ".." in pure.parts or value != str(pure):
        raise PlanError(f"{label}: {value!r} must be a clean relative posix path")
    if pure.parts[0] == RESERVED_OUTPUT_PREFIX:
        raise PlanError(f"{label}: {value!r} collides with the reserved staging receipts/ area")
    return value


_ENTRY_KEYS = {"id", "variable", "source", "endpoint_params", "bbox", "time_window", "fetch", "resolution_m", "outputs"}
_REQUIRED_ENTRY_KEYS = {"id", "variable", "source", "bbox", "time_window", "outputs"}
_TRANSFORM_KEYS = {"id", "kind", "from", "output", "params"}
_REQUIRED_TRANSFORM_KEYS = {"id", "kind", "from", "output"}


def _parse_entry(body: Any, catalog: Catalog, index: int) -> PlanEntry:
    label = f"requests[{index}]"
    if not isinstance(body, Mapping):
        raise PlanError(f"{label}: expected a mapping")
    missing = _REQUIRED_ENTRY_KEYS - set(body)
    if missing:
        raise PlanError(f"{label}: missing keys {sorted(missing)}")
    unknown = set(body) - _ENTRY_KEYS
    if unknown:
        raise PlanError(f"{label}: unknown keys {sorted(unknown)}")

    request_id = _require_identifier(body["id"], f"{label}.id")
    spec = catalog.source(str(body["source"]))
    if spec.role != "data":
        raise PlanError(f"{label}: source {spec.source_id!r} is {spec.role}-role, not a data source")
    if spec.status == "registered_only":
        raise PlanError(
            f"{label}: source {spec.source_id!r} has no built connector yet "
            "(status: registered_only); it cannot be planned before its connector lands"
        )
    variable = str(body["variable"])
    if variable not in spec.variables:
        raise PlanError(f"{label}: source {spec.source_id!r} does not serve variable {variable!r}")

    endpoint_params = dict(body.get("endpoint_params", {}) or {})
    endpoint_params = {str(k): str(v) for k, v in endpoint_params.items()}
    try:
        spec.render_endpoint(endpoint_params or None)
    except ValueError as exc:
        raise PlanError(f"{label}: {exc}") from exc

    fetch = dict(body.get("fetch", {}) or {})
    if spec.protocol not in _FETCH_KEYS:
        raise PlanError(f"{label}: protocol {spec.protocol!r} has no executor operation")
    required, allowed = _FETCH_KEYS[spec.protocol]
    missing_fetch = required - set(fetch)
    if missing_fetch:
        raise PlanError(f"{label}: fetch is missing required {sorted(missing_fetch)} for {spec.protocol}")
    unknown_fetch = set(fetch) - allowed
    if unknown_fetch:
        raise PlanError(f"{label}: fetch has unknown keys {sorted(unknown_fetch)} for {spec.protocol}")

    outputs_body = body["outputs"]
    if not isinstance(outputs_body, list) or not outputs_body:
        raise PlanError(f"{label}: outputs must be a non-empty list")
    if len(outputs_body) != 1:
        raise PlanError(f"{label}: P1 operations produce exactly one output, got {len(outputs_body)}")
    outputs = tuple(_require_output_path(out, f"{label}.outputs") for out in outputs_body)

    bbox_body = body["bbox"]
    if not isinstance(bbox_body, list) or len(bbox_body) != 4:
        raise PlanError(f"{label}: bbox must be [min_lon, min_lat, max_lon, max_lat]")
    resolution = body.get("resolution_m")

    try:
        request = FetchRequest(
            variable=variable,
            source_id=spec.source_id,
            bbox=tuple(float(v) for v in bbox_body),
            time_window=_parse_window(body["time_window"], f"{label}.time_window"),
            resolution_m=None if resolution is None else float(resolution),
            params={"endpoint_params": endpoint_params, "fetch": fetch},
        )
    except ValueError as exc:
        raise PlanError(f"{label}: {exc}") from exc

    return PlanEntry(
        request_id=request_id,
        request=request,
        endpoint_params=endpoint_params,
        fetch=fetch,
        outputs=outputs,
    )


def _parse_transform(body: Any, index: int, request_ids: set[str]) -> TransformSpec:
    label = f"transforms[{index}]"
    if not isinstance(body, Mapping):
        raise PlanError(f"{label}: expected a mapping")
    missing = _REQUIRED_TRANSFORM_KEYS - set(body)
    if missing:
        raise PlanError(f"{label}: missing keys {sorted(missing)}")
    unknown = set(body) - _TRANSFORM_KEYS
    if unknown:
        raise PlanError(f"{label}: unknown keys {sorted(unknown)}")
    kind = str(body["kind"])
    if kind not in TRANSFORM_KINDS:
        raise PlanError(f"{label}: unknown transform kind {kind!r}; known: {sorted(TRANSFORM_KINDS)}")
    source_request_id = str(body["from"])
    if source_request_id not in request_ids:
        raise PlanError(f"{label}: from={source_request_id!r} is not a request id in this plan")
    return TransformSpec(
        transform_id=_require_identifier(body["id"], f"{label}.id"),
        kind=kind,
        source_request_id=source_request_id,
        output=_require_output_path(body["output"], f"{label}.output"),
        params=dict(body.get("params", {}) or {}),
    )


def parse_plan(data: Any, catalog: Catalog | None = None) -> Plan:
    """Validate a loaded plan document against the catalog and the schema."""

    catalog = catalog or load_catalog()
    if not isinstance(data, Mapping):
        raise PlanError("plan must be a mapping at top level")
    unknown = set(data) - {"schema", "event", "event_window", "requests", "transforms"}
    if unknown:
        raise PlanError(f"plan has unknown top-level keys {sorted(unknown)}")
    if data.get("schema") != PLAN_SCHEMA:
        raise PlanError(f"plan schema must be {PLAN_SCHEMA!r}, got {data.get('schema')!r}")
    event = _require_identifier(data.get("event"), "event")
    event_window = _parse_window(data.get("event_window"), "event_window")

    requests_body = data.get("requests")
    if not isinstance(requests_body, list) or not requests_body:
        raise PlanError("plan needs a non-empty requests list")
    entries = tuple(_parse_entry(body, catalog, i) for i, body in enumerate(requests_body))

    request_ids = [entry.request_id for entry in entries]
    transforms_body = data.get("transforms", []) or []
    if not isinstance(transforms_body, list):
        raise PlanError("transforms must be a list")
    transforms = tuple(
        _parse_transform(body, i, set(request_ids)) for i, body in enumerate(transforms_body)
    )

    all_ids = request_ids + [transform.transform_id for transform in transforms]
    duplicate_ids = sorted({i for i in all_ids if all_ids.count(i) > 1})
    if duplicate_ids:
        raise PlanError(f"duplicate ids across requests/transforms: {duplicate_ids}")

    all_outputs = [out for entry in entries for out in entry.outputs]
    all_outputs += [transform.output for transform in transforms]
    duplicate_outputs = sorted({o for o in all_outputs if all_outputs.count(o) > 1})
    if duplicate_outputs:
        raise PlanError(f"duplicate output paths: {duplicate_outputs}")

    return Plan(event=event, event_window=event_window, entries=entries, transforms=transforms)


def load_plan(path: Path, catalog: Catalog | None = None) -> Plan:
    """Load and validate ``PLAN.yaml``, binding the plan's own sha256 for receipts."""

    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise PlanError(f"plan file not found: {path}") from exc
    except yaml.YAMLError as exc:
        raise PlanError(f"{path}: invalid YAML: {exc}") from exc
    plan = parse_plan(data, catalog)
    return Plan(
        event=plan.event,
        event_window=plan.event_window,
        entries=plan.entries,
        transforms=plan.transforms,
        source_path=path,
        source_sha256=receipts.sha256_file(path),
    )
