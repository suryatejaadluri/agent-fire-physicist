# Step 8: NAIP Fusion Error Analysis

Generated: 2026-06-26T03:35:22.017323+00:00

## Executive Summary

The photo-enhanced fusion improved ranking quality, not the default 0.50 threshold decision. On the same 150 Camp Fire buildings, fused AUC was 0.817 versus 0.668 for the same-row physics baseline, beating the 0.739 flagship benchmark cited in Step 7. At threshold 0.50, recall stayed perfect for both models, but fusion added two survivor false positives, so precision moved from 0.714 to 0.704.

The useful signal is concentrated in visual vegetation and exposure cues. Destroyed buildings received a larger average vision adjustment (0.141) than surviving buildings (0.108). Dense/near vegetation, low defensible space, and overhanging canopy were the clearest differentiators. The hurt cases are also vegetation-driven: surviving buildings with moderate clearance but high vegetation crossed above 0.50 because the deterministic fusion can only add risk.

Recommended next experiment: keep the saved vision extraction, but evaluate a calibrated or learned fusion layer with both positive and negative adjustments, using cross-validation across more than one fire/sample. Do not spend the next iteration on roof material extraction from NAIP; the saved vision records almost always mark roof material as not inferable.

## Inputs

- Predictions: `results/naip_fusion_150_predictions.csv`
- Vision JSONL: `results/naip_fusion_150_vision.jsonl`
- No expensive vision calls were rerun for this analysis.

## Threshold 0.50 Error Movement

| Model | TP | FP | TN | FN |
|---|---:|---:|---:|---:|
| Baseline physics | 100 | 40 | 10 | 0 |
| Fused | 100 | 42 | 8 | 0 |

- Buildings crossing from below to above threshold: 2 (0 destroyed, 2 survived).
- Buildings crossing from above to below threshold: 0.
- New fused false positives: B124, B125
- Baseline false negatives fixed by fusion: none; baseline recall was already 1.000

### New False Positives

| building_id | physics_score | fused_risk_score | score_shift | vision_feature_notes |
| --- | --- | --- | --- | --- |
| B124 | 0.4838 | 0.5718 | 0.088 | defensible_space=moderate; vegetation=high; overhang=yes; structure_separation=unknown; access=high |
| B125 | 0.4814 | 0.577 | 0.0956 | defensible_space=moderate; vegetation=high; overhang=no; structure_separation=unknown; access=high |

## Ranking Movement

AUC is equivalent to the probability that a random destroyed building scores above a random surviving building, with ties counted half. Fusion created many more correct destroyed-over-survivor pairs and broke many baseline ties.

| Score | Destroyed > survived | Ties | Destroyed < survived | AUC equivalent |
|---|---:|---:|---:|---:|
| Physics baseline | 1883 | 2914 | 203 | 0.668 |
| Fused | 3999 | 169 | 832 | 0.817 |

### Destroyed Buildings Whose Ranking Improved

| building_id | physics_score | fused_risk_score | score_shift | baseline_rank | fused_rank | rank_change | vision_feature_notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B087 | 0.5948 | 0.7605 | 0.1657 | 127 | 41 | 86 | defensible_space=low; vegetation=high; overhang=yes; structure_separation=low; access=high |
| B074 | 0.6002 | 0.75 | 0.1498 | 126 | 62 | 64 | defensible_space=low; vegetation=high; overhang=yes; structure_separation=moderate; access=high |
| B082 | 0.6042 | 0.7923 | 0.1881 | 63 | 1 | 62 | defensible_space=low; vegetation=high; overhang=yes; structure_separation=low; access=moderate |
| B051 | 0.6042 | 0.7891 | 0.1849 | 63 | 2.5 | 60.5 | defensible_space=low; vegetation=high; overhang=yes; structure_separation=low; access=low |
| B026 | 0.6042 | 0.7891 | 0.1849 | 63 | 2.5 | 60.5 | defensible_space=low; vegetation=high; overhang=yes; structure_separation=low; access=low |
| B015 | 0.6042 | 0.7795 | 0.1753 | 63 | 5.5 | 57.5 | defensible_space=low; vegetation=high; overhang=yes; structure_separation=low; access=moderate |

### Destroyed Buildings Whose Relative Ranking Worsened

These buildings remained true positives at 0.50, but gained less visual risk than other buildings. Most have moderate or unknown visual cues rather than the low-clearance/high-canopy pattern.

| building_id | physics_score | fused_risk_score | score_shift | baseline_rank | fused_rank | rank_change | vision_feature_notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B008 | 0.6042 | 0.657 | 0.0528 | 63 | 133 | -70 | defensible_space=low; vegetation=high; overhang=yes; structure_separation=unknown; access=low |
| B068 | 0.6042 | 0.6667 | 0.0625 | 63 | 130.5 | -67.5 | defensible_space=moderate; vegetation=high; overhang=unknown; structure_separation=unknown; access=high |
| B047 | 0.6042 | 0.6743 | 0.0701 | 63 | 124 | -61 | defensible_space=moderate; vegetation=moderate; overhang=unknown; structure_separation=moderate; access=high |
| B014 | 0.6042 | 0.6743 | 0.0701 | 63 | 124 | -61 | defensible_space=moderate; vegetation=moderate; overhang=no; structure_separation=moderate; access=high |
| B010 | 0.6042 | 0.6743 | 0.0701 | 63 | 124 | -61 | defensible_space=moderate; vegetation=moderate; overhang=unknown; structure_separation=moderate; access=high |
| B005 | 0.6042 | 0.6839 | 0.0797 | 63 | 116 | -53 | defensible_space=moderate; vegetation=moderate; overhang=unknown; structure_separation=moderate; access=moderate |

### Surviving Buildings Pushed Upward

These are the main ways the photo features hurt. The fusion layer reads visible vegetation exposure as additive risk even when the building survived.

| building_id | physics_score | fused_risk_score | score_shift | baseline_rank | fused_rank | rank_change | vision_feature_notes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B143 | 0.6042 | 0.7731 | 0.1689 | 63 | 12 | 51 | defensible_space=low; vegetation=high; overhang=yes; structure_separation=moderate; access=low |
| B134 | 0.6042 | 0.7699 | 0.1657 | 63 | 20 | 43 | defensible_space=low; vegetation=high; overhang=yes; structure_separation=low; access=high |
| B148 | 0.6042 | 0.7636 | 0.1594 | 63 | 32 | 31 | defensible_space=low; vegetation=high; overhang=yes; structure_separation=moderate; access=moderate |
| B102 | 0.6042 | 0.7636 | 0.1594 | 63 | 32 | 31 | defensible_space=low; vegetation=high; overhang=yes; structure_separation=moderate; access=moderate |
| B144 | 0.5149 | 0.6743 | 0.1594 | 136 | 124 | 12 | defensible_space=low; vegetation=high; overhang=yes; structure_separation=moderate; access=moderate |
| B117 | 0.6042 | 0.7572 | 0.153 | 63 | 42 | 21 | defensible_space=low; vegetation=high; overhang=yes; structure_separation=unknown; access=low |

## Cue Associations

Average numeric cue components by outcome:

| ground_truth | vision_defensible_space_risk | vision_vegetation_proximity_risk | vision_overhanging_canopy_risk | vision_structure_separation_risk | vision_access_difficulty_risk | vision_roof_complexity_risk | vision_risk_adjustment | score_shift |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| survived | 0.57 | 0.788 | 0.46 | 0.53 | 0.13 | 0.08 | 0.108 | 0.108 |
| destroyed | 0.8 | 0.958 | 0.86 | 0.62 | 0.27 | 0.03 | 0.141 | 0.141 |

Key readout:

- Destroyed buildings had higher average low-defensible-space risk, vegetation-proximity risk, and overhanging-canopy risk.
- Structure separation and access difficulty moved in the same direction but were weaker separators.
- Roof complexity did not help; the average roof-complexity risk was small and higher for survivors in this sample.

## Vision Reliability Caveats

- Vision confidence counts: `{'high': 3, 'low': 1, 'medium': 146}`.
- Image quality counts: `{'fair': 142, 'good': 7, 'poor': 1}`.
- Roof material/roof inferability was unavailable for 150/150 records. Treat NAIP roof material as not inferable for this workflow unless a different sensor/source is added.
- Common limitation mentions: `{'canopy': 225, 'resolution': 191, 'roof material': 145, 'nearest': 82, 'access': 72, 'defensible space': 57, 'roof geometry': 39, 'fine-scale': 29}`.

## Method Caveats

- Threshold tradeoff: the 0.50 cutoff is not calibrated for the fused score. Fusion improved AUC but slightly worsened precision at that cutoff.
- Deterministic add-risk mapping: Step 6/7 fusion is upward-only and capped at 0.20, so it cannot lower risk for visually cleared or low-exposure properties.
- Unknown/not-inferable values are neutral, not protective. That is conservative, but it leaves no way to reward visibly good mitigation.
- Existing scorer caveat from Step 7 still applies: the run emitted the optional DEM import warning and used the same lat/lon physics path with default row terrain handling.
- Perimeter/edge-distance behavior inherits the Step 7 setup. Negative `distance_to_edge_m` values appear in the prediction file and should be audited before interpreting edge-distance magnitude literally.
- This is one 150-building Camp Fire sample with 100 destroyed and 50 survived buildings. The result is useful for prioritizing the next experiment, not for claiming deployed generalization.

## Next Experiment

Use the cached 150-record vision JSONL as fixed inputs and compare: 1) the current deterministic add-risk score, 2) a calibrated logistic model or isotonic calibration over physics score plus vision components, and 3) an ablation that drops roof complexity and tests vegetation/defensible-space features only. The priority metric should be AUC plus precision/recall at an explicitly selected operating point, evaluated with cross-validation and then repeated on another fire or held-out geography.

## Cue Columns Used

`vision_defensible_space_risk`, `vision_vegetation_proximity_risk`, `vision_overhanging_canopy_risk`, `vision_structure_separation_risk`, `vision_access_difficulty_risk`, `vision_roof_complexity_risk`
