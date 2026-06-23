# LA Palisades 2025 Wildfire - Data Sources

**Last Updated:** 2026-02-03

---

## Quick Facts
- **Date:** January 7, 2025 - ongoing
- **Location:** Pacific Palisades, Los Angeles County
- **Acres Burned:** 23,400+
- **Structures Destroyed:** 16,000+
- **Insured Losses:** $20-25 billion (Palisades alone)
- **Claims Filed:** 31,210+ (combined with Eaton)

---

## 1. FIRE PERIMETER DATA

### CAL FIRE Official
- **Incident Page:** https://www.fire.ca.gov/incidents/2025/1/7/palisades-fire
- Direct perimeter maps and updates

### NIFC WFIGS (Primary Recommended)
- **Portal:** https://data-nifc.opendata.arcgis.com/datasets/nifc::wfigs-current-interagency-fire-perimeters/about
- Updated every 5 minutes
- **Formats:** Shapefile, Geodatabase, GeoJSON, Web services
- Contact: BLM_FA_NIFC_Comments@blm.gov

### California GIS Portal
- **2025 Perimeters:** https://gis.data.ca.gov/datasets/CALFIRE-Forestry::wfigs-2025-wildfire-perimeters
- State-hosted WFIGS data

### LA County GIS Hub
- **Palisades & Eaton Perimeters:** https://egis-lacounty.hub.arcgis.com/maps/ad51845ea5fb4eb483bc2a7c38b2370c
- Dissolved boundary polygons

### NASA Resources
- **FIRMS API:** https://firms.modaps.eosdis.nasa.gov/api/
- VIIRS modeled perimeters
- **Visualization:** https://svs.gsfc.nasa.gov/5558

---

## 2. DAMAGE ASSESSMENT DATA (DINS)

### CAL FIRE DINS Public View (Primary)
- **LA County Hub:** https://egis-lacounty.hub.arcgis.com/datasets/CALFIRE-Forestry::dins-2025-palisades-public-view/explore
- 100% structural assessment complete
- Direct export/download available
- Categories: Destroyed / Damaged / Undamaged

### State GIS Portal
- **Structure Status Map:** https://gis.data.ca.gov/maps/2d764eef786841ce9194e84f524f2c8e
- Official DINS dashboard

### Humanitarian Data Exchange
- **Building Damage Assessment:** https://data.humdata.org/dataset/palisades-fire-building-damage-assessment
- 17,835 building footprints
- Overture Maps sourced

---

## 3. BUILDING FOOTPRINT DATA

### LA County & City Resources
- **LA County GIS Hub:** https://egis-lacounty.hub.arcgis.com/
- 3M+ building outlines countywide

- **LA County Planning GIS:** https://planning.lacounty.gov/maps-and-gis/gis-data/

- **City of LA GeoHub:** https://geohub.lacity.org/datasets/813fcefde1f64b209103107b26a8909f_0
- Attributes: height, area, parcel number

- **2023 Buildings with DINS:** https://geohub.lacity.org/datasets/lacounty::2023-buildings-with-dins-data/about
- Pre-integrated footprints + damage assessment

### Overture Maps (Open - Recommended)
- **Download Portal:** https://overturemaps.org/download/
- Format: GeoParquet
- **CLI Command:**
```bash
overturemaps download --bbox={coords} -f geojson --type=building
```
- **Docs:** https://docs.overturemaps.org/guides/buildings/

### UCLA Geoportal
- **LA County Building Outlines:** https://apps.gis.ucla.edu/geodata/dataset/los-angeles-county-building-outlines

---

## 4. CLAIMS DATA & STATISTICS

### California Insurance Commissioner
- **Claims Tracker:** https://www.insurance.ca.gov/01-consumers/180-climate-change/Wildfire-Claims-Tracker.cfm

### Key Statistics (as of late Jan 2025)
| Metric | Value |
|--------|-------|
| Claims Filed | 31,210+ (combined) |
| Palisades Claims | 3,200+ |
| Claims Paid | $4.2 billion |
| Structures Destroyed | 16,000+ |
| Avg Insured Value (TIV) | $1.8M |
| Avg Claim | $1.9M |

### Industry Loss Estimates
- **Milliman:** https://www.milliman.com/en/insight/industry-insured-losses-for-los-angeles-wildfires
  - Palisades: $20-25B
  - Eaton: $8-10B
  - High estimates: $40B total

---

## 5. SUPPLEMENTARY DATA

### Elevation & LiDAR
- **OpenTopography DEM:** https://portal.opentopography.org/raster?opentopoID=OTSDEM.012025.6340.2
- Preliminary high-res LiDAR (post-fire)
- Acquired by NV5 for AlertCalifornia

- **Google Earth Engine Catalog:** https://gee-community-catalog.org/projects/ladem/

---

## Data Completeness Summary

| Data Type | Coverage | Format | Status |
|-----------|----------|--------|--------|
| Fire Perimeter | 23,400 acres | Shapefile, GeoJSON | Final |
| DINS Damage | 16,000+ structures | ArcGIS, Geodatabase | 100% assessed |
| Building Footprints | 3M+ county | Shapefile, GeoParquet | High coverage |
| Claims Data | 31,210+ records | Summary stats | Aggregate |
| LiDAR | Fire footprint | GeoTIFF | Preliminary |

---

## Validation Workflow

1. **DINS Data:** Download from LA County GIS Hub (ground truth)
2. **Fire Perimeter:** Download from NIFC WFIGS (Shapefile/GeoJSON)
3. **Building Footprints:** Overture Maps CLI for Palisades bounding box
4. **Cross-reference:** DINS public view for damage categories
5. **Claims context:** CA Insurance Commissioner tracker

---

## Why LA Palisades for Validation

| Advantage | Detail |
|-----------|--------|
| Recent event | January 2025, fresh data |
| High value area | Avg TIV $1.8M = high-stakes claims |
| Complete DINS | 100% structural assessment |
| Good data infra | LA County has strong GIS resources |
| Active claims | Can track real-world outcomes |

| Challenge | Detail |
|-----------|--------|
| Claims still open | Outcomes not fully settled |
| Data still evolving | Some datasets preliminary |
