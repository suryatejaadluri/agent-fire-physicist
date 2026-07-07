# DISCOVERY — tubbs2017 (Tubbs Fire)

Scout draft (ADR-002 P3 demo), 2026-07-07. Every count and date below was
verified by a read-only discovery probe during this scout run; the exact
probe queries are listed under Probe receipts. Nothing was fetched — the
scout proposes, the executor (after review) disposes.

## Summary

The Tubbs Fire (2017-10-08 → 2017-10-31; ignition 2017-10-09 04:43Z near
Calistoga; 36,807 acres; urban conflagration into Santa Rosa) is coverable
for 7 of the brief's 8 variables from registered sources plus ONE proposed
source (the CAL FIRE statewide DINS master). Building footprints are a
BLOCKER: every reachable candidate is hindsight-contaminated for a 2017
event (details below), and the one clean candidate (2013 county LiDAR
outlines) has no verifiable programmatic distribution — proposed as
`registered_only` with a named unblock path.

Expected honesty headline for the pack: ZERO forecast_clean fragments. For a
2017 event acquired in 2026, only a revisioned source with a provable
pre-2017 publication date could classify forecast_clean, and no planned
source has one (contrast marshall2021, where Microsoft v2 footprints and the
NDVI production stamps predate the fire). The temporal law will say exactly
this on every receipt, and that is the correct answer, not a defect.

## Availability rationale

| request | expected_class | rationale |
|---|---|---|
| tubbs_dins | post_event_evaluation_only | eval_only variable by law (damage labels); live service, inspections happened after ignition by construction. 6,023 Tubbs records; destroyed 5,656 vs CAL FIRE's published 5,636 (+0.35%), see https://www.fire.ca.gov/incidents/2017/10/8/tubbs-fire-central-lnu-complex/ |
| tubbs_perimeter | post_event_evaluation_only | final GeoMAC perimeter (perimeterdatetime 2017-10-25T21:30Z, inside the event) republished later in the combined 2000-2018 archive whose publication date is unpinned (version_published null); slicing only, never an input |
| tubbs_dem | post_event_evaluation_only | live 3DEP mosaic — retrieval-time-only proof, conservative classification (terrain is time-stable in fact, but the law wants proof, not plausibility) |
| tubbs_tree_canopy | post_event_evaluation_only | NLCD TCC ImageServer serves the current edition; edition/publication unpinned (version_published null) |
| tubbs_fbfm40_lf2016 | post_event_evaluation_only | LF2016 Remap CONTENT is 2016 conditions (pre-fire) but the edition was published ~2019-2020 (post-event availability, unpinned) — content vintage is honest, availability is not provable pre-event; see https://landfire.gov |
| tubbs_ndvi_pre | post_event_evaluation_only | scenes SENSED pre-ignition (Sep 1 - Oct 7 2017, 5+ items under 20% cloud) but every product id carries a 2021-02-02 Collection-1 reprocessing stamp (e.g. S2B_MSIL2A_20171005T190229_R013_T10SEH_20210202T143038) — the connector reports that as version_published and the temporal law classifies it honestly |
| tubbs_wrc2024_bp | post_event_evaluation_only | WRC 2024 edition fuels include the 2017 Tubbs scar itself — hindsight-contaminated by construction; sensitivity lane only, auto-quarantined |
| tubbs_wrc2024_rps | post_event_evaluation_only | same as tubbs_wrc2024_bp |

## Candidates considered and rejected

**Damage labels**

- `calfire_dins_2025` (registered): REJECTED — its endpoint template only
  renders `DINS_2025_{Palisades|Eaton}_Public_View`; no 2017 incidents.
- Sonoma County per-parcel damage releases (county web viewers from 2017):
  REJECTED — the county apps were built ON the CAL FIRE DINS feed; the
  statewide master is the upstream, one hop closer to the source of truth.
- **CHOSEN instead**: `calfire_dins_postfire_master` (proposed in
  SOURCES.draft.yaml) — CAL FIRE's own statewide DINS master
  (item https://www.arcgis.com/home/item.html?id=994d3dc4569640caadbbc3198d5a3da1,
  owner `dins.CALFIRE`), same org and schema as the registered 2025 views.
  Verified: 6,023 Tubbs inspections; DAMAGE distribution Destroyed(>50%)
  5,656 / Affected 186 / Minor 75 / No Damage 74 / Major 32.

**Perimeter**

- `nifc_perimeter_history` (registered, live WFIGS views): REJECTED — WFIGS
  is authoritative for the modern era; for 2017 the frozen GeoMAC archive is
  the era-correct product and `revisioned`, not a mutating live view.
- `frap_fire_perimeters` (registered): NOT SELECTED as primary — viable
  cross-check, but one authoritative perimeter suffices for a pack and GeoMAC
  carries the federal `uniquefireidentifier`/`irwinid` keys.
- **CHOSEN**: `nifc_geomac_historic`, service
  `Historic_Geomac_Perimeters_Combined_2000_2018`, pinned by
  `uniquefireidentifier = '2017-CALNU-010045'` (irwinid
  2c61ff85-6daa-4958-ab36-7d84ddbda971; gisacres 36,807.5 matches the
  published 36,807). A name-LIKE probe returned TWO records — TUBBS 2017 CA
  and "Stubbs" 2018 AZ — re-proving the P2 lesson: pin identifiers, never
  match names.

**Building footprints — ALL candidates rejected (blocker)**

- `microsoft_us_building_footprints_v2` (registered): REJECTED — v2
  footprints were extracted from 2019-2020 imagery
  (https://github.com/microsoft/USBuildingFootprints). For Marshall (2021)
  that is pre-fire; for Tubbs (2017) it is REBUILD-ERA: Coffey Park was
  substantially rebuilt by 2019-2020, so the universe would contain rebuilt
  structures and omit destroyed-never-rebuilt ones — label leakage through
  the evaluation universe itself (variables.yaml bans post-fire vintage by
  construction).
- Microsoft v1 (2018 release, plausibly pre-fire imagery): REJECTED —
  hosting verified DEAD in the P2 drill (usbuildingdata blob 409,
  minedbuildings legacy paths 404; see the registered v2 entry's notes).
- FEMA/ORNL USA Structures
  (https://services2.arcgis.com/FiaPA4ga0iQKduv3/arcgis/rest/services/USA_Structures_View/FeatureServer):
  REJECTED as primary — MEASURED mixed vintage over the Tubbs bbox: 59,675
  footprints whose IMAGE_DATE distribution is 2015-06-24: 5,399 / 2015-09-18:
  56 / 2016-07-11: 7,523 / 2017-09-01: 21,769 / 2017-10-12: 1,378 (mid-fire)
  / 2018-06-11: 23,550. 39% of the universe is post-fire imagery: footprint
  presence would correlate with survival. Filtering to pre-ignition
  IMAGE_DATE leaves coverage holes spatially correlated with destruction —
  worse than absence, because it looks complete.
- **UNBLOCK PATH (proposed as registered_only)**:
  `sonoma_vegmap_building_outlines` — the Sonoma County Veg Map program's
  2013-LiDAR-derived building outlines (https://sonomavegmap.org), strictly
  pre-fire vintage by construction. No authoritative service/artifact URL
  verifiable from this network (arcgis.com searches surface only third-party
  mirrors), so it enters the draft as `registered_only`: pin the direct
  download URL or ingest a browser download via the file_drop lane with a
  provenance sidecar, then flip status.

**Fuel model**

- `landfire_fbfm40` (registered, LF2024): REJECTED — LF2024 disturbance
  history includes the 2017 Tubbs scar itself; using it would bake the
  answer into the fuels.
- LF 1.4.0 (the edition actually in force in October 2017): NOT PLANNABLE —
  https://lfps.usgs.gov/arcgis/rest/services serves nothing older than
  LF2016 (folders verified: LF2016/LF2020/LF2022/LF2023/LF2024/LF2025).
  Historic-version distribution exists only through the LANDFIRE download
  application (browser lane) — a candidate for file_drop if the 2016→2014
  edition delta ever matters; recorded, not drafted.
- **CHOSEN**: `landfire_lf2016_fbfm40` (registered in P2 for exactly this
  edition-honesty reason) — 2016 conditions, the closest pre-fire content
  available programmatically.

**NDVI**

- No alternative considered: `planetary_computer_sentinel2_l2a` is the
  registered lane with the P2-built connector. Judgment call recorded: the
  pre-ignition window (Sep 1 - Oct 7 2017) has 5+ scenes under 20% cloud
  (best: 0.13%), but ALL carry 2021-02-02 L2A reprocessing stamps, so this
  fetch can never be forecast_clean for 2017 — accepted and declared rather
  than laundered through a lesser product.

**WRC score**

- `usfs_rds_wrc_v1` (registered_only): NOT PLANNABLE — distribution dead
  (P2 failure log in the catalog). ALSO judged irrelevant as a "pre-fire
  edition" here: the first WRC edition published 2020
  (https://doi.org/10.2737/RDS-2020-0016) — post-event for a 2017 fire.
  There is NO pre-Tubbs WRC edition; for this event WRC can only ever be a
  sensitivity/comparison lane, regardless of reachability.
- **CHOSEN (sensitivity lane only)**: `usfs_wrc_imageserver` 2024 edition,
  auto-quarantined post_event_evaluation_only.

## License notes

- **calfire_dins_postfire_master** (proposed): CAL FIRE public data; ArcGIS
  item carries a no-warranty disclaimer and contact
  (calfiredsisupport@fire.ca.gov); retain attribution. Same posture as the
  registered calfire_dins_2025 entry (docs/DATA_STANDARD.md DINS notes).
- **nifc_geomac_historic**: federal fire data; attribution required
  (docs/DATA_STANDARD.md license notes) — per the registered entry.
- **usgs_3dep_imageserver / nlcd_tree_canopy / landfire_lf2016_fbfm40**:
  USGS/NLCD/LANDFIRE public data, broad use with attribution — per the
  registered entries.
- **planetary_computer_sentinel2_l2a**: Copernicus/ESA open licence,
  attribution "contains modified Copernicus Sentinel data" — per the
  registered entry.
- **usfs_wrc_imageserver**: U.S. Government work; attribution requested
  (USDA Forest Service, Wildfire Risk to Communities) — per the registered
  entry.
- **sonoma_vegmap_building_outlines** (proposed, registered_only): license
  deliberately TODO — must be read off the county program's download page
  before any ingestion; a TODO license on a registered_only source blocks
  nothing and invents nothing.

## Probe receipts (read-only discovery, 2026-07-07)

1. ArcGIS Online search `q=DINS damage inspection` →
   https://services1.arcgis.com/jUJYIo9tSA7EHvfZ/arcgis/rest/services/POSTFIRE_MASTER_DATA_SHARE/FeatureServer
   (item 994d3dc4569640caadbbc3198d5a3da1, "CAL FIRE Damage Inspection (DINS)
   Data", owner dins.CALFIRE).
2. Layer 0 metadata: point layer `POSTFIRE`; fields include OBJECTID,
   GLOBALID, DAMAGE, INCIDENTNAME, INCIDENTSTARTDATE + post-fire construction
   fields (ROOFCONSTRUCTION, EAVES, VENTSCREEN, ...) — leakage-law relevant,
   eval-only.
3. `where=INCIDENTNAME='Tubbs'&returnCountOnly=true` → 6,023;
   groupBy DAMAGE → Destroyed(>50%) 5,656 / Affected(>0-10%) 186 /
   Minor(10-25%) 75 / No Damage 74 / Major(25-50%) 32.
4. GeoMAC combined 2000-2018
   (https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/Historic_Geomac_Perimeters_Combined_2000_2018/FeatureServer/0):
   `incidentname LIKE '%TUBBS%'` → 2 (TUBBS 2017-CALNU-010045 CA 36,807.5 ac
   + Stubbs 2018-AZPNF-001130 AZ) — pinned the where-clause to
   uniquefireidentifier.
5. Planetary Computer STAC search
   (https://planetarycomputer.microsoft.com/api/stac/v1/search), bbox
   [-122.80,38.42,-122.53,38.65], datetime 2017-09-01/2017-10-07,
   eo:cloud_cover<20 → 5 items; best
   S2B_MSIL2A_20171005T190229_R013_T10SEH_20210202T143038 (0.13% cloud);
   all production stamps 2021-02-02.
6. https://lfps.usgs.gov/arcgis/rest/services folder listing → earliest
   edition LF2016; no LF2014/LF1.4.0 service.
7. USA Structures bbox count 59,675; groupBy IMAGE_DATE → the six-vintage
   distribution quoted in the rejection above.
8. arcgis.com searches for Sonoma 2013 LiDAR building outlines
   (`Sonoma veg map LiDAR building outlines`, `title:"Building Outlines"
   sonoma`, `sonomavegmap`) → no authoritative county service; program page
   https://sonomavegmap.org recorded as the unblock lane.
