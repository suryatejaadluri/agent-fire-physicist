"""Deterministic connectors (ADR-002 decisions 1 and 8): transport only.

Each module wraps the fetch logic extracted from a proven script under
``scripts/acquire/`` — extracted, never imported (ADR-001 decision 4). No
connector holds an event-specific value: bounding boxes, dates, and
where-clauses arrive through the ``FetchRequest``/plan layer. Request
building is pure and unit-testable offline; execution takes an injected
HTTP client so tests never touch the network.
"""

from __future__ import annotations


class ConnectorError(RuntimeError):
    """The upstream answered, but with something the transport must refuse."""


class SourceUnavailable(ConnectorError):
    """Every candidate endpoint for a source failed (typed, per ADR-002 design)."""
