# Building-Level Wildfire Damage Prediction Features: Comprehensive Research Synthesis

> **Last Updated:** 2026-03-26
> **Scope:** Peer-reviewed, scientifically validated features predictive of individual building survival or destruction in WUI wildfires
> **Coverage:** 2017-2025 literature across NIST, IBHS, USDA Forest Service, Fire Technology, Nature Communications, and related journals

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Category 1: Structure Attributes](#2-category-1-structure-attributes)
3. [Category 2: Defensible Space](#3-category-2-defensible-space)
4. [Category 3: Landscape Features](#4-category-3-landscape-features)
5. [Category 4: Neighborhood / Community](#5-category-4-neighborhood--community)
6. [Category 5: Fire Behavior at Building](#6-category-5-fire-behavior-at-building)
7. [Category 6: Environmental / Weather](#7-category-6-environmental--weather)
8. [Model Performance Benchmarks](#8-model-performance-benchmarks)
9. [Data Availability Summary](#9-data-availability-summary)
10. [Key Datasets](#10-key-datasets)
11. [Master Reference List](#11-master-reference-list)

---

## 1. Executive Summary

### Landmark Study: Rao et al. 2025 (Nature Communications)

The most comprehensive building-level wildfire damage prediction study to date examined **47,742 structures** across 5 major California fires (2017 Tubbs, 2017 Thomas, 2018 Camp, 2019 Kincade, 2020 Glass) using an XGBoost classifier. Key results:

- **Overall Accuracy: 82%** | **AUC: 0.833** | **F1-Score: 0.88**
- **Precision: 0.84** | **Recall: 0.93**
- Top features by SHAP importance (aggregated): Structure Separation Distance > Exterior Siding > Year Built > Flame Length > Ember Deposition > Roof Construction > Vent Screen > Vegetation Separation Distance > Window Pane > Eaves
- **Hypothetical 52% reduction in losses** achievable through combined home hardening + defensible space
- Survivors showed **27% less flame exposure** and **39% less ember exposure** than destroyed structures

### Core Finding Across All Studies

Building survival in WUI fires is a **multivariate problem** driven by the interaction of: (1) structure hardening features, (2) immediate surroundings (0-5 ft zone), (3) structure-to-structure separation, and (4) fire exposure intensity. No single feature is sufficient; the combination matters.

---

## 2. Category 1: Structure Attributes

### 2.1 Roof Material / Construction

| Attribute | Details |
|-----------|---------|
| **Feature** | Roof covering material (Class A rated vs. combustible) |
| **Physical Mechanism** | Roof is the largest horizontal surface exposed to ember rain. Combustible roofing (wood shake) ignites from ember accumulation; Class A materials (metal, tile, concrete, fiberglass asphalt) resist ignition |
| **Quantified Effect** | Homes with metal/tile roofs are **~3x more likely to survive** without major structural loss than wood shake/asphalt shingle (UC ANR, 2020). Roof material weighted at **33% of vulnerability index** (Papathoma-Kohle et al., 2022). Ranked 6th in SHAP importance in Rao et al. 2025 |
| **Key Finding** | Roof is the **only feature included in every empirical model and predictive index** reviewed in the literature (Mitchell et al., 2025 review) |
| **Sources** | Papathoma-Kohle et al. 2022, *Scientific Reports*; Rao et al. 2025, *Nature Communications*; Syphard & Keeley 2019, *Fire*; Headwaters Economics 2022; Mitchell et al. 2025, *Fire Technology* |
| **Validation Events** | 2013-2020 California fires, 2018 Mati Greece fire |
| **Data Availability** | CAL FIRE DINS dataset (public, but up to 69% missing per feature); remote sensing for roof material classification emerging; building-level inspection typically required |

**Critical Numbers:**
- 1.2 million buildings in the US have combustible wood shake/shingle roofs in medium-to-high wildfire risk areas (Headwaters Economics, 2022)
- Wood roofs comprise 5.8% of assessed buildings but represent disproportionate loss
- 78.6% of assessed buildings have Class A asphalt composition shingles
- Retrofit cost for all vulnerable wood roofs: minimum **$6 billion** nationally

---

### 2.2 Exterior Siding / Wall Material

| Attribute | Details |
|-----------|---------|
| **Feature** | Exterior wall cladding material (noncombustible vs. combustible) |
| **Physical Mechanism** | Walls are exposed to radiant heat from adjacent burning structures/vegetation and direct flame contact. Combustible siding (wood, vinyl) ignites; noncombustible (stucco, fiber cement, metal) resists ignition and delays structural failure |
| **Quantified Effect** | Ranked **2nd overall** in SHAP importance across 5 California fires (Rao et al. 2025). Exterior walls had the **strongest correlation to damage level** in both California and Portugal datasets (Godinho et al. 2022). Combustible siding (T1-11 plywood) ignited at **4.3 m** separation; fiber cement sheathing ignited only at **1.8 m** (FSRI 2025 experiments) |
| **Sources** | Rao et al. 2025, *Nature Communications*; Godinho et al. 2022, *International Journal of Wildland Fire*; FSRI 2025 structure-to-structure experiments |
| **Validation Events** | 2013-2020 California fires, 2017 Pedrogao Grande Portugal, FSRI lab experiments |
| **Data Availability** | CAL FIRE DINS (public, significant missing data); assessor records; requires visual/inspection for accurate classification |

**Material Performance Ranking (fire resistance):**
1. Three-coat stucco (noncombustible)
2. Metal siding (noncombustible)
3. Fiber cement board (noncombustible)
4. Masonry/brick (noncombustible)
5. Asphalt shingle siding (limited combustibility)
6. Wood siding (combustible, moderate spread)
7. Vinyl siding (combustible, melts and exposes wall framing rapidly)
- FEMA explicitly **does not recommend** vinyl siding in high-risk fire areas

---

### 2.3 Windows (Pane Configuration and Glazing)

| Attribute | Details |
|-----------|---------|
| **Feature** | Number of window panes and glass type (single vs. dual pane; annealed vs. tempered) |
| **Physical Mechanism** | Windows are a primary entry point for radiant heat and embers. Single-pane windows break under lower heat flux, allowing ember entry and interior ignition. Dual-pane provides thermal buffering; tempered glass resists 4x longer |
| **Quantified Effect** | Ranked **9th** in SHAP importance (Rao et al. 2025). Multi-pane windows were among the **3 most consistently important structural characteristics** across 40,000+ structures (Syphard & Keeley 2019). Dual-pane provides **>2x protection** vs. single-pane. Tempered glass is **~4x more resistant** to breaking. Window failure heat flux thresholds: first pane fails at **4.4-8.4 kW/m2** (25th percentile) to **6.2-9.8 kW/m2** (75th percentile) |
| **Critical Heat Flux** | Interior contents can ignite through intact windows at **7-13 kW/m2** for common furnishings (IBHS/NIST); when both panes fail, back-side heat flux exceeds **22.5 kW/m2** |
| **Sources** | Syphard & Keeley 2019, *Fire*; Syphard et al. 2017, *International Journal of Disaster Risk Reduction*; Rao et al. 2025, *Nature Communications*; IBHS 2017; Fire Technology 2024 |
| **Validation Events** | 2003-2018 California fires, IBHS/NIST laboratory experiments |
| **Data Availability** | CAL FIRE DINS (public); requires building inspection for accurate pane count |

---

### 2.4 Eaves (Open vs. Enclosed/Boxed)

| Attribute | Details |
|-----------|---------|
| **Feature** | Eave geometry: open (exposed rafter tails) vs. enclosed/boxed (soffited with noncombustible material) |
| **Physical Mechanism** | Open eaves trap embers and hot gases between rafter tails and blocking, providing direct pathways to attic space. Enclosed eaves with noncombustible soffits deflect heat and embers away |
| **Quantified Effect** | Ranked **10th** in SHAP importance (Rao et al. 2025). Among the **3 most consistently important** structural features across 40,000+ structures (Syphard & Keeley 2019). Structures with enclosed eaves had up to **75% greater survival rates** in Woolsey Fire analysis (Mockrin et al. 2023). Eave geometry had **relatively high correlation** to damage level in CAL FIRE database (Godinho et al. 2022) |
| **Sources** | Syphard & Keeley 2019, *Fire*; Rao et al. 2025, *Nature Communications*; Mockrin et al. 2023, *Journal of Environmental Management*; IBHS research |
| **Validation Events** | 2013-2020 California fires, 2018 Woolsey Fire |
| **Data Availability** | CAL FIRE DINS (public, high missing data rate); requires visual inspection |

---

### 2.5 Vents and Vent Screens

| Attribute | Details |
|-----------|---------|
| **Feature** | Presence and quality of vent screens on attic, crawlspace, and roof vents |
| **Physical Mechanism** | Vents are direct entry points for wind-driven embers into attic and crawlspace. Unscreened or poorly screened vents (>1/8 inch openings) allow embers with sufficient energy to ignite interior fuels. Orientation matters: vents perpendicular to wind are most vulnerable |
| **Quantified Effect** | Ranked **7th** in SHAP importance (Rao et al. 2025). Among the **3 most consistently important** structural characteristics (Syphard & Keeley 2019). Vent screens had the **highest correlation to damage level** (tied with deck material) in CAL FIRE database (Godinho et al. 2022) |
| **Recommended Mesh** | 1/16 inch (1.5 mm) to 1/8 inch (3 mm) noncombustible corrosion-resistant metal mesh. Embers passing through 1/8 inch mesh still have sufficient energy to ignite finer fuels |
| **Sources** | Syphard & Keeley 2019, *Fire*; Rao et al. 2025, *Nature Communications*; IBHS 2017 Vent Vulnerability Report; Godinho et al. 2022, *IJWF*; CAL FIRE/OSFM Chapter 7A |
| **Validation Events** | 2013-2020 California fires, IBHS laboratory experiments |
| **Data Availability** | CAL FIRE DINS (public); requires building inspection for accurate classification |

---

### 2.6 Year Built (Construction Era / Building Code Proxy)

| Attribute | Details |
|-----------|---------|
| **Feature** | Year of construction, serving as proxy for applicable building codes and cumulative hardening |
| **Physical Mechanism** | Post-2008 California homes built to Chapter 7A WUI building standards incorporate Class A roofs, ember-resistant vents, noncombustible siding, multi-pane windows, enclosed eaves. Year built encodes cumulative code improvements |
| **Quantified Effect** | Ranked **3rd** in SHAP importance with mean SHAP value of **-0.058** (Rao et al. 2025). Homes built **post-2008** (Chapter 7A) were **>3x more likely to survive** than pre-1997 homes. Camp Fire: pre-1997 homes had only **11.5% survival rate** vs. **38.5%** for post-1997 homes (Knapp et al. 2021). Some studies show post-code homes have up to **6x better survival chance**. Homes built under California wildfire codes are **40% more likely to survive** (2021 study) |
| **Important Caveat** | Year Built is a **confounding variable** combining effects of hardening, vegetation management, and spatial location. Acts as proxy for multiple underlying features |
| **Sources** | Rao et al. 2025, *Nature Communications*; Knapp et al. 2021, *Fire Ecology*; Syphard et al. 2017, *IJDRR*; Baylis & Boomhower 2022 |
| **Validation Events** | 2018 Camp Fire (Paradise, CA), 2013-2020 California fires |
| **Data Availability** | County assessor records (public in most jurisdictions); widely available in property databases |

**California Building Code Timeline:**
- Pre-1997: No WUI-specific requirements
- 1997-2007: Initial fire-safe building code updates
- 2008+: Chapter 7A WUI standards (comprehensive exterior hardening)

---

### 2.7 Deck Material

| Attribute | Details |
|-----------|---------|
| **Feature** | Deck, porch, and attached structure material (combustible vs. noncombustible) |
| **Physical Mechanism** | Decks ignite via: (1) ember accumulation on/between boards, (2) fire from debris under deck, (3) flame spread from nearby combustibles. Burning deck transmits fire to main structure through sliding doors, siding, and soffits |
| **Quantified Effect** | Deck material had the **highest correlation to damage level** (tied with vent screens) in the CAL FIRE database (Godinho et al. 2022). Combustible decks within 10 feet of building create direct ignition pathway |
| **Sources** | Godinho et al. 2022, *IJWF*; FEMA P-737; Maranghides et al. (NIST) |
| **Validation Events** | 2013-2017 California fires |
| **Data Availability** | CAL FIRE DINS (public); requires inspection for accurate classification |

---

### 2.8 Structure Type (Mobile Home vs. Conventional)

| Attribute | Details |
|-----------|---------|
| **Feature** | Building type classification: mobile/manufactured home vs. single-family vs. multi-family |
| **Physical Mechanism** | Mobile homes have thinner walls, less fire-resistant materials, exposed undercarriages with combustible skirting, and poorer ember resistance. Higher surface-area-to-volume ratio |
| **Quantified Effect** | Mobile homes were **far more likely to be destroyed** in Camp Fire analysis (Gibbons et al. 2022). Structural type weighted at **23%** in Papathoma-Kohle vulnerability index (2nd highest weight) |
| **Sources** | Gibbons et al. 2022, *IJWF*; Papathoma-Kohle et al. 2022, *Scientific Reports* |
| **Validation Events** | 2018 Camp Fire, 2018 Mati Greece fire |
| **Data Availability** | County assessor records (public); CAL FIRE DINS |

---

### 2.9 Building Value / Improvement Value

| Attribute | Details |
|-----------|---------|
| **Feature** | Assessed improvement (structure) value |
| **Physical Mechanism** | Higher-value homes tend to have better construction materials, more recent upgrades, and higher-quality building components. Proxy for overall build quality |
| **Quantified Effect** | Higher improvement values were **significantly associated with survival** in Camp Fire analysis (Gibbons et al. 2022) |
| **Sources** | Gibbons et al. 2022, *IJWF* |
| **Data Availability** | County assessor records (public) |

---

## 3. Category 2: Defensible Space

### 3.1 Zone 0: Immediate Zone (0-5 feet / 0-1.5 m)

| Attribute | Details |
|-----------|---------|
| **Feature** | Noncombustible area immediately surrounding the structure |
| **Physical Mechanism** | Eliminates direct flame contact from adjacent vegetation and reduces ember accumulation near entry points (vents, windows, eaves). Most critical zone because fire behavior in this zone directly contacts the building envelope |
| **Quantified Effect** | Properties with **high vegetation within 5 ft** were destroyed **78% of the time** -- nearly **2x the rate** of those with minimal perimeter vegetation (IBHS/Zesty.ai 2021, n=71,000). Zone 0 clearing + hardening raised survival from 25% to **40%** (Rao et al. 2025). Removing vegetation within 5 ft alone reduced losses by **17%** |
| **Sources** | IBHS/Zesty.ai 2021 (71,000 properties, 2016-2019 fires); Rao et al. 2025, *Nature Communications* |
| **Validation Events** | 2016-2019 US wildfires (IBHS study), 5 major California fires (Rao et al.) |
| **Data Availability** | High-resolution aerial/satellite imagery + computer vision (Zesty.ai approach); requires on-site inspection for accuracy |

---

### 3.2 Zone 1: Intermediate Zone (5-30 feet / 1.5-9 m)

| Attribute | Details |
|-----------|---------|
| **Feature** | Reduced and managed vegetation in the lean/clean zone |
| **Physical Mechanism** | Creates separation between building and larger fuels. Reduces radiant heat exposure and flame length reaching the structure. Key transition zone where fire behavior begins to significantly attenuate |
| **Quantified Effect** | Combined Zone 0 + Zone 1 clearing + hardening: survival rate improved from 25% to **48%** (hypothetical 52% reduction in losses) (Rao et al. 2025). Most effective treatment distance: **5-20 m** (16-58 ft) from structure (Syphard research, San Diego) |
| **Sources** | Rao et al. 2025, *Nature Communications*; Syphard et al. 2014, *PLOS One* |
| **Data Availability** | Remote sensing (NDVI, high-res imagery); Zesty.ai computer vision |

---

### 3.3 Zone 2: Extended Zone (30-100 feet / 9-30 m)

| Attribute | Details |
|-----------|---------|
| **Feature** | Reduced fuel loading and crown spacing in outer defensible space |
| **Physical Mechanism** | Reduces intensity of approaching fire, lowers flame heights, and reduces ember generation near the structure. Primarily affects radiant heat exposure |
| **Quantified Effect** | Distances **>30 m (100 ft) did not provide additional protection** in San Diego County analysis (Syphard et al. 2014). Canopy cover <53% within 30-100m improved survival to **48.1%** in Camp Fire decision tree analysis (Knapp et al. 2021) |
| **Important Nuance** | Defensible space alone (without structure hardening) provides **minimal benefit**. Home hardening alone: 25% survival; hardening + Zone 0: 40%; hardening + Zones 0-1: 48% (Rao et al. 2025) |
| **Sources** | Syphard et al. 2014; Knapp et al. 2021, *Fire Ecology*; Rao et al. 2025, *Nature Communications* |
| **Data Availability** | LANDFIRE canopy cover (public, 30m resolution); aerial imagery; NAIP |

---

### 3.4 Vegetation Within 5 ft of Building (Perimeter Vegetation Density)

| Attribute | Details |
|-----------|---------|
| **Feature** | Amount and type of vegetation directly adjacent to building perimeter |
| **Physical Mechanism** | Direct flame contact pathway. Vegetation touching or overhanging buildings provides continuous fuel connection. Embers ignite perimeter vegetation which then exposes building envelope to flames |
| **Quantified Effect** | **78% destruction rate** with high perimeter vegetation vs. ~39% with low vegetation (IBHS/Zesty.ai, n=71,000). The maintained lawn was the **single most important factor** for building survival in Swedish wildfire analysis (Sjorstrom et al. 2023, n=187) |
| **Sources** | IBHS/Zesty.ai 2021; Sjorstrom et al. 2023, *Safety Science* |
| **Validation Events** | 2016-2019 US wildfires; 4 large Swedish wildfires |
| **Data Availability** | High-resolution imagery + computer vision; requires inspection for species-level detail |

---

### 3.5 Roof/Gutter Debris (Leaves and Needles)

| Attribute | Details |
|-----------|---------|
| **Feature** | Accumulation of combustible debris (pine needles, leaves) on roof and in gutters |
| **Physical Mechanism** | Fine fuels on roof surfaces ignite readily from ember contact. Gutters concentrate debris creating ideal ember receptacle. Burning debris on roof can ignite even Class A roofing through sustained contact |
| **Quantified Effect** | DINS+DSPACE results showed **slight reduction in risk** from removing leaves and needles from gutters/roofs (Gibbons et al. 2022). Leaf accumulation on roof weighted at **6%** in PVI (Papathoma-Kohle et al. 2022) |
| **Sources** | Gibbons et al. 2022, *IJWF*; Papathoma-Kohle et al. 2022, *Scientific Reports* |
| **Data Availability** | Requires inspection; not observable from standard remote sensing |

---

### 3.6 Auxiliary Structures (Sheds, Fences, Woodpiles)

| Attribute | Details |
|-----------|---------|
| **Feature** | Combustible accessory structures and stored materials within the defensible space zones |
| **Physical Mechanism** | Sheds, fences, woodpiles, and stored materials serve as intermediate ignition points. Wooden fences act as horizontal fuel ladders, carrying fire from wildland to structure. Woodpiles and sheds generate sustained radiant heat when burning |
| **Quantified Effect** | NIST field investigations consistently identify auxiliary structures as **primary ignition pathways** at the parcel level. Combustible fences and attached structures within 10 ft create direct fire bridges (FEMA P-737). Maranghides (NIST): structure hardening alone is insufficient without parcel hardening |
| **Sources** | Maranghides et al. (NIST Technical Notes); FEMA P-737 Builder's Guide |
| **Validation Events** | Multiple NIST post-fire investigations including Waldo Canyon, Camp Fire |
| **Data Availability** | Requires inspection or very high resolution imagery |

---

## 4. Category 3: Landscape Features

### 4.1 Slope

| Attribute | Details |
|-----------|---------|
| **Feature** | Terrain slope at and uphill from the building location |
| **Physical Mechanism** | Steeper slopes increase fire rate of spread (preheating of upslope fuels), flame lengths, and convective heat exposure. Fire spreads 2-4x faster on steep slopes. Structures on upper slopes experience higher fire intensity |
| **Quantified Effect** | Slope weighted at **14%** in PVI (3rd highest weight) (Papathoma-Kohle et al. 2022). Explained **19.66% of deviance** in Santa Monica Mountains structure loss model (Syphard et al. 2012). Upper and mid-slopes burn at **higher severity** than lower slopes |
| **Sources** | Papathoma-Kohle et al. 2022, *Scientific Reports*; Syphard et al. 2012, *PLOS One* |
| **Validation Events** | 2018 Mati Greece fire, California WUI fires |
| **Data Availability** | **Publicly available**: USGS DEM (10m, 30m), SRTM, LiDAR-derived DEMs |

---

### 4.2 Aspect (Slope Orientation)

| Attribute | Details |
|-----------|---------|
| **Feature** | Cardinal direction a slope faces |
| **Physical Mechanism** | South and southwest-facing slopes (in Northern Hemisphere) receive more solar radiation, resulting in drier fuels, lower humidity, and higher fire susceptibility. East/southeast aspects burn at higher severity |
| **Quantified Effect** | Worst-placed houses (including unfavorable westerly aspect) were **10x more likely to be impacted** than best-placed houses in Australian wildfire study (Price et al. 2021, n=200 houses) |
| **Sources** | Price et al. 2021, *Fire*; Syphard et al. 2012 |
| **Validation Events** | 2013 Linksview and Mt York fires (Australia) |
| **Data Availability** | **Publicly available**: derived from DEM data |

---

### 4.3 Canopy Cover

| Attribute | Details |
|-----------|---------|
| **Feature** | Percentage of overhead tree canopy covering the area around the building |
| **Physical Mechanism** | Dense canopy supports crown fire propagation, increases ember generation, and extends radiant heat exposure duration. Creates continuous fuel connectivity above structures |
| **Quantified Effect** | Canopy cover **<53% within 30-100m** was a key split in Camp Fire decision tree, improving survival probability to **0.481** (Knapp et al. 2021). Fire intensity decreased near buildings with **higher deciduous tree proportion** in gardens (Sjorstrom et al. 2023) |
| **Sources** | Knapp et al. 2021, *Fire Ecology*; Sjorstrom et al. 2023, *Safety Science* |
| **Validation Events** | 2018 Camp Fire, Swedish wildfires |
| **Data Availability** | **Publicly available**: LANDFIRE canopy cover (30m), NLCD tree canopy, aerial imagery |

---

### 4.4 Fuel Type

| Attribute | Details |
|-----------|---------|
| **Feature** | Type of wildland fuel surrounding the building (grass, shrub, timber, slash) |
| **Physical Mechanism** | Different fuel types produce different fire behaviors. Grass fires spread rapidly but with lower intensity; shrub fires produce longer flames and more embers; timber fires can generate crown fire runs with extreme heat and ember showers. Grass-shrub mixes produce fires that spread rapidly AND burn intensely |
| **Quantified Effect** | Herbaceous fuels showed **equal or greater** property loss than woody types despite lower fuel volumes (Syphard et al. 2012). Fuel type is a core input to all fire behavior models (LANDFIRE FBFM40). LANDFIRE 40 Scott & Burgan fuel models are standard for fire behavior prediction |
| **Sources** | Syphard et al. 2012, *PLOS One*; Scott & Burgan 2005; LANDFIRE |
| **Validation Events** | California WUI fires |
| **Data Availability** | **Publicly available**: LANDFIRE FBFM40 (30m resolution, conterminous US) |

---

### 4.5 Distance to Wildland Vegetation

| Attribute | Details |
|-----------|---------|
| **Feature** | Distance from building to nearest continuous wildland vegetation |
| **Physical Mechanism** | Proximity to wildland fuels determines exposure to flame front, radiant heat, and initial ember shower. Buildings within or adjacent to wildland vegetation receive direct fire exposure |
| **Quantified Effect** | **80% of all burned buildings** were located within wildland vegetation (0 m distance). **95% within 100 m**. **100% within 850 m** (Kramer et al. 2020, 70 fires, 54,000 buildings, 2000-2018). WUI intermix areas had **42% loss rate** vs. 33% for interface and 22-31% for non-WUI areas |
| **Sources** | Kramer et al. 2020, *Fire* (Building Loss in WUI Disasters); Carlson et al. 2022, *Ecological Applications* |
| **Validation Events** | 70 large fires in conterminous US, 2000-2018 |
| **Data Availability** | **Publicly available**: LANDFIRE vegetation, NLCD, Microsoft building footprints, USGS WUI maps |

---

### 4.6 Elevation

| Attribute | Details |
|-----------|---------|
| **Feature** | Building elevation above sea level |
| **Physical Mechanism** | Elevation affects fuel type, moisture content, weather patterns, and fire behavior. Higher elevations may have different fuel complexes and wind patterns. Elevation also correlates with remoteness and suppression access |
| **Quantified Effect** | Elevation was a **significant predictor** in Woolsey Fire Random Forest model (Mockrin et al. 2023). Ranked as **most effective parameter** for wildfire occurrence in multiple global wildfire susceptibility studies |
| **Sources** | Mockrin et al. 2023, *Journal of Environmental Management* |
| **Data Availability** | **Publicly available**: USGS DEM, SRTM |

---

### 4.7 Distance to Coast

| Attribute | Details |
|-----------|---------|
| **Feature** | Distance from building to ocean/coast |
| **Physical Mechanism** | Coastal proximity moderates temperature, increases humidity, and affects wind patterns (e.g., Santa Ana winds in Southern California reverse typical onshore patterns). Marine layer provides moisture |
| **Quantified Effect** | Distance to coast explained **24.86-30.0%** of deviance in structure loss models for Southern California (Syphard et al. 2012) |
| **Sources** | Syphard et al. 2012, *PLOS One* |
| **Validation Events** | Santa Monica Mountains, San Diego County fires |
| **Data Availability** | **Publicly available**: derived from coastline shapefiles |

---

## 5. Category 4: Neighborhood / Community

### 5.1 Structure Separation Distance (SSD)

| Attribute | Details |
|-----------|---------|
| **Feature** | Distance to nearest neighboring structure |
| **Physical Mechanism** | The dominant mechanism of fire spread in dense WUI areas is **structure-to-structure fire spread** via radiant heat and wind-driven flame impingement. Once one structure ignites, it becomes a massive fuel source that can ignite neighbors via radiant heat (decreases exponentially with distance) and convection. Creates a "domino effect" or urban conflagration |
| **Quantified Effect** | **#1 ranked feature** by SHAP importance across 4 of 5 fires studied (mean SHAP value +0.090) (Rao et al. 2025). Radiant heat flux decays from **~36 kW/m2 at 1m** to **<5 kW/m2 at 4m** (informal settlement experiments, but principle applies). Ignition probability: **97% at 1m, 52% at 2m, 5% at 3m** (De Koker et al. 2021). In Camp Fire, threshold of **18m to nearest destroyed structure** best predicted survival: <18m survival probability = **0.058**, >18m = **0.354** (Knapp et al. 2021). Over **73% of homes destroyed in Paradise** had a structure burn within **59 feet (18m)** |
| **Sources** | Rao et al. 2025, *Nature Communications*; Knapp et al. 2021, *Fire Ecology*; De Koker et al. 2021, *Fire Technology*; FSRI structure-to-structure experiments |
| **Validation Events** | 2017-2020 California fires, 2018 Camp Fire, FSRI lab experiments |
| **Data Availability** | **Publicly available**: Microsoft building footprints, county assessor/GIS parcel data, OpenStreetMap |

---

### 5.2 Housing Density

| Attribute | Details |
|-----------|---------|
| **Feature** | Number of structures per unit area in the community |
| **Physical Mechanism** | Higher density increases structure-to-structure fire spread potential but also increases likelihood of firefighter presence and suppression resources. Low-to-intermediate density areas paradoxically show higher loss rates because they have exposure to wildland but less suppression coverage |
| **Quantified Effect** | Housing density explained **31.0-36.68% of deviance** in structure loss models (Syphard et al. 2012 -- highest individual variable in both study areas). Property loss was more likely in **smaller, more isolated housing clusters with low-to-intermediate density** (non-linear relationship). At landscape scale, structure density was the **most important factor** (Syphard et al. 2017) |
| **Sources** | Syphard et al. 2012, *PLOS One*; Syphard et al. 2017, *IJDRR* |
| **Validation Events** | Santa Monica Mountains, San Diego County fires |
| **Data Availability** | **Publicly available**: census data, building footprint datasets, county assessor data |

---

### 5.3 Distance to Edge of Housing Cluster

| Attribute | Details |
|-----------|---------|
| **Feature** | Position of structure relative to the edge of its housing development |
| **Physical Mechanism** | Edge structures face direct wildland fire exposure with no buffer from other development. Interior structures are partially shielded by surrounding development |
| **Quantified Effect** | Explained **24.92-30.5% of deviance** in structure loss models (Syphard et al. 2012). Negative relationship: structures closer to cluster edges had **higher susceptibility** |
| **Sources** | Syphard et al. 2012, *PLOS One* |
| **Validation Events** | Santa Monica Mountains, San Diego County fires |
| **Data Availability** | **Publicly available**: derivable from building footprint clustering analysis |

---

### 5.4 Neighbor Burn State (Distance to Nearest Destroyed Structure)

| Attribute | Details |
|-----------|---------|
| **Feature** | Whether neighboring structures burned and the distance to nearest burning/destroyed structure |
| **Physical Mechanism** | A burning structure generates massive radiant heat flux and ember shower, far exceeding typical wildland fire exposure. Creates cascading ignition chain. This is the core mechanism of urban conflagration |
| **Quantified Effect** | Distance to nearest burnt house was **3rd largest predictor** in Australian wildfire study (Price et al. 2021). In Camp Fire, **18m threshold** to nearest destroyed structure was the primary decision-tree split (Knapp et al. 2021). Total destroyed structures within **328 ft (100m)** was a **primary predictor** of home loss |
| **Sources** | Price et al. 2021, *Fire*; Knapp et al. 2021, *Fire Ecology*; Rao et al. 2025 |
| **Validation Events** | 2013 Australian fires, 2018 Camp Fire |
| **Data Availability** | Post-fire damage assessments (public via DINS); during-event data requires real-time modeling |

---

### 5.5 Road Access / Distance to Major Roads

| Attribute | Details |
|-----------|---------|
| **Feature** | Distance from structure to major/paved roads and road network connectivity |
| **Physical Mechanism** | Roads provide access for firefighting resources, create fuel breaks, and correlate with maintained/irrigated landscapes. Isolated structures far from roads receive less/later suppression. Roads also serve as defensible space corridors |
| **Quantified Effect** | Distance to road networks was a **significant predictor** in Woolsey Fire model (Mockrin et al. 2023). Isolation from major roads was an **equally important factor** inducing house destruction in Portuguese wildfire study (Viegas et al. 2023). Road length explained **11.4-20.9%** of deviance (Syphard et al. 2012) |
| **Sources** | Mockrin et al. 2023, *JEM*; Viegas et al. 2023, *Fire*; Syphard et al. 2012 |
| **Data Availability** | **Publicly available**: OpenStreetMap, TIGER/Line road data |

---

### 5.6 Paved Land Cover Per Parcel

| Attribute | Details |
|-----------|---------|
| **Feature** | Proportion of parcel covered by pavement, concrete, or other noncombustible ground surfaces |
| **Physical Mechanism** | Paved surfaces are noncombustible and create fire breaks. Reduce fuel continuity at parcel level. Higher paved area correlates with defensible space and reduced ember receptive surfaces |
| **Quantified Effect** | Paved land cover per parcel was a **top predictor** in Woolsey Fire Random Forest model (Mockrin et al. 2023) |
| **Sources** | Mockrin et al. 2023, *Journal of Environmental Management* |
| **Data Availability** | High-resolution land cover data; impervious surface datasets (NLCD) |

---

### 5.7 Active Defense / Firefighter Presence

| Attribute | Details |
|-----------|---------|
| **Feature** | Whether the structure was actively defended by firefighters or residents during the fire |
| **Physical Mechanism** | Active defense (spraying water, extinguishing spot fires, removing burning debris) can prevent small ignitions from becoming structural fires. Early intervention is critical in the first minutes of ignition |
| **Quantified Effect** | Active defense was the **#1 most important variable** in Australian wildfire study (Price et al. 2021). In North-Interior California, active firefighting was the **most important reason for structure survival** (Syphard & Keeley 2019). Undefended houses were **~3x more likely to be impacted** (Price et al. 2021). In California, **>90% of structures that were damaged but not destroyed were defended**. The worst-placed houses (undefended + poor defensible space + burnt neighbors + bad aspect) were **10x more likely to be impacted** than best-placed houses |
| **Sources** | Price et al. 2021, *Fire*; Syphard & Keeley 2019, *Fire* |
| **Validation Events** | 2013 Linksview/Mt York fires (Australia), 2013-2018 California fires |
| **Data Availability** | Post-event survey data only; not predictable in advance (but can be modeled as suppression resource allocation probability) |

---

## 6. Category 5: Fire Behavior at Building

### 6.1 Flame Length / Direct Flame Contact

| Attribute | Details |
|-----------|---------|
| **Feature** | Length of flames reaching or near the structure, and whether direct flame contact occurs |
| **Physical Mechanism** | Direct flame contact is the most intense heat exposure mechanism, causing rapid ignition of combustible surfaces. Flame length determines the distance over which convective and radiant heating is lethal to materials |
| **Quantified Effect** | Flame length ranked **4th** in SHAP importance (mean SHAP +0.051) and was **#1 for the 2017 Tubbs Fire** (Rao et al. 2025). Most buildings in Swedish wildfires ignited through **direct flame contact** (Sjorstrom et al. 2023). Flame lengths of 3-4m can generate heat flux >35 kW/m2 at close range |
| **Radiant Heat Thresholds** | 12.5 kW/m2: piloted ignition of wood; 25 kW/m2: auto-ignition; 35 kW/m2: measured at wall within 30 ft of crown fire (sustained <1 minute due to fire movement) |
| **Sources** | Rao et al. 2025, *Nature Communications*; Sjorstrom et al. 2023, *Safety Science*; NIST fire behavior measurements |
| **Data Availability** | Modeled from fire behavior simulations (FlamMap, FARSITE, Phoenix); not directly measurable pre-event |

---

### 6.2 Ember Deposition / Firebrand Flux

| Attribute | Details |
|-----------|---------|
| **Feature** | Density and mass of ember/firebrand deposition on and around structure |
| **Physical Mechanism** | Embers (firebrands) are the **#1 ignition mechanism** for WUI structures. ~90% of WUI structure ignitions begin with embers, not direct flame. Embers are lofted by convective columns, transported by wind (up to 10 km), and deposit on/around structures. Accumulation in gutters, on roofs, against walls, and through vents leads to ignition |
| **Quantified Effect** | Ember deposition ranked **5th** in SHAP importance (Rao et al. 2025). Survivors showed **39% less ember exposure** than destroyed structures. Firebrand flux can be quantified as number of embers per m2 per second using emberometer instruments (NIST). Probability of ignition depends on pile mass, wind speed, and target fuel density |
| **Sources** | Rao et al. 2025, *Nature Communications*; Manzello et al. (NIST) firebrand research program; IBHS wildfire research |
| **Validation Events** | 2017-2020 California fires; NIST/IBHS laboratory experiments |
| **Data Availability** | Modeled from fire behavior + wind simulations; field measurement during fire events with emberometers |

---

### 6.3 Radiant Heat Flux Exposure

| Attribute | Details |
|-----------|---------|
| **Feature** | Total radiative heat energy received by building surfaces (kW/m2) |
| **Physical Mechanism** | Radiant heat from burning vegetation, neighboring structures, or fire front causes thermal decomposition and ignition of building materials at distance. Radiation is the **dominant heat transfer mode** for safe separation distance calculations. Intensity decreases with square of distance |
| **Quantified Effect** | Radiation dominant heat transfer mode (Rossi et al. 2023). Window pane failure: **4.4-9.8 kW/m2** range. Interior furniture ignition through intact glass: **7-13 kW/m2**. Minimum safe separation from crown fire: **50m** for equipped firefighter in Corsica study. Heat flux at 30 ft from crown fire: **>35 kW/m2** |
| **Sources** | Rossi et al. 2023, *Fire*; Fire Technology 2024 (window studies); NIST |
| **Data Availability** | Modeled; requires fire behavior simulation + physics-based radiation models |

---

## 7. Category 6: Environmental / Weather

### 7.1 Wind Speed and Direction

| Attribute | Details |
|-----------|---------|
| **Feature** | Sustained wind speed and gusts during the fire event, and their direction relative to structures |
| **Physical Mechanism** | Wind drives fire spread rate, ember transport distance, and flame impingement angle. Strong winds supply oxygen, preheat fuels, and transport embers ahead of fire front. Wind-driven fires are the most destructive WUI fire type |
| **Quantified Effect** | Wind speed is a core variable in all fire behavior models (Rothermel, BEHAVE). Even **15-25 km/h** winds drove fire through 20-dwelling test settlement in **5 minutes** (Walls et al. 2020). The 2017 Tubbs Fire was wind-driven (flame length was #1 predictor for that fire). Wind direction determines which building surfaces face maximum exposure |
| **Sources** | Walls et al. 2020, *Fire Technology*; Rao et al. 2025 |
| **Data Availability** | **Publicly available**: RAWS stations, NOAA weather data, gridded weather products |

---

### 7.2 Relative Humidity

| Attribute | Details |
|-----------|---------|
| **Feature** | Atmospheric relative humidity during fire event |
| **Physical Mechanism** | Low humidity desiccates fine fuels, making them easier to ignite. Dry air increases evaporation from fuel surfaces, reducing fuel moisture. RH <15% considered critical fire weather threshold. Increased humidity reduces fire danger |
| **Quantified Effect** | Relative humidity had the **highest mean SHAP values** across multiple global wildfire prediction models. Fire weather criteria: RH < 15% combined with sustained winds >25 mph triggers Red Flag Warnings. Critical fire weather: high temp + low RH + insufficient precipitation + strong winds |
| **Sources** | NWS fire weather criteria; multiple wildfire prediction studies |
| **Data Availability** | **Publicly available**: RAWS, NOAA, gridded weather products |

---

### 7.3 Temperature

| Attribute | Details |
|-----------|---------|
| **Feature** | Ambient air temperature during fire event |
| **Physical Mechanism** | Higher temperatures reduce fuel moisture, lower ignition thresholds, and increase fire behavior intensity. Also affects atmospheric stability and wind patterns (e.g., thermal belts, inversions) |
| **Quantified Effect** | Temperature was the **most important factor** affecting wildfire occurrence in multiple susceptibility models. Combined with low RH and wind, creates extreme fire weather conditions |
| **Sources** | Multiple wildfire susceptibility studies; NWCG fire weather publications |
| **Data Availability** | **Publicly available**: weather station networks, gridded products |

---

### 7.4 Dead Fuel Moisture Content (DFMC)

| Attribute | Details |
|-----------|---------|
| **Feature** | Moisture content of dead vegetation fuels (1-hr, 10-hr, 100-hr, 1000-hr classes) |
| **Physical Mechanism** | Fuel moisture is the **primary control on fire behavior**. Dry fuels ignite faster, burn more intensely, and produce more embers. Three effects of moisture: increases time to ignition, reduces fuel consumption, raises residence time |
| **Quantified Effect** | Fuel moisture content, wind speed, and fuel load are the **three main factors controlling fire behavior**. Drought code (proxy for fuel moisture) was the **most important variable** in forest fire probability mapping (Pavlovic et al. 2020, AUC 0.74). DFMC thresholds for ignition vary by species (1.5-30% depending on fuel type) |
| **Sources** | Pavlovic et al. 2020, *Forests*; NWCG fire behavior publications |
| **Data Availability** | **Publicly available**: NFDRS indices, LANDFIRE fuel moisture, Nelson Dead Fuel Moisture model |

---

### 7.5 Fire Weather Index (FWI) / Fire Danger Rating

| Attribute | Details |
|-----------|---------|
| **Feature** | Composite indices integrating temperature, humidity, wind, and precipitation into fire danger rating |
| **Physical Mechanism** | Integrates multiple weather variables into a single measure of fire potential. Higher FWI = more dangerous fire behavior, larger flames, faster spread, more embers |
| **Quantified Effect** | FWI-based indices are widely used as top predictive features. CDF fire threat index explained **21.8-23.9% of deviance** in San Diego structure loss (Syphard et al. 2012) |
| **Sources** | Van Wagner 1987 (Canadian FWI); Syphard et al. 2012 |
| **Data Availability** | **Publicly available**: USFS Wildland Fire Assessment System, NIFC, NFDRS |

---

## 8. Model Performance Benchmarks

### Building-Level Damage Prediction Models

| Study | Model | Dataset | N structures | AUC | Accuracy | Key Features |
|-------|-------|---------|-------------|-----|----------|-------------|
| Rao et al. 2025 | XGBoost | 5 CA fires (2017-2020) | 47,742 | 0.833 | 82% | SSD, siding, year built, flame length, embers, roof, vents |
| Rao et al. 2025 | Random Forest | 5 CA fires | 47,742 | 0.83 | 81% | Same feature set |
| Rao et al. 2025 | CatBoost | 5 CA fires | 47,742 | 0.80 | 80% | Same feature set |
| Rao et al. 2025 | Logistic Regression | 5 CA fires | 47,742 | 0.65 | 78% | Same feature set |
| Rao et al. 2025 | XGBoost (full DINS) | 2017-2022 CA fires | larger | 0.84 | 77% | Same feature set |
| Syphard & Keeley 2019 | Logistic Regression | 2013-2018 CA fires | 40,000+ | N/A | N/A | Eaves, vents, windows, defensible space |
| Syphard et al. 2012 | GAM | SM Mountains | N/A | 0.82 | 65.7% dev. expl. | Housing density, fire frequency, distance to coast |
| Syphard et al. 2012 | GAM | San Diego County | N/A | 0.87 | 45.5% dev. expl. | Housing density, distance to coast, cluster edge |
| Price et al. 2021 | Random Forest | 2 Australian fires | ~200 houses | N/A | N/A | Defense, distance to forest, neighbor burn state |
| Papathoma-Kohle et al. 2022 | PVI (Random Forest Boruta) | 2018 Mati Greece | 423 | N/A | p<1e-14 | Roof material (33%), structural type (23%), slope (14%) |
| Godinho et al. 2022 | WRI (Correlation) | CA + Portugal | thousands | N/A | N/A | Exterior walls, windows, vent screens |

### Per-Fire Accuracy (Rao et al. 2025 XGBoost)

| Fire Event | Accuracy |
|-----------|----------|
| 2017 Tubbs | 94% |
| 2017 Thomas | 79% |
| 2018 Camp | 82% |
| 2019 Kincade | 63% |
| 2020 Glass | 79% |

---

## 9. Data Availability Summary

### Publicly Available (Remote Sensing / Open Data)

| Feature | Data Source | Resolution | Coverage |
|---------|------------|------------|----------|
| Slope, Aspect, Elevation | USGS DEM, SRTM | 10-30m | National/Global |
| Canopy Cover | LANDFIRE, NLCD | 30m | Conterminous US |
| Fuel Type | LANDFIRE FBFM40 | 30m | Conterminous US |
| Vegetation Index (NDVI) | Sentinel-2, Landsat | 10-30m | Global |
| Building Footprints | Microsoft, Google, OSM | Sub-meter | National/Global |
| Structure Separation Distance | Derived from footprints | N/A | National |
| Housing Density | Census, building footprints | Block/30m | National |
| WUI Classification | USGS/SILVIS | 30m | Conterminous US |
| Road Network | OpenStreetMap, TIGER | Exact | National |
| Weather (wind, temp, RH) | RAWS, NOAA, gridded | Station/4km | National |
| Fire Weather Indices | NFDRS, USFS | Variable | National |
| Damage Assessments | CAL FIRE DINS | Point | California (2013+) |
| Fire Perimeters | NIFC, MTBS | 30m | National |

### Requires Building-Level Inspection

| Feature | Why Remote Sensing is Insufficient |
|---------|-----------------------------------|
| Roof Material | Material classification from imagery is error-prone; color != material |
| Exterior Siding | Not reliably visible from overhead imagery |
| Window Pane Count | Not observable from aerial/satellite |
| Eave Configuration | Requires under-eave observation |
| Vent Screen Presence/Quality | Small feature, not visible from standard imagery |
| Deck Material | Material type not classifiable from imagery |
| Year Built | Available from assessor records (public) but not remote sensing |
| Interior Features | Not observable remotely |
| Auxiliary Structure Details | Partially observable from high-res imagery |
| Gutter/Roof Debris | Not reliably visible from standard imagery |

### Emerging Computer Vision Approaches

ZestyAI's Z-FIRE model demonstrates that high-resolution aerial imagery combined with computer vision can characterize some traditionally inspection-only features (vegetation density, roof condition, defensible space compliance) at scale. Trained on 1,200+ fire events across decades.

---

## 10. Key Datasets

### CAL FIRE Damage Inspection (DINS)
- **URL**: https://data.ca.gov/dataset/cal-fire-damage-inspection-dins-data
- **Coverage**: California, 2013-present
- **Content**: Structure-level damage assessments including damage level, structure type, roof material, exterior walls, eave geometry, vent screens, deck material
- **Limitations**: Up to **69% missing data** per building feature variable; inspectors cannot always determine pre-fire attributes from destroyed structures
- **Format**: GeoJSON, CSV, Shapefile

### LANDFIRE
- **URL**: https://www.landfire.gov
- **Coverage**: Conterminous US
- **Content**: Fuel models (FBFM40), canopy cover, canopy height, existing vegetation type/height/cover, topographic data
- **Resolution**: 30m

### Microsoft Building Footprints
- **URL**: https://github.com/microsoft/USBuildingFootprints
- **Coverage**: All US states (125 million+ buildings)
- **Content**: Building polygon outlines derived from aerial imagery

### USGS WUI Maps
- **URL**: https://www.usgs.gov/data/wildland-urban-interface-maps-conterminous-us-based-125-million-building-locations
- **Coverage**: Conterminous US at 30m resolution
- **Content**: WUI classification (interface, intermix) based on building density + vegetation cover

### Wildfire Risk to Communities
- **URL**: https://wildfirerisk.org
- **Coverage**: Conterminous US
- **Content**: Community-level wildfire risk scores, risk to homes, risk to potential structures

---

## 11. Master Reference List

### Landmark / High-Impact Studies

1. **Rao et al. (2025)** "Fire risk to structures in California's Wildland-Urban Interface." *Nature Communications*. [DOI: 10.1038/s41467-025-63386-2]. XGBoost model, 47,742 structures, 5 fires, 82% accuracy, AUC 0.833. **The benchmark study for building-level prediction.**

2. **Syphard & Keeley (2019)** "Factors Associated with Structure Loss in the 2013-2018 California Wildfires." *Fire*, 2(3), 49. 40,000+ structures. Found structural characteristics (enclosed eaves, vent screens, multi-pane windows) more important than defensible space distance.

3. **Syphard, Brennan & Keeley (2017)** "The importance of building construction materials relative to other factors affecting structure survival during wildfire." *International Journal of Disaster Risk Reduction*, 21, 140-147. 89 citations. San Diego County. Window preparation most important local feature; structure density and age most important landscape features.

4. **Knapp et al. (2021)** "Housing arrangement and vegetation factors associated with single-family home survival in the 2018 Camp Fire, California." *Fire Ecology*, 17(25). Pre-1997: 11.5% survival; post-1997: 38.5%. 18m threshold to destroyed structure.

5. **Gibbons et al. (2022)** "An analysis of factors influencing structure loss resulting from the 2018 Camp Fire." *International Journal of Wildland Fire*. 14,518 destroyed + 622 damaged structures. Confirmed importance of double-paned windows, enclosed eaves, ignition-resistant roofs/siding.

6. **Syphard, Keeley & Brennan (2012)** "Housing Arrangement and Location Determine the Likelihood of Housing Loss Due to Wildfire." *PLOS One*. 115+ citations. Housing density explained 31-37% of deviance. Distance to cluster edge 25-31%.

### Building Vulnerability Indices

7. **Papathoma-Kohle et al. (2022)** "A wildfire vulnerability index for buildings." *Scientific Reports*, 12, 6378. 40 citations. Mati Greece 2018. Boruta feature selection. Roof material 33%, structural type 23%, slope 14%.

8. **Godinho et al. (2022)** "Relationships between building features and wildfire damage in California, USA and Pedrogao Grande, Portugal." *International Journal of Wildland Fire*, 32(2), 296. Proposed Wildfire Resistance Index (WRI). California: 93% destroyed at WRI -0.4, 73% at WRI 1.0.

### Defensible Space and Vegetation

9. **IBHS/Zesty.ai (2021)** "Nearly Doubling a Property's Wildfire Survival Rate." IBHS Press Release. 71,000 properties, 2016-2019. High vegetation within 5 ft: 78% destroyed. Near structures 30-100 ft in moderate vegetation: 60% destroyed vs. 31% without.

10. **Mockrin et al. (2023)** "Using high-resolution land cover data to assess structure loss in the 2018 Woolsey Fire in Southern California." *Journal of Environmental Management*. Random Forest. Building materials > vegetation predictors. Multi-pane windows and enclosed eaves most associated with survival.

11. **Sjorstrom et al. (2023)** "Garden structure is critical for building survival in northern forest fires." *Safety Science*. 187 buildings, 4 Swedish fires. Maintained lawn = #1 factor. No flammable material near facade = #2.

### Structure-to-Structure Fire Spread

12. **Mitchell et al. (2025)** "Modeling Neighborhoods as Fuel for Wildfire: A Review." *Fire Technology*. Comprehensive review. Roof is only feature in every model. SSD is critical. Identifies open data sources for parcel-level features.

13. **De Koker et al. (2021)** "Determination of Critical Separation Distance Between Dwellings." *Fire Technology*. Ignition probability: 97% at 1m, 52% at 2m, 5% at 3m.

14. **Walls et al. (2020)** "20 Dwelling Large-Scale Experiment of Fire Spread in Informal Settlements." *Fire Technology*. 36 citations. 15-25 km/h winds: entire settlement burned in 5 minutes.

### Multi-Factor / Australia

15. **Price et al. (2021)** "Comprehensive Examination of the Determinants of Damage to Houses in Two Wildfires in Eastern Australia in 2013." *Fire*, 4(3), 44. 85 predictors, 6 themes. Defense = #1, distance to forest = #2, neighbor burn = #3. Worst vs best placed: 10x risk difference.

16. **Viegas et al. (2023)** "Understanding Building Resistance to Wildfires: A Multi-Factor Approach." *Fire*, 6(1), 32. Portuguese wildfires. Overhanging vegetation and lack of defensible space = major destruction factors. Distance from forest and urban density = survival factors.

### WUI Mapping and Classification

17. **Carlson et al. (2022)** "The wildland-urban interface in the United States based on 125 million building locations." *Ecological Applications*. 533 citations. Microsoft footprints + LANDFIRE. 98% WUI classification accuracy.

18. **Kramer et al. (2020)** "Building Loss in WUI Disasters: Evaluating the Core Components of the Wildland-Urban Interface Definition." *Fire*, 3(4), 73. 70 fires, 54,000 buildings, 2000-2018. 95% of losses within 100m of wildland, 100% within 850m.

### Fire Behavior and Physics

19. **Manzello et al. (NIST)** Firebrand research program. Multiple publications on ember flux measurement, ignition thresholds, and building component vulnerability.

20. **Maranghides et al. (NIST)** "WUI Structure/Parcel/Community Fire Hazard Mitigation Methodology." NIST Technical Notes. Spatial hazard methodology. Structure hardening insufficient without parcel hardening.

### Building Codes

21. **California Building Code Chapter 7A** (2008+). WUI building standards. Class A roofs, ember-resistant vents, noncombustible siding, multi-pane windows. Post-2008 homes >3x survival rate vs. pre-1997.

### Remote Sensing and AI

22. **ZestyAI Z-FIRE Model.** Trained on 1,200+ fire events. Computer vision for parcel-level vegetation, roof condition, defensible space. Used in insurance rating.

---

## Feature Importance Hierarchy (Consensus Across Studies)

Based on synthesis of all reviewed literature, features ranked by predictive power for building-level wildfire damage:

### Tier 1: Strongest Predictors
1. **Structure Separation Distance** -- #1 in 4/5 fires (Rao 2025), strongest in dense areas
2. **Active Defense / Firefighter Presence** -- #1 in Australian study (Price 2021), #1 in N. California (Syphard 2019)
3. **Fire Exposure (Flame Length + Ember Flux)** -- #1 for wind-driven fires (Tubbs), ranked 4th-5th overall
4. **Year Built / Building Code Era** -- 3x survival improvement post-2008, ranked 3rd (Rao 2025)

### Tier 2: Strong Predictors
5. **Exterior Siding Material** -- ranked 2nd (Rao 2025), strongest correlation (Godinho 2022)
6. **Enclosed Eaves** -- top 3 consistently (Syphard 2019), 75% survival advantage (Mockrin 2023)
7. **Vent Screens** -- top 3 consistently (Syphard 2019), highest correlation with damage (Godinho 2022)
8. **Multi-Pane Windows** -- top 3 consistently (Syphard 2019), 2-4x protection vs single pane
9. **Zone 0 Vegetation (0-5 ft)** -- 78% vs ~39% destruction (IBHS), 17% loss reduction
10. **Housing Density / Arrangement** -- 31-37% deviance explained (Syphard 2012)

### Tier 3: Moderate Predictors
11. **Roof Material** -- in every model but not always top predictor; 33% of PVI weight (Greece)
12. **Slope** -- 14% PVI weight, 20% deviance explained
13. **Distance to Wildland Vegetation** -- 95% of losses within 100m
14. **Distance to Nearest Destroyed Structure** -- 18m threshold (Camp Fire)
15. **Canopy Cover** -- 53% threshold in 30-100m zone
16. **Deck Material** -- highest correlation tied with vent screens (California)
17. **Distance to Roads** -- isolation strongly predictive of destruction

### Tier 4: Contributing Predictors
18. **Zone 1-2 Defensible Space (5-100 ft)** -- contributes when combined with hardening
19. **Structure Type (mobile vs. conventional)** -- mobile homes far more vulnerable
20. **Fuel Type** -- grass vs. shrub vs. timber affects fire behavior character
21. **Elevation** -- significant but context-dependent
22. **Aspect** -- south/southwest more exposed
23. **Building Value** -- proxy for construction quality
24. **Gutter/Roof Debris** -- minor but contributes
25. **Auxiliary Structures** -- ignition pathway, not well quantified in models
26. **Weather Variables (wind, RH, temp, DFMC)** -- drive fire behavior but operate at landscape scale, not building-differentiating

---

## Related Documents

- [[NIST_WUI_FIRE_PHYSICS_RESEARCH]] — NIST experiments quantifying the ignition thresholds and ember exposure mechanisms behind the features cataloged here
- [[WILDFIRE_SCIENCE_DOMAIN_MASTERY]] — Fire physics context (fire spread, ember transport, building vulnerability science) explaining why these features are predictive
- [[DOMAIN_MASTERY_WUI_DAMAGE_PREDICTION]] — Agent-per-building architecture that implements these features as computable tools
- [[WILDFIRE_DATA_SOURCES_INVENTORY]] — Data sources (DINS, NSI, LANDFIRE, DEM) providing the raw data for the features listed here
- [[FOUNDATION_MODELS_EO_RESEARCH]] — Foundation model embeddings that can replace hand-crafted landscape features while building-level features remain explicit
- [[EXISTING_SYSTEMS_COMPETITIVE_RESEARCH]] — How competitors (Zesty, Cape, First Street) implement subsets of these features at scale
- [[ICEYE_COMPETITIVE_ANALYSIS]] — ICEYE's post-fire SAR detection as an alternative to pre-fire feature-based prediction
