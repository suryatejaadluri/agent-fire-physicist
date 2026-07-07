"""Plan executor (ADR-002 decision 1): deterministic code runs the plan.

``run_plan`` walks a validated :class:`~src.fetch.plan.Plan` and produces every
declared output in a STAGING directory — never under ``data/`` (the locked
areas are only ever written by ``pack.lock_pack`` after every check is green).
Contracts:

* **Staging-only writes.** The staging root is refused if it resolves inside
  the repo's ``data/`` tree; every write lands under staging.
* **Resumable.** Each fetch writes a receipt sidecar under
  ``<staging>/receipts/``; a re-run re-hashes the staged files against that
  receipt and skips the network when they match (one dead source never forces
  re-downloading the rest).
* **Typed unavailability.** A source failure (:class:`SourceUnavailable` /
  :class:`ConnectorError`) marks the entry UNFILLED with the error attached;
  the run continues; ``lock_pack`` refuses while anything is UNFILLED.
* **No AI anywhere.** Retrieval timestamps live in receipts, not in the data
  files, so an unchanged upstream reproduces identical bytes (ADR-002
  decision 5); every receipt field is computed by code.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal, Mapping

from src import receipts
from src.fetch import transforms as transforms_mod
from src.fetch.connectors import ConnectorError, SourceUnavailable, arcgis, http_tile, stac
from src.fetch.plan import Plan, PlanEntry, TransformSpec
from src.fetch.registry import Catalog, load_catalog
from src.fetch.types import (
    FetchResult,
    SourceSpec,
    UpstreamProvenance,
    VariableSpec,
    _logical_path,
    compute_temporal_class,
    fetch_result_from_files,
)
from src.fetch.verify import CheckResult, verify_result

RECEIPTS_DIRNAME = "receipts"

EntryStatus = Literal["fetched", "resumed", "unfilled"]


class ExecutorError(RuntimeError):
    """The execution environment violates the staging contract."""


@dataclass(frozen=True)
class ExecutionRecord:
    """Outcome of one plan entry: staged files + checks, or a typed refusal."""

    request_id: str
    status: EntryStatus
    outputs: tuple[str, ...]
    result: FetchResult | None
    checks: tuple[CheckResult, ...]
    error: str | None = None

    def as_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "request_id": self.request_id,
            "status": self.status,
            "outputs": list(self.outputs),
            "error": self.error,
            "checks": [check.as_payload() for check in self.checks],
        }
        if self.result is not None:
            payload["request"] = self.result.request.as_payload()
            payload["upstream"] = self.result.upstream.as_payload()
            payload["temporal_class"] = self.result.temporal_class
            payload["files"] = {
                logical: digest for logical, digest in sorted(self.result.sha256.items())
            }
        return payload


@dataclass(frozen=True)
class TransformRecord:
    """Outcome of one declared transform: deterministic derivation + hashes."""

    transform_id: str
    kind: str
    source_request_id: str
    output: str
    status: Literal["derived", "skipped"]
    sha256: str | None = None
    input_sha256: str | None = None
    report: Mapping[str, Any] | None = None
    error: str | None = None

    def as_payload(self) -> dict[str, Any]:
        return {
            "transform_id": self.transform_id,
            "kind": self.kind,
            "from": self.source_request_id,
            "output": self.output,
            "status": self.status,
            "sha256": self.sha256,
            "input_sha256": self.input_sha256,
            "report": None if self.report is None else dict(self.report),
            "error": self.error,
        }


@dataclass(frozen=True)
class AcquisitionReport:
    """Everything one run produced; ``lock_pack`` consumes it whole."""

    plan: Plan
    staging: Path
    records: tuple[ExecutionRecord, ...]
    transforms: tuple[TransformRecord, ...]

    @property
    def unfilled(self) -> tuple[ExecutionRecord, ...]:
        return tuple(r for r in self.records if r.status == "unfilled")

    @property
    def failed_checks(self) -> tuple[CheckResult, ...]:
        return tuple(
            check for r in self.records for check in r.checks if check.status == "FAIL"
        )

    @property
    def failed_transforms(self) -> tuple[TransformRecord, ...]:
        return tuple(t for t in self.transforms if t.status != "derived")

    @property
    def complete(self) -> bool:
        return not self.unfilled and not self.failed_checks and not self.failed_transforms

    def staged_files(self) -> dict[str, str]:
        """Every pack-relative output with its sha256, fetched and derived."""

        files: dict[str, str] = {}
        for record in self.records:
            if record.result is None:
                continue
            for out, path in zip(record.outputs, record.result.files):
                files[out] = record.result.sha256[_logical(path)]
        for transform in self.transforms:
            if transform.sha256 is not None:
                files[transform.output] = transform.sha256
        return files

    def as_payload(self) -> dict[str, Any]:
        return {
            "schema": "acquisition_report_v1",
            "event": self.plan.event,
            "event_window": [t.isoformat() for t in self.plan.event_window],
            "plan_path": None if self.plan.source_path is None else str(self.plan.source_path),
            "plan_sha256": self.plan.source_sha256,
            "staging": str(self.staging),
            "complete": self.complete,
            "records": [record.as_payload() for record in self.records],
            "transforms": [transform.as_payload() for transform in self.transforms],
        }


def _logical(path: Path) -> str:
    return _logical_path(path)


def _write_json_deterministic(path: Path, data: dict[str, Any]) -> None:
    """Exactly ``la_fires.py::write_json``: sorted keys, indent 2, no newline."""

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _effective_variable(variable: VariableSpec, spec: SourceSpec) -> VariableSpec:
    """Merge per-source expected-shape overrides over the variable contract (P2).

    Variable checks were calibrated against one upstream's schema (la2025
    DINS); a source serving the same variable under a different attribute
    layout declares its own contract in the catalog, and that declaration is
    what the machine verifies.
    """

    if not spec.checks:
        return variable
    return VariableSpec(
        name=variable.name,
        description=variable.description,
        eval_only=variable.eval_only,
        checks={**dict(variable.checks), **dict(spec.checks)},
    )


def _upstream_version_published(spec: SourceSpec, upstream: UpstreamProvenance) -> datetime | None:
    """Per-fetch publication datetime a connector proved from upstream metadata.

    Only revisioned sources may carry one (the temporal law's per-fetch lane,
    ADR-002 decision 3); an unparseable value is treated as absent, never
    guessed at.
    """

    if spec.temporal.model != "revisioned":
        return None
    raw = upstream.extra.get("version_published")
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(str(raw))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed


def _guard_staging(staging: Path) -> None:
    data_root = (receipts.PROJECT_ROOT / "data").resolve()
    resolved = staging.resolve()
    if resolved == data_root or data_root in resolved.parents:
        raise ExecutorError(
            f"staging {staging} resolves inside the locked data/ tree; "
            "the executor writes staging only (lock_pack promotes)"
        )


# ---------------------------------------------------------------------------
# Per-protocol operations
# ---------------------------------------------------------------------------

def _fetch_entry(
    entry: PlanEntry, spec: SourceSpec, out_path: Path, client: Any
) -> UpstreamProvenance:
    endpoint_params = dict(entry.endpoint_params) or None
    fetch = entry.fetch

    if spec.protocol == "arcgis_feature":
        data = arcgis.fetch_all_features(
            spec,
            client,
            where=str(fetch["where"]),
            params=endpoint_params,
            out_fields=str(fetch.get("out_fields", "*")),
        )
        metadata = data.get("metadata", {})
        # The retrieval timestamp is provenance, not data: it moves to the
        # receipt so an unchanged upstream yields identical bytes.
        retrieved_at = metadata.pop("retrieved_at", None) or _now_utc()
        _write_json_deterministic(out_path, data)
        return UpstreamProvenance(
            source_id=spec.source_id,
            urls=(spec.render_endpoint(endpoint_params),),
            retrieved_at=retrieved_at,
            license=spec.license,
            extra={
                "where": str(fetch["where"]),
                "reported_count": metadata.get("reported_count"),
                "downloaded_count": metadata.get("downloaded_count"),
            },
        )

    if spec.protocol == "arcgis_image":
        content, record = arcgis.export_image(
            spec,
            client,
            bbox_wgs84=entry.request.bbox,
            params=endpoint_params,
            cell_size_m=int(fetch["cell_size_m"]),
            pixel_type=(None if fetch.get("pixel_type") is None else str(fetch["pixel_type"])),
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(content)
        return UpstreamProvenance(
            source_id=spec.source_id,
            urls=(f"{spec.render_endpoint(endpoint_params).rstrip('/')}/exportImage",),
            retrieved_at=_now_utc(),
            license=spec.license,
            extra=record,
        )

    if spec.protocol == "http_get":
        prepared = http_tile.build_get(spec, endpoint_params, query=fetch.get("query"))
        record = http_tile.download(prepared, client, out_path)
        if "error" in record:
            raise ConnectorError(f"{prepared.url}: {record['error']}")
        return UpstreamProvenance(
            source_id=spec.source_id,
            urls=(prepared.url,),
            retrieved_at=_now_utc(),
            license=spec.license,
            extra={"http_status": record["http_status"], "bytes": record["bytes"]},
        )

    if spec.protocol == "http_post_form":
        form = {str(k): str(v) for k, v in dict(fetch["form"]).items()}
        prepared = [
            http_tile.build_post_form(spec, form, endpoint_url=url)
            for url in http_tile.candidate_urls(spec, endpoint_params)
        ]
        request, response = http_tile.execute_with_failover(prepared, client)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(response.content)
        return UpstreamProvenance(
            source_id=spec.source_id,
            urls=(request.url,),
            retrieved_at=_now_utc(),
            license=spec.license,
            extra={"http_status": response.status_code},
        )

    if spec.protocol == "stac_search":
        record = stac.fetch_ndvi(
            spec, bbox=entry.request.bbox, fetch=fetch, out_path=out_path
        )
        return UpstreamProvenance(
            source_id=spec.source_id,
            urls=(record.pop("endpoint"),),
            retrieved_at=_now_utc(),
            license=spec.license,
            upstream_version=",".join(record.get("items_selected", [])),
            extra=record,
        )

    raise ConnectorError(f"protocol {spec.protocol!r} has no executor operation")


# ---------------------------------------------------------------------------
# Staging receipts + resume
# ---------------------------------------------------------------------------

def _stage_receipt_path(staging: Path, request_id: str) -> Path:
    return staging / RECEIPTS_DIRNAME / f"{request_id}.fetch.json"


def _write_stage_receipt(
    path: Path, result: FetchResult, checks: tuple[CheckResult, ...], status: EntryStatus
) -> None:
    receipt = {
        "kind": "acquisition_fetch_result",
        "status": status,
        "generated_at": receipts.generated_at(),
        "git_commit": receipts.git_commit(),
        "command": receipts.command_line(),
        "environment": receipts.environment_fingerprint(),
        **result.receipt_payload(),
        "checks": [check.as_payload() for check in checks],
    }
    receipts.write_receipt(path, receipt)


def _resume_result(
    entry: PlanEntry, staging: Path, outputs_abs: list[Path]
) -> FetchResult | None:
    """Rebuild a FetchResult from the staged receipt iff every byte still matches."""

    receipt_path = _stage_receipt_path(staging, entry.request_id)
    if not receipt_path.exists() or not all(path.is_file() for path in outputs_abs):
        return None
    try:
        receipt = receipts.load_receipt(receipt_path)
        recorded = {entry_["path"]: entry_["sha256"] for entry_ in receipt["files"]}
        upstream_payload = receipt["upstream"]
        temporal_class = receipt["temporal_class"]
        recorded_request = receipt["request"]
    except (json.JSONDecodeError, KeyError, TypeError):
        return None
    # A staged receipt only satisfies the CURRENT plan entry: if the plan's
    # request changed (new where-clause, out_fields, window...), the staged
    # bytes answer a different question and must be refetched (P2 drill fix).
    current_request = json.loads(json.dumps(entry.request.as_payload()))
    if recorded_request != current_request:
        return None
    actual = {_logical(path): receipts.sha256_file(path) for path in outputs_abs}
    if actual != recorded:
        return None
    upstream = UpstreamProvenance(
        source_id=upstream_payload["source_id"],
        urls=tuple(upstream_payload["urls"]),
        retrieved_at=upstream_payload["retrieved_at"],
        license=upstream_payload["license"],
        upstream_version=upstream_payload.get("upstream_version"),
        extra=upstream_payload.get("extra", {}),
    )
    return FetchResult(
        request=entry.request,
        files=tuple(outputs_abs),
        sha256=actual,
        upstream=upstream,
        temporal_class=temporal_class,
    )


# ---------------------------------------------------------------------------
# run_plan
# ---------------------------------------------------------------------------

def run_plan(
    plan: Plan,
    staging: Path,
    *,
    client: Any,
    catalog: Catalog | None = None,
    resume: bool = True,
) -> AcquisitionReport:
    """Execute every plan entry into staging; never touch ``data/``."""

    _guard_staging(staging)
    catalog = catalog or load_catalog()
    staging.mkdir(parents=True, exist_ok=True)

    records: list[ExecutionRecord] = []
    for entry in plan.entries:
        spec = catalog.source(entry.request.source_id)
        variable = catalog.variables[entry.request.variable]
        outputs_abs = [staging / out for out in entry.outputs]

        result: FetchResult | None = None
        status: EntryStatus = "fetched"
        if resume:
            result = _resume_result(entry, staging, outputs_abs)
            if result is not None:
                status = "resumed"

        if result is None:
            try:
                upstream = _fetch_entry(entry, spec, outputs_abs[0], client)
            except (SourceUnavailable, ConnectorError) as exc:
                records.append(
                    ExecutionRecord(
                        request_id=entry.request_id,
                        status="unfilled",
                        outputs=entry.outputs,
                        result=None,
                        checks=(),
                        error=f"{type(exc).__name__}: {exc}",
                    )
                )
                continue
            temporal_class = compute_temporal_class(
                spec.temporal,
                data_window=entry.request.time_window,
                event_start=plan.event_window[0],
                event_end=plan.event_window[1],
                version_published=_upstream_version_published(spec, upstream),
            )
            result = fetch_result_from_files(
                entry.request, tuple(outputs_abs), upstream, temporal_class
            )

        checks = verify_result(result, _effective_variable(variable, spec))
        _write_stage_receipt(_stage_receipt_path(staging, entry.request_id), result, checks, status)
        records.append(
            ExecutionRecord(
                request_id=entry.request_id,
                status=status,
                outputs=entry.outputs,
                result=result,
                checks=checks,
            )
        )

    by_id = {record.request_id: record for record in records}
    transform_records = [
        _run_transform(transform, plan, by_id.get(transform.source_request_id), staging)
        for transform in plan.transforms
    ]

    return AcquisitionReport(
        plan=plan,
        staging=staging,
        records=tuple(records),
        transforms=tuple(transform_records),
    )


def _run_transform(
    transform: TransformSpec,
    plan: Plan,
    source_record: ExecutionRecord | None,
    staging: Path,
) -> TransformRecord:
    if source_record is None or source_record.result is None:
        return TransformRecord(
            transform_id=transform.transform_id,
            kind=transform.kind,
            source_request_id=transform.source_request_id,
            output=transform.output,
            status="skipped",
            error=f"source request {transform.source_request_id!r} is unfilled",
        )
    source_entry = plan.entry(transform.source_request_id)
    input_path = staging / source_entry.outputs[0]
    output_path = staging / transform.output
    try:
        report = transforms_mod.TRANSFORMS[transform.kind](
            input_path,
            output_path,
            bbox=source_entry.request.bbox,
            params=transform.params,
        )
    except transforms_mod.TransformError as exc:
        return TransformRecord(
            transform_id=transform.transform_id,
            kind=transform.kind,
            source_request_id=transform.source_request_id,
            output=transform.output,
            status="skipped",
            error=str(exc),
        )
    record = TransformRecord(
        transform_id=transform.transform_id,
        kind=transform.kind,
        source_request_id=transform.source_request_id,
        output=transform.output,
        status="derived",
        sha256=receipts.sha256_file(output_path),
        input_sha256=source_record.result.sha256[_logical(input_path)],
        report=report,
    )
    receipts.write_receipt(
        staging / RECEIPTS_DIRNAME / f"{transform.transform_id}.transform.json",
        {
            "kind": "acquisition_transform",
            "generated_at": receipts.generated_at(),
            "git_commit": receipts.git_commit(),
            **record.as_payload(),
        },
    )
    return record
