# Camp Fire 2018 (Paradise, CA) - Data Sources

**Last Updated:** 2026-02-03

---

## Quick Facts
- **Date:** November 8-25, 2018
- **Location:** Butte County, California (Paradise)
- **Acres Burned:** 153,336
- **Structures Destroyed:** 18,804+
- **Insured Losses:** $12.5 billion
- **Total Damage:** $16.5 billion

---

## 1. FIRE PERIMETER DATA

### CAL FIRE Historical Perimeters
- **California Open Data:** https://data.ca.gov/dataset/california-historical-fire-perimeters
- **GIS Portal:** https://gis.data.ca.gov/datasets/CALFIRE-Forestry::california-fire-perimeters-all
- **Formats:** Shapefile, GeoJSON, CSV, KML, File Geodatabase

### Camp Fire Specific
- **Data Basin:** https://databasin.org/datasets/e51f4a5d065f4df3950abe249da240af/
- **Metadata:** https://map.dfg.ca.gov/metadata/ds0396.html

### NIFC (National Interagency Fire Center)
- **Portal:** https://data-nifc.opendata.arcgis.com/
- **Historic Perimeters 2000-2018:** https://data-nifc.opendata.arcgis.com/datasets/nifc::historic-perimeters-combined-2000-2018-geomac/explore
- **No login required**

---

## 2. DAMAGE ASSESSMENT DATA (DINS)

### CAL FIRE DINS Program
- **Portal:** https://gis.data.cnra.ca.gov/datasets/CALFIRE-Forestry::cal-fire-damage-inspection-dins-data
- **Alternate:** https://data.ca.gov/dataset/cal-fire-damage-inspection-dins-data
- **License:** CC-BY (unrestricted public use)

### Data Details
- Structures inside or within 100m of fire perimeter
- Includes: structure type, construction features, defensible space
- **Starting 2018:** Collects both damaged AND non-damaged structures

### Download Formats
- CSV, Shapefile (ZIP), GeoJSON, Excel, File Geodatabase, KML, GeoPackage, ArcGIS REST API

### Camp Fire Structure Status
- **Dataset:** https://data.ca.gov/dataset/camp-fire-structure-status
- **Data.gov:** https://catalog.data.gov/dataset/camp-fire-structure-status-60f99
- Searchable by address

---

## 3. BUILDING FOOTPRINT DATA

### Microsoft Building Footprints (125M US buildings)
- **US Repo:** https://github.com/microsoft/USBuildingFootprints
- **Global Repo:** https://github.com/microsoft/GlobalMLBuildingFootprints
- **Planetary Computer:** https://planetarycomputer.microsoft.com/dataset/ms-buildings
- **License:** ODbL
- Pre-fire imagery available (2012-2020 vintage)

### OpenStreetMap
- **California Download:** https://download.geofabrik.de/north-america/us/california.html
- Formats: OSM PBF, Shapefile
- Microsoft footprints integrated into OSM

### Butte County GIS
- **Portal:** https://www.buttecounty.net/1068/GIS-Maps
- **Interactive Maps:** https://www.buttecounty.net/512/Interactive-Maps
- Includes: parcels, roads, flood zones

---

## 4. CLAIMS & DAMAGE STATISTICS

| Metric | Value |
|--------|-------|
| Claims Filed | 244,292 (as of Sept 2022) |
| Funds Distributed | $5.08 billion |
| Victims Paid | 49,301 |
| Structures Destroyed | 18,804+ |
| Insured Losses | $12.5 billion |
| PG&E Liability | $13.5 billion |

---

## 5. TECHNICAL REPORTS

### NIST Technical Note 2128 (Recommended)
- **PDF:** https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2128.pdf
- Contains: field sketches, damage forms, 132 residential structure assessments
- Detailed damage type documentation

### CAL FIRE After Action Report
- **PDF:** https://www.caloes.ca.gov/wp-content/uploads/Preparedness/Documents/FINAL-AAR-2018-Camp-Fire-508-Clean-Copy-11.17.25.pdf

### FEMA Case Study
- **PDF:** https://www.fema.gov/sites/default/files/documents/fema_paradise-california-rebuilding-resilient-homes_case-study.pdf
- **Disaster Declaration:** https://www.fema.gov/disaster/5278

---

## Validation Workflow

1. **Perimeter:** Download from Data Basin or CA Open Data (Shapefile)
2. **Buildings:** Microsoft footprints (pre-2018 imagery)
3. **Damage Labels:** DINS inspection results
4. **Ground Truth:** Camp Fire Structure Status dataset
5. **Reference:** NIST report for damage classification patterns

---

## Why Camp Fire for Validation

| Advantage | Detail |
|-----------|--------|
| Complete DINS data | Both damaged & undamaged structures |
| High structure count | 18,804 destroyed = large sample |
| Well-documented | NIST report with detailed damage patterns |
| Settled claims | 244K claims filed, outcomes known |
| Mature data | 7+ years of data cleanup |
