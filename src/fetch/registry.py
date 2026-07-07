"""Load and query the git-versioned Source Registry (ADR-002 decision 4).

The catalog is plain data under ``src/fetch/catalog/``: ``variables.yaml``
names the canonical variables, ``sources.yaml`` registers every source with
its endpoint template, license, temporal model, and negative-control spec.
Loading validates the whole catalog; a malformed entry fails loudly rather
than becoming a silent hole in provenance.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping

import yaml

from src.fetch.types import SourceSpec, TemporalSpec, VariableSpec

CATALOG_DIR = Path(__file__).resolve().parent / "catalog"

# Connectors that exist in src/fetch/connectors/ today. Catalog entries may
# declare a not-yet-built connector only with status: registered_only.
# stac landed in P2 (ADR-002 decision 8) with the marshall2021 drill.
AVAILABLE_CONNECTORS = frozenset({"arcgis", "http_tile", "file_drop", "stac"})
KNOWN_CONNECTORS = AVAILABLE_CONNECTORS


class CatalogError(ValueError):
    """The catalog on disk violates the registry contract."""


@dataclass(frozen=True)
class Catalog:
    variables: Mapping[str, VariableSpec]
    sources: Mapping[str, SourceSpec]

    def sources_for(self, variable: str) -> list[SourceSpec]:
        if variable not in self.variables:
            raise CatalogError(f"unknown variable {variable!r}; not in variables.yaml")
        return [spec for spec in self.sources.values() if variable in spec.variables]

    def source(self, source_id: str) -> SourceSpec:
        try:
            return self.sources[source_id]
        except KeyError:
            raise CatalogError(f"unknown source {source_id!r}; not in sources.yaml") from None


def load_catalog(catalog_dir: Path = CATALOG_DIR) -> Catalog:
    variables = _load_variables(catalog_dir / "variables.yaml")
    sources = _load_sources(catalog_dir / "sources.yaml", variables)
    return Catalog(variables=variables, sources=sources)


def _load_yaml_mapping(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not data:
        raise CatalogError(f"{path.name}: expected a non-empty mapping at top level")
    return data


def _load_variables(path: Path) -> dict[str, VariableSpec]:
    variables: dict[str, VariableSpec] = {}
    for name, body in _load_yaml_mapping(path).items():
        if not isinstance(body, dict):
            raise CatalogError(f"variables.yaml: {name}: expected a mapping")
        try:
            variables[name] = VariableSpec(
                name=name,
                description=str(body.get("description", "")).strip(),
                eval_only=bool(body.get("eval_only", False)),
                checks=body.get("checks", {}),
            )
        except ValueError as exc:
            raise CatalogError(f"variables.yaml: {exc}") from exc
        unknown = set(body) - {"description", "eval_only", "checks"}
        if unknown:
            raise CatalogError(f"variables.yaml: {name}: unknown keys {sorted(unknown)}")
    return variables


_SOURCE_KEYS = {
    "name",
    "connector",
    "protocol",
    "endpoint",
    "endpoint_params",
    "mirrors",
    "variables",
    "license",
    "temporal",
    "negative_control",
    "replayable",
    "role",
    "status",
    "harvested_from",
    "notes",
    "checks",
}
_REQUIRED_SOURCE_KEYS = {
    "name",
    "connector",
    "protocol",
    "endpoint",
    "variables",
    "license",
    "temporal",
    "negative_control",
    "replayable",
}


def _load_sources(path: Path, variables: Mapping[str, VariableSpec]) -> dict[str, SourceSpec]:
    sources: dict[str, SourceSpec] = {}
    for source_id, body in _load_yaml_mapping(path).items():
        if not isinstance(body, dict):
            raise CatalogError(f"sources.yaml: {source_id}: expected a mapping")
        missing = _REQUIRED_SOURCE_KEYS - set(body)
        if missing:
            raise CatalogError(f"sources.yaml: {source_id}: missing keys {sorted(missing)}")
        unknown = set(body) - _SOURCE_KEYS
        if unknown:
            raise CatalogError(f"sources.yaml: {source_id}: unknown keys {sorted(unknown)}")

        try:
            spec = SourceSpec(
                source_id=source_id,
                name=str(body["name"]).strip(),
                connector=str(body["connector"]),
                protocol=str(body["protocol"]),
                endpoint=str(body["endpoint"]),
                variables=tuple(body["variables"]),
                license=str(body["license"]).strip(),
                temporal=_parse_temporal(source_id, body["temporal"]),
                negative_control=body["negative_control"],
                replayable=bool(body["replayable"]),
                role=body.get("role", "data"),
                status=body.get("status", "harvested"),
                endpoint_params=body.get("endpoint_params", {}),
                mirrors=tuple(body.get("mirrors", ())),
                harvested_from=tuple(body.get("harvested_from", ())),
                notes=str(body.get("notes", "")).strip(),
                checks=body.get("checks", {}),
            )
        except ValueError as exc:
            raise CatalogError(f"sources.yaml: {exc}") from exc

        _validate_source(spec, variables)
        sources[source_id] = spec
    return sources


def _parse_temporal(source_id: str, body: Any) -> TemporalSpec:
    if not isinstance(body, dict) or "model" not in body:
        raise CatalogError(f"sources.yaml: {source_id}: temporal needs a model")
    unknown = set(body) - {"model", "publication_lag_hours", "version_published"}
    if unknown:
        raise CatalogError(f"sources.yaml: {source_id}: unknown temporal keys {sorted(unknown)}")
    lag = body.get("publication_lag_hours")
    version = body.get("version_published")
    try:
        return TemporalSpec(
            model=body["model"],
            publication_lag_hours=None if lag is None else float(lag),
            version_published=None if version is None else datetime.fromisoformat(str(version)),
        )
    except ValueError as exc:
        raise CatalogError(f"sources.yaml: {source_id}: {exc}") from exc


def _validate_source(spec: SourceSpec, variables: Mapping[str, VariableSpec]) -> None:
    if spec.connector not in KNOWN_CONNECTORS:
        raise CatalogError(
            f"sources.yaml: {spec.source_id}: unknown connector {spec.connector!r}; "
            f"known: {sorted(KNOWN_CONNECTORS)}"
        )
    if spec.connector not in AVAILABLE_CONNECTORS and spec.status != "registered_only":
        raise CatalogError(
            f"sources.yaml: {spec.source_id}: connector {spec.connector!r} is not built yet; "
            "the entry must carry status: registered_only"
        )
    if not spec.endpoint.startswith("https://"):
        raise CatalogError(f"sources.yaml: {spec.source_id}: endpoint must be https")
    for mirror in spec.mirrors:
        if not mirror.startswith("https://"):
            raise CatalogError(f"sources.yaml: {spec.source_id}: mirror must be https: {mirror}")
    unknown_variables = set(spec.variables) - set(variables)
    if unknown_variables:
        raise CatalogError(
            f"sources.yaml: {spec.source_id}: variables not in variables.yaml: "
            f"{sorted(unknown_variables)}"
        )
    for script in spec.harvested_from:
        # Active one-offs live under scripts/; retired ones under attic/
        # (e.g. the smoke-exposure pair, per its POSTMORTEM.md); experiment
        # leaves under experiments/ (ADR-001 M3 moved the public-model audit
        # there after usfs_wrc_live was harvested from it).
        if not script.startswith(("scripts/", "attic/", "experiments/")):
            raise CatalogError(
                f"sources.yaml: {spec.source_id}: harvested_from must cite scripts/, "
                f"attic/ or experiments/ paths, got {script!r}"
            )
