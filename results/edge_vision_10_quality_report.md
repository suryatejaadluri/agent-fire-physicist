# Step 5: NAIP Vision Extraction on 10 Edge-Case Buildings

Generated: 2026-06-26T02:29:30.587116+00:00

## Scope

Ran the pre-fire NAIP image reader on B001-B010 using the default 100m crop. The vision prompt received only the building id and crop image/descriptor; labels below were joined after extraction for offline quality analysis.

## Step 4 Comparison Context

Tabular-only hard-slice baseline on B001-B010 hard slice: AUC 0.120, precision 0.000, recall 0.000 at threshold 0.5.
No fused scores or rescoring were computed in this step.

## Run Status

- Total buildings: 10
- Schema-valid successes: 10
- Failures: 0
- Run note: Real OpenClaw run with exact-key prompt, nested validation, and post-model normalization completed in worktree on 2026-06-26. Final JSONL validates as 10 JSON records with schema-stable extraction keys.

## Parse and Schema Failures

- None

## Confidence Distribution

- low: 1
- medium: 9

## Feature Inferability

- defensible_space: inferable 9, not inferable/unknown 1
- roof: inferable 3, not inferable/unknown 7
- structure_separation: inferable 8, not inferable/unknown 2
- vegetation_proximity: inferable 10, not inferable/unknown 0
- access: inferable 10, not inferable/unknown 0
- image_quality: inferable 10, not inferable/unknown 0

## Important Limitations

- Roof material cannot be determined from 1 m RGB NAIP imagery. (2)
- Roof material is not inferable from 1 m RGB aerial imagery. (2)
- Roof material cannot be determined from 1 m RGB aerial imagery. (2)
- Roof shape/complexity cannot be reliably determined because the structure is heavily obscured by canopy. (1)
- Exact amount of cleared defensible space is uncertain due to tree cover and shadows. (1)
- Nearest-structure distance is approximate because canopy and resolution limit precise measurement. (1)
- Fine-scale vegetation contact with walls or small attachments cannot be resolved at this image scale. (1)
- Roof material cannot be determined from this 1 m RGB image and the roof is heavily obscured by tree canopy. (1)
- Roof geometry/complexity cannot be reliably determined because much of the structure is hidden by vegetation. (1)
- Exact amount of defensible space cannot be measured reliably due to canopy occlusion. (1)

## Per-Building Summary

- B001 (scenario 1, objectid 207383): ok; confidence=medium; defensible_space=low; roof=roof_inferable=False, material=not_inferable; structure_separation=moderate; vegetation_proximity=high; access=high; image_quality=fair; offline_label=Destroyed (>50%)
- B002 (scenario 2, objectid 214705): ok; confidence=medium; defensible_space=unknown; roof=roof_inferable=False, material=not_inferable; structure_separation=unknown; vegetation_proximity=high; access=low; image_quality=fair; offline_label=Destroyed (>50%)
- B003 (scenario 3, objectid 213839): ok; confidence=medium; defensible_space=low; roof=roof_inferable=False, material=not_inferable; structure_separation=moderate; vegetation_proximity=high; access=moderate; image_quality=fair; offline_label=Destroyed (>50%)
- B004 (scenario 4, objectid 232248): ok; confidence=medium; defensible_space=low; roof=roof_inferable=True, material=not_inferable; structure_separation=low; vegetation_proximity=high; access=high; image_quality=fair; offline_label=No Damage
- B005 (scenario 5, objectid 231745): ok; confidence=medium; defensible_space=moderate; roof=roof_inferable=False, material=not_inferable; structure_separation=moderate; vegetation_proximity=moderate; access=moderate; image_quality=fair; offline_label=No Damage
- B006 (scenario 6, objectid 228864): ok; confidence=medium; defensible_space=low; roof=roof_inferable=True, material=not_inferable; structure_separation=moderate; vegetation_proximity=high; access=high; image_quality=fair; offline_label=No Damage
- B007 (scenario 7, objectid 218797): ok; confidence=medium; defensible_space=moderate; roof=roof_inferable=True, material=not_inferable; structure_separation=moderate; vegetation_proximity=high; access=high; image_quality=fair; offline_label=Destroyed (>50%)
- B008 (scenario 8, objectid 208062): ok; confidence=low; defensible_space=low; roof=roof_inferable=False, material=not_inferable; structure_separation=unknown; vegetation_proximity=high; access=low; image_quality=poor; offline_label=Destroyed (>50%)
- B009 (scenario 9, objectid 229700): ok; confidence=medium; defensible_space=low; roof=roof_inferable=False, material=not_inferable; structure_separation=low; vegetation_proximity=high; access=high; image_quality=fair; offline_label=No Damage
- B010 (scenario 10, objectid 211851): ok; confidence=medium; defensible_space=moderate; roof=roof_inferable=False, material=not_inferable; structure_separation=moderate; vegetation_proximity=moderate; access=high; image_quality=fair; offline_label=Destroyed (>50%)
