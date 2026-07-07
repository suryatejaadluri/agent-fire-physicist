"""The acquisition spine (ADR-002): plans, connectors, receipts.

P0 harvested the typed contracts (``types``), the git-versioned source
catalog (``catalog/`` + ``registry``), and deterministic connectors whose
transport logic is extracted from the proven ``scripts/acquire/*`` one-offs.
P1 adds the deterministic substrate: ``plan`` (the committed PLAN.yaml
contract), ``executor`` (staging-only, resumable ``run_plan``), ``verify``
(post-fetch checks; any FAIL blocks promotion), ``transforms`` (declared
deterministic derivations), and ``pack`` (``lock_pack`` — the only door into
``data/events/<event>/``).

Hard invariants (ADR-002 decisions 1 and 3):

* No AI in the byte path — everything here is deterministic code.
* ``temporal_class`` is computed from the source's declared temporal model,
  never asserted; anything unprovable degrades to evaluation-only.
* ``src/fetch`` imports nothing from ``scripts/`` (ADR-001 decision 4,
  machine-enforced) — connector logic was extracted, not imported.
"""

from src.fetch.types import (
    AcquisitionPlan,
    FetchRequest,
    FetchResult,
    SourceSpec,
    TemporalSpec,
    UpstreamProvenance,
    VariableSpec,
    compute_temporal_class,
    write_fetch_receipt,
)

__all__ = [
    "AcquisitionPlan",
    "FetchRequest",
    "FetchResult",
    "SourceSpec",
    "TemporalSpec",
    "UpstreamProvenance",
    "VariableSpec",
    "compute_temporal_class",
    "write_fetch_receipt",
]

# P1 substrate modules (imported lazily by callers to keep optional heavy
# dependencies — yaml, rasterio, shapely — out of the package import path):
# src.fetch.plan, src.fetch.executor, src.fetch.verify, src.fetch.transforms,
# src.fetch.pack.
