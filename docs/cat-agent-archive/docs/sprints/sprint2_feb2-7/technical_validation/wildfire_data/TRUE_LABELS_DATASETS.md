# TRUE LABELS: Datasets with Actual Claim/Payout Outcomes

**Created:** 2026-02-03
**Purpose:** Ground truth data for validating damage classification accuracy

---

## TIER 1: ACTUAL PAYOUT DATA (Best Ground Truth)

### 1. OpenFEMA Individual Assistance Data
**This is the gold mine.**

| Field | Details |
|-------|---------|
| **URL** | https://www.fema.gov/openfema-data-page/housing-assistance-program-data-owners-v2 |
| **Records** | 157,918+ |
| **Access** | Free API, no key required |
| **Format** | CSV, JSON |

**What's Included:**
- FEMA-inspected damage amounts (quantified $)
- Approved Individual Housing Program (IHP) amount
- Repair/replacement assistance amounts
- Rental assistance amounts
- Other Needs Assistance (ONA) for personal property
- Damage severity categories ($1-$10K, $10K-$20K, $20K-$30K, >$30K)
- Payout distribution by approval ranges

**API Example:**
```bash
curl "https://www.fema.gov/api/open/v1/HousingAssistanceProgamDataOwners?$filter=disasterNumber eq '4558'&$format=csv"
```

**Camp Fire (DR-4558-CA):**
- ~8,000 households received housing assistance
- $85M+ distributed

---

### 2. SBA Disaster Loan Data
**Verified loss amounts + approved loans**

| Field | Details |
|-------|---------|
| **URL** | https://data.sba.gov/en/dataset/disaster-loan-data |
| **Records** | FY2000 to present |
| **Access** | Free download |
| **Format** | CSV |

**What's Included:**
- Verified loss amounts (SBA-assessed)
- Approved loan amounts
- Aggregated by city, county, zip, state
- Multiple fiscal year segments

**Camp Fire:**
- $370M+ in disaster loans since late 2018

**LA Wildfires 2025:**
- $2.9B+ approved

---

### 3. FEMA NFIP Redacted Claims (Flood - but best structure)
**2M+ actual insurance claims with paid amounts**

| Field | Details |
|-------|---------|
| **URL** | https://www.fema.gov/openfema-data-page/fima-nfip-redacted-claims-v2 |
| **Records** | 2,000,000+ |
| **Coverage** | 1978 to present |
| **Update** | Monthly (40-60 day lag) |

**What's Included:**
- Actual claim amounts paid
- Policy information
- Census tract level location
- Claim details

**Why It Matters:**
- Same data structure as property claims
- Proves claim-level data CAN be released
- Use for model architecture reference

---

## TIER 2: DAMAGE LABELS WITH CATEGORIES

### 4. Cal Fire Zenodo Image Dataset (18K+ labeled images)
**Official damage assessments with photos**

| Field | Details |
|-------|---------|
| **URL** | https://zenodo.org/records/8336570 |
| **Images** | 18,000+ |
| **Fires** | 18 California fires (2020-2022) |
| **License** | CC-BY 4.0 |

**Damage Categories (True Labels):**
| Category | Definition |
|----------|------------|
| No Damage | 0% |
| Affected | 1-9% |
| Minor | 10-25% |
| Major | 26-50% |
| Destroyed | >50% |
| Inaccessible | Cannot assess |

**Download:**
- Image Data.zip (2.1 GB)
- Additional Attribute Data.zip (10.2 MB) - structure details, addresses, materials

---

### 5. xBD Dataset (850K+ buildings, 19 disasters)
**Largest open building damage benchmark**

| Field | Details |
|-------|---------|
| **URL** | https://xview2.org/ |
| **Paper** | https://arxiv.org/abs/1911.09296 |
| **Buildings** | 850,736 annotated |
| **Area** | 45,362 km² |
| **Disasters** | 19 events (hurricanes, earthquakes, wildfires, floods) |

**Damage Labels (Ordinal 0-3):**
| Level | Meaning |
|-------|---------|
| 0 | No damage |
| 1 | Minor damage |
| 2 | Major damage |
| 3 | Destroyed |

**Includes:**
- Pre/post satellite imagery
- Building polygons
- Environmental annotations (fire, smoke, water bounding boxes)

---

### 6. BRIGHT Dataset 2025 (380K+ buildings, multimodal)
**Newest, includes SAR (sees through smoke)**

| Field | Details |
|-------|---------|
| **URL** | https://zenodo.org/records/15335889 |
| **GitHub** | https://github.com/ChenHongruixuan/BRIGHT |
| **Buildings** | 380,000+ |
| **Countries** | 14 |
| **Resolution** | 0.3-1 meter |

**Labels:**
- Background
- Intact buildings
- Damaged buildings
- Destroyed buildings

**Key Advantage:** Optical + SAR imagery (can detect damage through smoke/clouds)

---

## TIER 3: STATE REGULATORY CLAIM DATA

### 7. California Insurance Commissioner - LA Wildfire Claims Tracker
**Most comprehensive public claims tracker**

| Field | Details |
|-------|---------|
| **URL** | https://www.insurance.ca.gov/01-consumers/180-climate-change/Wildfire-Claims-Tracker.cfm |
| **Fires** | Palisades, Eaton (2025) |
| **Updates** | Semi-monthly |

**What's Included:**
- Claims filed by type (home, business, auto)
- Claims paid
- Living expenses claims
- Insurer breakdown

---

### 8. Washington State - Gray/Oregon Road Fire Claims
**Actual claim outcomes published**

| Field | Details |
|-------|---------|
| **URL** | https://www.insurance.wa.gov/about-us/news/2024/most-gray-and-oregon-road-fire-survivors-were-under-insured |

**Data (2023 fires):**
- 737 total claims filed
- 664 claims resulted in payment
- 355 significant dwelling claims
- 244 paid at 100% coverage
- 162 still open

---

### 9. Colorado Marshall Fire Claims Analysis
**Underinsurance study with claim data**

| Field | Details |
|-------|---------|
| **URL** | https://doi.colorado.gov/marshall-fire-response |

**Data:**
- 951 total loss claims analyzed
- Underinsurance: $39M to $179M gap
- Rebuilding cost vs coverage analysis

---

## TIER 4: NAIC DISASTER DATA CALLS
**Multi-state standardized claim reporting**

| Field | Details |
|-------|---------|
| **URL** | https://content.naic.org/industry_state_disaster_reporting_data_calls.htm |
| **Access** | Request permission (help@naic.org) |

**What's Collected:**
- Semi-monthly cumulative claims data
- Standardized across insurers
- Post major wildfire events

---

## RECOMMENDED VALIDATION APPROACH

### For Damage Classification (>70% accuracy target):

1. **Training Data:**
   - Cal Fire Zenodo (18K images with 5-tier labels)
   - xBD (850K buildings with 4-tier labels)
   - BRIGHT (380K buildings, multimodal)

2. **Ground Truth Validation:**
   - OpenFEMA IA data (actual $ damage amounts)
   - SBA verified loss amounts
   - DINS + Structure Status datasets

3. **Claims Outcome Validation:**
   - NFIP Claims (2M+ with paid amounts - structure reference)
   - WA State claim outcomes (737 with payment status)
   - CO Marshall Fire analysis (951 with underinsurance data)

### Data Combination Strategy:

```
Building Footprint (Microsoft/Overture)
        ↓
Fire Perimeter Overlay (NIFC)
        ↓
Predict Damage Level (trained on xBD/BRIGHT/Zenodo)
        ↓
Validate Against:
   - DINS actual assessments
   - OpenFEMA payout amounts
   - SBA verified losses
        ↓
Calculate Accuracy vs Ground Truth
```

---

## DOWNLOAD PRIORITY

| Priority | Dataset | Why |
|----------|---------|-----|
| **1** | OpenFEMA IA Data | Actual $ damage amounts |
| **2** | Cal Fire Zenodo | 18K labeled images |
| **3** | SBA Disaster Loans | Verified loss amounts |
| **4** | xBD | Largest benchmark |
| **5** | BRIGHT | Newest + SAR capability |

---

## API Quick Start

### OpenFEMA (Camp Fire):
```python
import requests
import pandas as pd

url = "https://www.fema.gov/api/open/v1/HousingAssistanceProgamDataOwners"
params = {
    "$filter": "disasterNumber eq '4558'",
    "$format": "json"
}
response = requests.get(url, params=params)
data = response.json()
df = pd.DataFrame(data['HousingAssistanceProgamDataOwners'])
```

### SBA Disaster Loans:
```bash
# Download from data.sba.gov
wget https://data.sba.gov/dataset/disaster-loan-data/resource/[resource-id]
```

---

*These datasets give you REAL ground truth labels - not just damage assessments, but actual financial outcomes.*
