# Session: Fire Progression Animation (Experiment 1)

**Date:** 2026-02-11
**Duration:** ~1 hour
**Task:** Build interactive HTML animation showing Camp Fire 2018 progression

## What Was Asked
Build an animated, interactive visualization showing fire progression over time, with wind direction, terrain elevation, and building damage visible on the map. The output should be a self-contained HTML file using Leaflet.js.

## What Was Built

### Output Files
1. `sprint2_technical_validation/fire_progression_animation.html` (4.3 MB) -- main animation
2. `sprint2_technical_validation/scripts/prepare_animation_data.py` -- data processing pipeline
3. `sprint2_technical_validation/scripts/build_animation_html.py` -- HTML generation
4. `sprint2_technical_validation/scripts/animation_data.json` (4.7 MB) -- processed data

### Data Processing Pipeline
1. **Fire Perimeters**: Read 28 daily GeoMAC perimeters, simplified geometries (25 MB -> 829 KB), sorted by timestamp
2. **Buildings**: Extracted 18,381 buildings from camp_fire_clean.csv within Paradise bounds, marked 176 in test zone
3. **DEM**: Extracted contour lines from USGS 3DEP DEM using matplotlib contour(), generated 38 contour segments
4. **NIST Events**: Parsed 1,675 observations, filtered to 490 meaningful narratives, sampled 73 at 15-min intervals
5. **Wind Data**: Created 19-point wind timeline based on historical records (NE 50mph peak -> SSW 5mph calm)

### HTML Visualization Features
- Leaflet.js map with CartoDB Dark Matter basemap
- Canvas renderer for 18k+ building CircleMarkers
- Fire perimeter animation with burned area fill and glowing fire front
- Synthetic fire expansion for pre-perimeter period (first 3.9 hours)
- Wind compass with direction/speed interpolation
- NIST field observation ticker
- Timeline scrubber + play/pause + speed control (0.5x to 10x)
- Building click popup with damage, vulnerability, year, value details
- Test area outline (white dashed)
- Keyboard shortcuts (Space, arrows)

## Key Decisions
1. **Expanded view area**: Used full Paradise bounds (39.70-39.81, -121.65 to -121.55) instead of just 110-acre test area to show the catastrophic scale
2. **Synthetic pre-perimeter fire**: Created expanding ellipse from fire origin for the 3.9 hours before first official perimeter, elongated in wind direction
3. **Geometry simplification**: tolerance=0.0005 degrees balances detail vs file size (96.7% reduction)
4. **PST display**: Used UTC offset math instead of browser timezone to ensure consistent display
5. **Event filtering**: Applied multi-criteria filter to remove raw technical data from NIST observations

## Technical Challenges
1. **Perimeter data gap**: First perimeter is 3.9 hours after fire start (already 54,586 acres). Had to create synthetic expansion.
2. **File size**: 18k buildings = 3.9 MB JSON. Acceptable for modern browsers with canvas renderer.
3. **Script tag escaping**: Python f-strings containing `</script>` cause issues. Solved with string concatenation approach.
4. **Timestamp consistency**: Verified perimeter UTC epoch ms, PST-aware wind timestamps, and NIST PST timestamps are all on the same epoch scale.

## Open Questions
- Could improve with GeoMAC sub-daily perimeter data if available
- Building footprint polygons (from OSM) only cover 13 buildings in test area vs 176 points -- not useful for polygon rendering
- Future: could add satellite/VIIRS hotspot data for higher temporal resolution fire tracking
- Could overlay evacuation routes from NIST data
