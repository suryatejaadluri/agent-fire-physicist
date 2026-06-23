# Session Log: Micro Fire Progression Animation (Experiment 1b)

**Date:** 2026-02-11
**Task:** Build building-by-building fire progression animation for the 110-acre test zone

## What Was Asked
Build Experiment 1b -- a MICRO-level fire progression animation zoomed into the 110-acre test area in Paradise, CA during the Camp Fire 2018. The v1 animation shows only the macro perimeter sweep. This v2 must show building-by-building ignition sequences, fire direction, wind effects, terrain influence, and ember spotting.

## What Was Done

### 1. Data Preparation
- Loaded 180 buildings from `study_area_buildings.csv` (98 destroyed, 67 survived, 15 affected/minor/major)
- Extracted high-resolution terrain from `paradise_dem_3dep.tif` (USGS 3DEP, 10m resolution) -- 980 points at 30m spacing
- Generated 9 contour lines at 5m intervals (525-565m)
- Created 169 wind vectors with terrain channeling effects

### 2. Fire Ignition Sequence Model
- Estimated building ignition times based on:
  - Distance from fire origin (NE corner, since fire came from NE via Jarbo Gap)
  - Wind direction (NE to SW, bearing 225 degrees)
  - Effective building-to-building ROS: 25 m/min (slower than pure wind ROS of 70 m/min, accounts for ignition delays)
  - Slope adjustment: 2x per 10 degrees uphill, 0.5x downhill
  - Vulnerability delay: 0-3 minutes based on vulnerability score
- Result: 8-minute ignition window (06:26-06:34 PST) -- consistent with Camp Fire's extreme speed through Paradise

### 3. Ember Spotting
- Identified 13 buildings that likely ignited via ember transport ahead of the main front
- Criteria: vulnerability >= 4, distance 100-500m from nearest burning building, damage_score = 4
- These buildings get earlier ignition times and are visualized with curved ember arcs

### 4. Animation HTML
- Self-contained HTML with inline JSON data (235 KB total)
- Leaflet.js map with CartoDB Dark Matter basemap
- Building states: gray (waiting), yellow pulsing (approaching), red glowing with halo (burning), dark red (destroyed), green (survived)
- Multi-layer fire front glow (4 layers: outer wide faint, mid glow, inner glow, bright core)
- Pulsing burning buildings with dynamic glow halos
- Ember arcs: curved dashed lines from source to target with particle markers
- Contour lines with elevation labels
- Wind direction arrows with terrain channeling
- Interactive controls: play/pause, reset, speed (1x-20x), scrubber timeline
- Stats panel: running counts of destroyed/burning/approaching/survived
- Clock display with fire status indicator

### 5. Animation Speed Calibration
- At 2x speed (default), the full 48-minute simulated time range plays in ~60 seconds
- The critical 8-minute ignition window takes ~10 seconds at 2x -- fast enough to see the progression but not too slow
- 10x and 20x speeds available for quick overview

## Files Created
- `/Users/suryatejaadluri/Desktop/Virtual-AI-CAT-Agent/sprint2_technical_validation/fire_micro_animation.html` -- the animation
- `/Users/suryatejaadluri/Desktop/Virtual-AI-CAT-Agent/sprint2_technical_validation/scripts/prepare_micro_animation_data.py` -- data processing script
- `/Users/suryatejaadluri/Desktop/Virtual-AI-CAT-Agent/sprint2_technical_validation/scripts/micro_animation_data.json` -- processed data
- `/Users/suryatejaadluri/Desktop/Virtual-AI-CAT-Agent/sprint2_technical_validation/data/study_area_terrain_fine.json` -- fine terrain grid

## Key Design Decisions
1. **Effective ROS vs Wind ROS**: Used 25 m/min instead of 70 m/min to model building-to-building spread rather than pure wind-driven rate. Buildings don't ignite instantly when the front passes -- there are delays from ember transport, preheating, material ignition temperature.
2. **Time range**: Starts at 06:17 (pre-fire) to build tension, with action peaking 06:26-06:34.
3. **Glow effects**: Used multiple overlapping circle markers and polyline layers for the fire glow, since Leaflet doesn't support CSS box-shadow on SVG elements.
4. **Fire front as layer group**: Using `L.layerGroup` for the fire front allows clean removal of all 4 glow layers each frame without memory leaks.

## Open Questions
- The ember spotting model is simplistic (distance-based). Real NIST data would provide actual ember ignition observations.
- Building survival is currently binary based on DINS damage labels. A probabilistic model would be more realistic.
- Street-level wind channeling is approximated by terrain slope -- actual CFD simulation would be needed for accuracy.
