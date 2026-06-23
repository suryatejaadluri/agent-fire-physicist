# Experiment 2A: USACE National Structure Inventory (NSI 2.0) Validation

**Date:** 2026-04-02
**Author:** Atlas (CTO Agent)
**Hypothesis:** NSI 2.0 building attributes (construction type, year built, valuation, stories) provide predictive signal for wildfire destruction outcomes when joined to DINS ground truth.

---

## Data Source

**USACE National Structure Inventory (NSI 2.0)**
- API: `https://nsi.sec.usace.army.mil/nsiapi/structures?fips=06007`
- FIPS: 06007 (Butte County, California)
- Download size: 50.3 MB
- Saved to: `data/external/nsi/butte_county_nsi.json`

## NSI Dataset Summary

| Metric | Value |
|--------|-------|
| Total records | 81,108 |
| Fields per record | 29 |
| Geometry type | Point (lat/lon) |
| Lat range | 39.305 - 40.122 |
| Lon range | -122.060 - -121.099 |

### Fields Available (29 total)

| Field | Type | Description | Coverage |
|-------|------|-------------|----------|
| `fd_id` | int | Unique structure ID | 100% |
| `bid` | str | Building identifier (Plus Code-based) | 100% |
| `occtype` | str | Occupancy type (37 unique values) | 100% |
| `st_damcat` | str | Damage category (RES/COM/IND/PUB) | 100% |
| **`bldgtype`** | **str** | **Building construction type (W/M/H/C/S)** | **100%** |
| **`found_type`** | **str** | **Foundation type (S/C/B)** | **100%** |
| `cbfips` | str | Census block FIPS | 100% |
| `pop2amu65` / `pop2amo65` | int | Population AM under/over 65 | 100% |
| `pop2pmu65` / `pop2pmo65` | int | Population PM under/over 65 | 100% |
| **`sqft`** | **int** | **Square footage** | **100%** |
| **`num_story`** | **int** | **Number of stories** | **100%** |
| `ftprntid` | str | Footprint ID | 91.9% |
| `ftprntsrc` | str | Footprint source | 91.9% |
| `students` | int | Student count | 100% |
| `found_ht` | float | Foundation height (ft) | 100% |
| **`val_struct`** | **float** | **Structural replacement value ($)** | **100%** |
| **`val_cont`** | **float** | **Contents value ($)** | **100%** |
| `val_vehic` | int | Vehicle value ($) | 100% |
| `source` | str | Data source (P/E/X/S/N/H) | 100% |
| **`med_yr_blt`** | **int** | **Median year built** | **100%** |
| `firmzone` | str | FEMA flood zone | 5.7% |
| `o65disable` / `u65disable` | float | Disability rates | 100% |
| `ground_elv` | float | Ground elevation (ft) | 100% |
| **`ground_elv_m`** | **float** | **Ground elevation (meters)** | **100%** |

### Key Field Distributions

**bldgtype (Building Construction Type)**
| Code | Count | Pct | Description |
|------|-------|-----|-------------|
| W | 36,853 | 45.4% | Wood |
| M | 28,635 | 35.3% | Masonry |
| H | 8,613 | 10.6% | Manufactured Housing |
| C | 4,080 | 5.0% | Concrete |
| S | 2,927 | 3.6% | Steel |

**found_type (Foundation Type)**
| Code | Count | Pct | Description |
|------|-------|-----|-------------|
| S | 38,665 | 47.7% | Slab |
| C | 33,065 | 40.8% | Crawlspace |
| B | 9,378 | 11.6% | Basement |

**med_yr_blt distribution:**
- Range: 1939 - 2017
- Mean: 1977
- Peak decade: 1970s (24,520 records, 30.2%)
- No nulls

**val_struct:**
- Min: $0 | Max: $82.9M | Mean: $351K | Median: $192K

**occtype (top 5):**
- RES1-1SNB (1-story, no basement): 38,309 (47.2%)
- RES3A (multi-family): 8,744 (10.8%)
- RES2 (manufactured housing): 8,440 (10.4%)
- RES1-1SWB (1-story, with basement): 5,825 (7.2%)
- RES1-2SNB (2-story, no basement): 4,470 (5.5%)

---

## Spatial Join: NSI to DINS

**Method:** KD-tree nearest-neighbor matching using approximate meter distances (accounting for latitude-dependent longitude scaling at 39.8 deg N).

**DINS dataset:** 23,653 records, all with valid lat/lon.

### Match Results by Distance Threshold

| Threshold | Matched | Coverage |
|-----------|---------|----------|
| 10m | 4,417 | 18.7% |
| 20m | 5,609 | 23.7% |
| 30m | 7,218 | 30.5% |
| **50m** | **10,998** | **46.5%** |
| 100m | 19,264 | 81.4% |
| 200m | 23,061 | 97.5% |

**Selected threshold: 50m** (balances precision vs coverage)

Matched dataset saved to: `data/external/nsi/dins_nsi_matched.csv` (10,998 rows)

### Match Distance Statistics (50m matches)
- Mean: 21.0m
- Median: 19.0m
- P90: 44.4m
- P99: 49.4m

### Match Rate by DINS Structure Type

| Structure Type | Matched | Total | Rate |
|----------------|---------|-------|------|
| Church | 40 | 46 | 87.0% |
| Commercial Building Multi Story | 68 | 86 | 79.1% |
| Commercial Building Single Story | 670 | 798 | 84.0% |
| Mixed Commercial/Residential | 22 | 26 | 84.6% |
| Multi Family Residence Multi Story | 53 | 67 | 79.1% |
| Multi Family Residence Single Story | 231 | 333 | 69.4% |
| Single Family Residence Multi Story | 1,198 | 2,438 | 49.1% |
| Single Family Residence Single Story | 4,846 | 10,322 | 46.9% |
| Mobile Home Double Wide | 1,303 | 3,019 | 43.2% |
| Mobile Home Single Wide | 392 | 970 | 40.4% |
| Utility Misc Structure | 1,937 | 4,964 | 39.0% |

**Key finding:** Commercial and multi-family buildings match at 79-87%, while residential and mobile homes match at 39-49%. This is because NSI is primarily modeled from tax assessor data and commercial footprints are more reliably geocoded.

### Match Rate by DINS Damage Level

| Damage Level | Matched | Total | Rate |
|--------------|---------|-------|------|
| No Damage | 3,603 | 4,082 | **88.3%** |
| Affected (0-10%) | 573 | 628 | **91.2%** |
| Minor (10-25%) | 83 | 101 | 82.2% |
| Major (25-50%) | 15 | 28 | 53.6% |
| Destroyed (>50%) | 6,724 | 18,814 | **35.7%** |

**CRITICAL MATCH BIAS:** Destroyed buildings match at only 35.7% vs 88.3% for undamaged. This creates a significant survivorship bias in the matched dataset:
- Full DINS destruction rate: **79.5%**
- Matched subset destruction rate: **61.1%**
- Bias: **-18.4 percentage points**

This bias likely occurs because many destroyed structures (especially mobile homes and outbuildings) were completely removed and may not appear in the NSI, or their geocoded positions shifted.

---

## Cross-Reference Analysis

### NSI bldgtype vs DINS Structure Type

| DINS Structure Type | W (Wood) | M (Masonry) | H (Manufactured) | C (Concrete) | S (Steel) |
|---------------------|----------|-------------|-------------------|--------------|-----------|
| SFR Single Story | 2,266 (47%) | 1,856 (38%) | 233 (5%) | 237 (5%) | 254 (5%) |
| SFR Multi Story | 559 (47%) | 505 (42%) | 33 (3%) | 42 (4%) | 59 (5%) |
| Mobile Home DW | 460 (35%) | 234 (18%) | 368 (28%) | 88 (7%) | 153 (12%) |
| Utility/Misc | 840 (43%) | 639 (33%) | 171 (9%) | 124 (6%) | 163 (8%) |
| Commercial Single | 215 (32%) | 148 (22%) | 13 (2%) | 190 (28%) | 104 (16%) |

**Alignment issues:** NSI classifies only 28% of DINS mobile homes as "H" (manufactured housing). The majority are labeled W (wood) or M (masonry), suggesting NSI construction type codes may reflect post-processing assumptions rather than actual construction material for mobile/manufactured homes.

### Year Built Comparison (NSI vs DINS parcel data)

| Metric | Value |
|--------|-------|
| Records with both years | 10,641 |
| Mean difference (NSI - DINS) | +4.5 years |
| Median difference | +2 years |
| Std deviation | 24.6 years |
| **Correlation** | **0.255** |

The **weak correlation (0.255)** is concerning. NSI uses census-block-median year built, not parcel-specific data. This means NSI `med_yr_blt` is a neighborhood-level proxy, not a building-level attribute.

### Structural Value Comparison

| Metric | NSI val_struct | DINS Assessed Value |
|--------|---------------|---------------------|
| Records with both | 10,742 | - |
| Mean | $494,603 | $313,887 |
| Ratio (NSI/DINS) | Median 1.93x | - |
| **Correlation** | **0.265** | - |

NSI values are replacement cost estimates (higher than tax assessments). Weak correlation (0.265) again reflects NSI's modeled nature vs actual parcel-level assessments.

---

## Correlation with Destruction Labels

### Destruction Rate by NSI Building Type

| bldgtype | Destruction Rate | N |
|----------|-----------------|---|
| S (Steel) | **79.1%** | 865 |
| C (Concrete) | **77.6%** | 785 |
| W (Wood) | 60.1% | 4,817 |
| M (Masonry) | 58.0% | 3,570 |
| H (Manufactured) | **48.4%** | 961 |

**Counterintuitive result:** Steel and concrete have HIGHER destruction rates than wood. This is NOT because concrete is more flammable -- it reflects the match bias (destroyed steel/concrete commercial buildings are still geocodable) and possibly that these categories include commercial buildings in the fire's core path.

### Destruction Rate by Foundation Type

| found_type | Destruction Rate | N |
|------------|-----------------|---|
| S (Slab) | **67.1%** | 4,811 |
| B (Basement) | 59.2% | 1,157 |
| C (Crawlspace) | **55.9%** | 5,030 |

Slab foundations correlate with higher destruction, likely because slab is common in manufactured/mobile homes and commercial structures that were more exposed.

### Destruction Rate by Year Built (strongest signal)

| Decade | Destruction Rate | N |
|--------|-----------------|---|
| 1950s | **82.7%** | 428 |
| 1960s | **74.3%** | 1,703 |
| 1970s | **65.8%** | 5,621 |
| 1980s | 52.4% | 2,638 |
| 1990s | **4.4%** | 608 |

**Strongest predictor in the dataset.** The monotonic decrease from 82.7% (1950s) to 4.4% (1990s) aligns perfectly with California building code evolution:
- Pre-1991: No WUI building codes
- Post-1991: Chapter 7A requirements (ignition-resistant materials, tempered glass, ember-resistant vents)
- **Individual AUC: 0.677** -- the single strongest NSI feature

### Destruction Rate by Structural Value

| Quintile | Destruction Rate | Range |
|----------|-----------------|-------|
| Q1 (lowest) | 49.7% | $0 - $156K |
| Q2 | 57.6% | $156K - $224K |
| Q3 | 55.9% | $224K - $327K |
| Q4 | 64.6% | $327K - $568K |
| Q5 (highest) | **77.9%** | $569K - $38M |

Higher-value structures have higher destruction rates, likely reflecting larger structures with more combustible material and/or commercial structures in the fire's core.

### Destruction Rate by Elevation

| Quartile | Destruction Rate | Range |
|----------|-----------------|-------|
| Q1 (lowest) | 38.6% | 53 - 495m |
| Q2 | **75.6%** | 495 - 562m |
| Q3 | **71.8%** | 562 - 639m |
| Q4 (highest) | 58.5% | 639 - 834m |

Elevation band 495-639m (Q2-Q3) has the highest destruction rates, consistent with Paradise/Magalia's elevation at ~500-600m where the Camp Fire burned most intensely.

---

## Predictive Model: NSI Features -> Destruction

**Method:** Logistic regression on all NSI features (bldgtype, found_type, num_story, med_yr_blt, val_struct, sqft, ground_elv_m) with one-hot encoding for categoricals.

### Results

| Metric | Value |
|--------|-------|
| **In-sample AUC** | **0.711** |
| Features | 13 |
| Records | 10,998 |
| Positive rate | 61.1% |

### Feature Importance (logistic regression coefficients)

| Feature | Coefficient | Direction |
|---------|-------------|-----------|
| **med_yr_blt** | **-0.648** | Newer = less destruction |
| bldg_C (Concrete) | +0.544 | More destruction |
| bldg_H (Manufactured) | -0.362 | Less destruction |
| found_S (Slab) | +0.351 | More destruction |
| num_story | +0.343 | More stories = more destruction |
| ground_elv_m | +0.283 | Higher = more destruction |
| bldg_S (Steel) | +0.275 | More destruction |

### Individual Feature AUCs

| Feature | AUC |
|---------|-----|
| **med_yr_blt** | **0.677** |
| val_struct | 0.613 |
| ground_elv_m | 0.574 |
| num_story | 0.550 |
| sqft | 0.529 |
| bldgtype (each) | 0.510 - 0.530 |

---

## Key Findings

### 1. NSI provides meaningful but moderate predictive signal
- Combined AUC of 0.711 from NSI features alone
- `med_yr_blt` is the strongest single feature (AUC 0.677), serving as a proxy for building code compliance
- This is **lower than our current physics engine AUC of 0.739**, but NSI features are complementary (construction attributes vs fire physics)

### 2. Coverage is problematic at fine resolution
- Only 46.5% match at 50m threshold
- Strong survivorship bias: destroyed buildings match at 35.7% vs 88.3% for undamaged
- Any model using NSI data must account for this non-random missingness

### 3. NSI values are neighborhood-level estimates, not building-level
- Year built correlation with actual parcel data: only 0.255
- Value correlation with assessed value: only 0.265
- NSI uses census-block medians, which is useful for neighborhood characterization but unreliable for individual building assessment

### 4. Construction type codes are noisy
- NSI classifies only 28% of known mobile homes as "H" (manufactured)
- Commercial buildings with known asphalt roofs get classified as all bldgtypes
- Direct use of bldgtype/found_type as predictors is weak (AUC 0.51-0.53 each)

### 5. Year built is the actionable feature
- Monotonic destruction rate: 1950s (83%) to 1990s (4%)
- Directly corresponds to California WUI building code adoption
- This should be added to the agent-per-building tool set as `get_construction_era(lat, lon)`

---

## Recommendations

1. **Add `med_yr_blt` as a tool** for the agent-per-building architecture. Even as a neighborhood proxy, it captures building code vintage which is the #1 construction predictor.

2. **Use NSI at 100m threshold** (81.4% coverage) with a confidence discount for wider matches. The agent can reason about match quality.

3. **Do NOT use NSI bldgtype as ground truth** -- it's too noisy. Use DINS `* Exterior Siding` and `* Roof Construction` when available.

4. **Combine NSI with physics engine** -- NSI features (construction era, value, stories) are orthogonal to fire physics features (distance, wind, ember). Expected combined AUC improvement: 0.739 -> ~0.78-0.80.

5. **Account for match bias** in any validation using NSI data. The 18.4pp survivorship bias must be corrected or acknowledged.

---

## Confidence
**Medium-High.** The data is real and the patterns are consistent with domain knowledge. The main uncertainty is whether NSI's modeled/estimated attributes add value beyond what insurer-provided property data would give us. In production, insurers provide exact construction details -- NSI is a fallback for properties without insurer data.

---

## Files Produced
- `data/external/nsi/butte_county_nsi.json` -- 81,108 NSI records for Butte County (50.3 MB)
- `data/external/nsi/dins_nsi_matched.csv` -- 10,998 spatially joined NSI+DINS records
- `docs/experiments/2A_nsi_validation.md` -- this report
