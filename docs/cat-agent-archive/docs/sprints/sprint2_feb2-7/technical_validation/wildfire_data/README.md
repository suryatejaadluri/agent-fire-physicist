# Wildfire Data Sources for Technical Validation

**Purpose:** Validate rule-based damage classification accuracy using historical wildfires with known outcomes.

---

## Two Candidate Fires

| Fire | Date | Structures | Data Maturity | Best For |
|------|------|------------|---------------|----------|
| **Camp Fire 2018** | Nov 2018 | 18,804 destroyed | Mature (7+ years) | Ground truth validation |
| **LA Palisades 2025** | Jan 2025 | 16,000+ destroyed | Fresh | Real-world testing |

---

## Recommended Approach

### Start with Camp Fire 2018
- Complete DINS data (damaged + undamaged)
- NIST technical report with damage patterns
- Settled claims = known outcomes
- Use for initial algorithm development & accuracy testing

### Then Test on LA Palisades 2025
- Recent event with active claims
- High-value properties ($1.8M avg TIV)
- Test if algorithm generalizes
- Potential for real-world validation with insurers

---

## Data Layers Needed

| Layer | Camp Fire Source | Palisades Source |
|-------|------------------|------------------|
| **Fire Perimeter** | Data Basin / NIFC | NIFC WFIGS |
| **Building Footprints** | Microsoft / OSM | Overture Maps / LA County |
| **Damage Labels** | DINS + Structure Status | DINS Public View |
| **Claims Data** | Settlement stats | CA Insurance Tracker |

---

## Files in This Folder

- `Camp_Fire_2018_Data_Sources.md` - Detailed sources for Camp Fire
- `LA_Palisades_2025_Data_Sources.md` - Detailed sources for Palisades
- `data/` - Downloaded datasets (when acquired)

---

## Next Steps

1. [ ] Download Camp Fire perimeter (Shapefile)
2. [ ] Download Camp Fire DINS data
3. [ ] Download Microsoft building footprints for Butte County
4. [ ] Build simple rule-based scoring prototype
5. [ ] Calculate accuracy vs DINS ground truth
6. [ ] If >70% accuracy, repeat on Palisades

---

## Success Criteria

- **>70% accuracy** on damage classification = viable approach
- **<50% accuracy** = rule-based may not work, consider pivot

---

*Created: 2026-02-03*
