# Architecture Decision Records (ADRs)

An ADR captures a significant, hard-to-reverse architectural decision for this repository — the choice made, the context that forced it, and the alternatives explicitly rejected — so future readers (human or agent) can understand why the repo is shaped the way it is. Each ADR is immutable once accepted; the record is a historical account, not a living document — with exactly one carve-out: the **Implementation status ledger**. Each accepted ADR carries a dated "Implementation status" section recording which decisions are real versus deferred/blocked, and that section (and only that section) may be updated after acceptance, because an honest real-vs-deferred ledger is worthless if frozen at acceptance time. The decisions, context, and rejected alternatives above it remain immutable.

## Index

- [ADR-001: The repository is a measurement lab — spine and leaves](ADR-001-spine-and-leaves.md)
- [ADR-002: The acquisition spine — plans, connectors, receipts](ADR-002-acquisition-spine.md)

## Process

ADRs are accepted by founder decision. Once accepted, an ADR is never edited in place — it is changed only by a later ADR that supersedes it (and references the one it replaces). The single exception is the Implementation status ledger described above: updating that section to keep the real-vs-deferred record honest is the one permitted post-acceptance mutation.
