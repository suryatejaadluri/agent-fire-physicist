# Session Log: GIS Entity Matching Research & Data Linkage Audit

**Date:** 2026-04-09
**Agent:** GIS Analyst
**Duration:** ~15 minutes

## What Was Asked

Two parallel tasks:
1. Deep web research on GIS entity matching and spatial join best practices for building-level record linkage
2. Audit how every dataset in our project connects to others, including actual match rate testing

## What Was Found

### Web Research Findings
- **APN (Assessor Parcel Number)** is the best deterministic join key for building data in the US. Covers nearly all taxable property.
- **Overture Maps GERS** (launched June 2025) provides universal building IDs for 2.6B buildings using IoU-based footprint matching.
- **Splink** is the leading open-source probabilistic record linkage library (Fellegi-Sunter model, used by UK government, Homes England matched 30M records).
- **CAL FIRE DINS** adds parcel data (APN, site_address) via post-collection spatial join -- not field-collected.
- **NSI** places structures at census-block centroids when no better data exists -- explains our poor 46.6% match rate.
- **Address normalization** requires parsing with `usaddress` or `libpostal` before matching -- raw string comparison fails.
- **Placekey** provides universal place IDs but is more oriented toward commercial POIs.

### Data Audit Findings (Mac Mini)

| Join Pair | Method | Match Rate | Status |
|---|---|---|---|
| DINS -> Fire Perimeter | Spatial contains | 96.8% | In pipeline |
| DINS -> Parcels (APN) | 3-segment APN match | **98.1%** | In parcel_matching.py |
| DINS -> Parcels (spatial) | Point-in-polygon | ~100% (with 59% dup inflation) | Needs dedup |
| DINS -> MS Footprints | Nearest neighbor | 77.6% (<50m), 95.0% (<100m) | Validation only |
| DINS -> NSI | Nearest neighbor | 46.6% (<50m) | In gis_tools.py |
| DINS -> Address | String match | **0.0%** | BROKEN |
| DINS -> Rasters | Coordinate query | 97-100% | In gis_tools.py |

### Key Discoveries
1. **APN format mismatch**: DINS=15 chars (4 segments), Parcels=11 chars (3 segments). 4th segment is sub-parcel unit. Strip it for 98.1% match.
2. **Address matching is completely broken**: Different formats, 0% match. Needs parser-based normalization.
3. **MS Footprint many-to-one**: 55.6% of footprints serve multiple DINS buildings. Max 40 DINS per footprint.
4. **Spatial join boundary duplicates**: 37,548 results for 23,624 buildings (59% inflation).
5. **NSI placement is the root cause of poor matching**: Census-block centroids, not actual building locations.

## Decisions Made

1. Recommended **APN as primary join key** (98.1% coverage, deterministic)
2. Recommended **parcel-constrained matching** for MS footprints and NSI (match within same parcel only)
3. Recommended **usaddress** for address normalization
4. Recommended **splink** for future cross-source probabilistic matching
5. Flagged **Overture GERS** as future-proofing opportunity

## Outputs Created

1. `/docs/domain-knowledge/GIS_ENTITY_MATCHING_RESEARCH.md` -- comprehensive research document
2. Copy in Obsidian vault at `Second Brain/projects/virtual-ai-cat/`
3. Updated knowledge-base.md with entity matching section
4. Updated data-issues-registry.md with ISSUE-021 through ISSUE-024
5. Updated skills-log.md with gis-entity-matching skill

## Open Questions

1. Should we integrate Butte County assessor rolls for richer building attributes?
2. Is it worth downloading Overture Maps buildings for GERS IDs now, or wait until we need cross-fire generalization?
3. For the scoring prototype, should we fix the NSI match (parcel-mediated) or just accept 46.6% coverage for MVP?
4. The address matching fix (usaddress parsing) -- is this blocking anything right now?
