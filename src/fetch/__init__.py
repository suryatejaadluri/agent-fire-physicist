"""The acquisition spine (ADR-002): plans, connectors, receipts.

P0 harvest scope: typed contracts (``types``), the git-versioned source
catalog (``catalog/`` + ``registry``), and deterministic connectors whose
transport logic is extracted from the proven ``scripts/acquire/*`` one-offs.
The executor/pack/verify layers land in P1 (ADR-002 phasing); nothing in this
package writes into locked data areas.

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
