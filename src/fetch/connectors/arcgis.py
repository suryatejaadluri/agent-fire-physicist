"""ArcGIS connector: FeatureServer paged queries and ImageServer exports.

Transport extracted from two proven scripts:

* ``scripts/acquire/la_fires.py`` — layer info, count-then-page feature
  queries (``query_all_features``), and ``exportImage`` with bbox
  reprojection into the service CRS (``export_image_server``).
* ``scripts/acquire/fetch_irwin_campfire.py`` — bounded feature queries
  against candidate service layers (``query_arcgis``).

Event knowledge (where-clauses, bounding boxes, record caps) arrives from
the request layer; nothing here names a fire.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Mapping

from src.fetch.connectors import ConnectorError
from src.fetch.connectors.http_tile import PreparedRequest, execute
from src.fetch.types import SourceSpec

# ImageServer export dimension cap, harvested from la_fires.py.
MAX_EXPORT_PIXELS = 8000
DEFAULT_MAX_RECORDS = 2000


def raise_on_arcgis_error(payload: Mapping[str, Any], url: str) -> None:
    """ArcGIS reports errors inside an HTTP-200 body; refuse them explicitly."""

    if "error" in payload:
        raise ConnectorError(f"ArcGIS error from {url}: {payload['error']}")


def build_layer_info(spec: SourceSpec, params: Mapping[str, str] | None = None) -> PreparedRequest:
    return PreparedRequest(method="GET", url=spec.render_endpoint(params), query={"f": "json"})


def build_count_query(
    spec: SourceSpec,
    params: Mapping[str, str] | None,
    *,
    where: str,
) -> PreparedRequest:
    return PreparedRequest(
        method="GET",
        url=f"{spec.render_endpoint(params).rstrip('/')}/query",
        query={"f": "json", "where": where, "returnCountOnly": "true"},
    )


def page_query_params(
    *,
    where: str,
    total: int,
    max_records: int,
    object_id_field: str,
    out_fields: str = "*",
    out_sr: int = 4326,
) -> list[dict[str, Any]]:
    """The paged-query parameter sets ``query_all_features`` walks through."""

    if total < 0 or max_records <= 0:
        raise ConnectorError(f"invalid paging: total={total} max_records={max_records}")
    return [
        {
            "f": "geojson",
            "where": where,
            "outFields": out_fields,
            "returnGeometry": "true",
            "outSR": out_sr,
            "orderByFields": object_id_field,
            "resultOffset": offset,
            "resultRecordCount": max_records,
        }
        for offset in range(0, total, max_records)
    ]


def build_feature_query(
    spec: SourceSpec,
    params: Mapping[str, str] | None,
    query: Mapping[str, Any],
) -> PreparedRequest:
    return PreparedRequest(
        method="GET",
        url=f"{spec.render_endpoint(params).rstrip('/')}/query",
        query=dict(query),
    )


def build_export_image_query(
    service_info: Mapping[str, Any],
    bbox_wgs84: tuple[float, float, float, float],
    *,
    cell_size_m: int = 30,
    pixel_type: str | None = None,
) -> dict[str, Any]:
    """The ``exportImage`` parameters, from the service's own spatial reference.

    Reprojects the WGS84 bbox into the service CRS and sizes the export at
    ``cell_size_m`` with the 8000-pixel cap. Parameter construction follows
    ``la_fires.py::export_image_server`` EXCEPT the bbox reprojection — a
    deliberate divergence: the harvested script transformed only the SW and
    NE corners, which in a conic service CRS (EPSG:5070) clips the NW/SE
    corners of the requested rectangle (the la2025 plan bboxes lose ~5.3 km
    on both Y edges for Eaton, ~7.5 km for Palisades). The service-CRS bbox
    is now the densified envelope of the whole WGS84 rectangle
    (expand-to-cover, never clip), so exports acquired through this
    connector fully contain the requested extent.
    """

    from pyproj import Transformer

    sr = (service_info.get("extent") or {}).get("spatialReference") or {}
    wkid = sr.get("latestWkid") or sr.get("wkid")
    if not wkid:
        raise ConnectorError(f"image service lacks a spatial reference: {service_info.get('name')}")

    transformer = Transformer.from_crs("EPSG:4326", f"EPSG:{wkid}", always_xy=True)
    left, bottom, right, top = transformer.transform_bounds(*bbox_wgs84, densify_pts=21)
    width = max(1, min(MAX_EXPORT_PIXELS, int(math.ceil((right - left) / cell_size_m))))
    height = max(1, min(MAX_EXPORT_PIXELS, int(math.ceil((top - bottom) / cell_size_m))))
    query: dict[str, Any] = {
        "f": "image",
        "bbox": f"{left},{bottom},{right},{top}",
        "bboxSR": wkid,
        "imageSR": wkid,
        "size": f"{width},{height}",
        "format": "tiff",
        "noDataInterpretation": "esriNoDataMatchAny",
    }
    if pixel_type:
        query["pixelType"] = pixel_type
    return query


def build_export_image(
    spec: SourceSpec,
    params: Mapping[str, str] | None,
    query: Mapping[str, Any],
) -> PreparedRequest:
    return PreparedRequest(
        method="GET",
        url=f"{spec.render_endpoint(params).rstrip('/')}/exportImage",
        query=dict(query),
    )


def _get_json(request: PreparedRequest, client: Any) -> dict[str, Any]:
    response = execute(request, client)
    if response.status_code != 200:
        raise ConnectorError(f"{request.url}: HTTP {response.status_code}")
    payload = response.json()
    raise_on_arcgis_error(payload, request.url)
    return payload


def layer_info(
    spec: SourceSpec,
    client: Any,
    params: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    return _get_json(build_layer_info(spec, params), client)


def fetch_all_features(
    spec: SourceSpec,
    client: Any,
    *,
    where: str,
    params: Mapping[str, str] | None = None,
    out_fields: str = "*",
) -> dict[str, Any]:
    """Count-then-page every matching feature into one GeoJSON FeatureCollection.

    Pagination, ordering, and the metadata block mirror
    ``la_fires.py::query_all_features`` exactly.
    """

    info = layer_info(spec, client, params)
    max_records = int(info.get("maxRecordCount") or DEFAULT_MAX_RECORDS)
    object_id_field = info.get("objectIdField") or info.get("objectIdFieldName") or "OBJECTID"
    count_payload = _get_json(build_count_query(spec, params, where=where), client)
    total = int(count_payload.get("count") or 0)

    features: list[dict[str, Any]] = []
    for page in page_query_params(
        where=where,
        total=total,
        max_records=max_records,
        object_id_field=object_id_field,
        out_fields=out_fields,
    ):
        payload = _get_json(build_feature_query(spec, params, page), client)
        features.extend(payload.get("features", []))

    # metadata.fields must describe what this fetch DELIVERS: with a
    # restricted out_fields the full layer schema would make the post-fire
    # token scan judge fields that never left the server (P2 drill fix —
    # la_fires.py only ever fetched "*", so the restricted path is new).
    layer_fields = [f.get("name") for f in info.get("fields", [])]
    if out_fields.strip() != "*":
        requested = {name.strip() for name in out_fields.split(",") if name.strip()}
        layer_fields = [name for name in layer_fields if name in requested]

    return {
        "type": "FeatureCollection",
        "features": features,
        "metadata": {
            "source_url": spec.render_endpoint(params),
            "where": where,
            "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "reported_count": total,
            "downloaded_count": len(features),
            "fields": layer_fields,
        },
    }


def export_image(
    spec: SourceSpec,
    client: Any,
    *,
    bbox_wgs84: tuple[float, float, float, float],
    params: Mapping[str, str] | None = None,
    cell_size_m: int = 30,
    pixel_type: str | None = None,
) -> tuple[bytes, dict[str, Any]]:
    """Export a raster window; refuse JSON-disguised errors (la_fires.py check)."""

    info = layer_info(spec, client, params)
    query = build_export_image_query(
        info, bbox_wgs84, cell_size_m=cell_size_m, pixel_type=pixel_type
    )
    request = build_export_image(spec, params, query)
    response = execute(request, client)
    if response.status_code != 200:
        raise ConnectorError(f"{request.url}: HTTP {response.status_code}")
    content_type = response.headers.get("content-type", "")
    if "json" in content_type.lower():
        raise ConnectorError(f"image export returned JSON error: {response.text[:500]}")
    record = {
        "source_url": spec.render_endpoint(params),
        "service_name": info.get("name"),
        "bbox_wgs84": list(bbox_wgs84),
        "bbox_service_crs": query["bbox"],
        "service_wkid": query["bboxSR"],
        "size": query["size"],
        "nodata_note": "Preserve service nodata; do not recode missing coverage to zero.",
    }
    return response.content, record
