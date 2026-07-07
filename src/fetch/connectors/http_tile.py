"""Templated-HTTP connector: GET (whole file or byte range) and form POST.

Transport extracted from four proven scripts:

* ``scripts/acquire/download_dem_3dep.py`` — templated S3 tile GET.
* ``attic/smoke-exposure/fetch_hms_smoke.py`` — date-keyed archive GET.
* ``attic/smoke-exposure/fetch_hrrr_smoke_la2025.py`` — GRIB-index byte-range
  subset reads with bounded retries.
* ``scripts/acquire/download_osm.py`` — form-POST with mirror failover.

URLs are only ever rendered from a registered source's endpoint template
(``SourceSpec.render_endpoint``); a free-form URL never reaches the wire.
"""

from __future__ import annotations

import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

from src import receipts
from src.fetch.connectors import ConnectorError, SourceUnavailable
from src.fetch.types import SourceSpec

# Bounded retries per URL, harvested from fetch_hrrr_smoke_la2025.py.
FETCH_ATTEMPTS = 3


@dataclass(frozen=True)
class PreparedRequest:
    """A fully-built HTTP request; execution is a separate, injectable step."""

    method: str
    url: str
    headers: Mapping[str, str] = field(default_factory=dict)
    query: Mapping[str, Any] = field(default_factory=dict)
    content: bytes | None = None


def build_get(
    spec: SourceSpec,
    params: Mapping[str, str] | None = None,
    *,
    query: Mapping[str, Any] | None = None,
) -> PreparedRequest:
    """GET the URL rendered from the source's endpoint template."""

    return PreparedRequest(method="GET", url=spec.render_endpoint(params), query=query or {})


def build_range_get(
    spec: SourceSpec,
    params: Mapping[str, str] | None,
    *,
    start: int,
    end_inclusive: int | None,
) -> PreparedRequest:
    """Byte-range GET; an open end means the range runs to end of file."""

    if start < 0 or (end_inclusive is not None and end_inclusive < start):
        raise ConnectorError(f"invalid byte range: start={start} end={end_inclusive}")
    range_header = f"bytes={start}-" if end_inclusive is None else f"bytes={start}-{end_inclusive}"
    return PreparedRequest(
        method="GET",
        url=spec.render_endpoint(params),
        headers={"Range": range_header},
    )


def build_idx_get(spec: SourceSpec, params: Mapping[str, str] | None = None) -> PreparedRequest:
    """GET the GRIB sidecar index (``<key>.idx``) for an archive object."""

    return PreparedRequest(method="GET", url=spec.render_endpoint(params) + ".idx")


def grib_idx_byte_range(idx_text: str, token: str) -> tuple[int, int | None]:
    """Locate one GRIB message's byte range from a ``.idx`` file.

    Exactly one index line may carry ``token``; zero or many is a refusal,
    not a guess. A ``None`` end means the message is the file's final one and
    the range request is open-ended.
    """

    lines = [line for line in idx_text.splitlines() if line.strip()]
    hits = [i for i, line in enumerate(lines) if token in line]
    if len(hits) != 1:
        raise ConnectorError(f"expected exactly one {token!r} idx entry, found {len(hits)}")
    position = hits[0]
    start = int(lines[position].split(":")[1])
    if position + 1 < len(lines):
        return start, int(lines[position + 1].split(":")[1]) - 1
    return start, None


def build_post_form(
    spec: SourceSpec,
    form: Mapping[str, str],
    *,
    endpoint_url: str | None = None,
) -> PreparedRequest:
    """Form POST (the Overpass pattern); body is urlencoded exactly as the script did."""

    url = endpoint_url if endpoint_url is not None else spec.render_endpoint(None)
    if endpoint_url is not None and endpoint_url not in candidate_urls(spec):
        raise ConnectorError(f"URL not derived from source {spec.source_id!r}: {endpoint_url}")
    return PreparedRequest(
        method="POST",
        url=url,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        content=urllib.parse.urlencode(dict(form)).encode(),
    )


def candidate_urls(spec: SourceSpec, params: Mapping[str, str] | None = None) -> list[str]:
    """Primary endpoint first, then registered mirrors (download_osm.py failover order)."""

    return [spec.render_endpoint(params), *spec.mirrors]


def execute(request: PreparedRequest, client: Any, *, attempts: int = FETCH_ATTEMPTS) -> Any:
    """Run one prepared request with bounded retries; return the client response."""

    last_error: Exception | None = None
    for _ in range(attempts):
        try:
            return client.request(
                request.method,
                request.url,
                headers=dict(request.headers),
                params=dict(request.query) or None,
                content=request.content,
            )
        except Exception as exc:  # noqa: BLE001 - retried, then surfaced as typed failure
            last_error = exc
    raise SourceUnavailable(f"{request.url}: {type(last_error).__name__}: {last_error}")


def execute_with_failover(
    prepared: list[PreparedRequest],
    client: Any,
    *,
    attempts: int = FETCH_ATTEMPTS,
) -> tuple[PreparedRequest, Any]:
    """Try each prepared request in order until one answers 2xx."""

    failures: list[str] = []
    for request in prepared:
        try:
            response = execute(request, client, attempts=attempts)
        except SourceUnavailable as exc:
            failures.append(str(exc))
            continue
        if 200 <= response.status_code < 300:
            return request, response
        failures.append(f"{request.url}: HTTP {response.status_code}")
    raise SourceUnavailable("; ".join(failures))


def download(
    request: PreparedRequest,
    client: Any,
    dest: Path,
    *,
    accepted_statuses: tuple[int, ...] = (200, 206),
    attempts: int = FETCH_ATTEMPTS,
) -> dict[str, Any]:
    """Execute and write bytes to ``dest``; hash at write time (design B trust row 1)."""

    response = execute(request, client, attempts=attempts)
    record: dict[str, Any] = {"url": request.url, "http_status": response.status_code}
    if response.status_code not in accepted_statuses:
        record["error"] = f"HTTP {response.status_code}"
        return record
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(response.content)
    record["path"] = str(dest)
    record["bytes"] = dest.stat().st_size
    record["sha256"] = receipts.sha256_file(dest)
    return record
