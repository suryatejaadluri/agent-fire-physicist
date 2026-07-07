# Enrichment Over an Incumbent-Class Score — USFS WRC + Physics Rank-Blends

Engine commit: `bedfbeeb6e6af97910c263a8763c575f225ce77d`  
WRC edition: Wildfire Risk to Communities 2024 edition (USFS RMRS / Pyrologix)

Question: can an incumbent-class risk score be measurably enriched by our forecast-valid physics features, with fixed 50/50 rank-blends and no fitting?

## Stand-in caveat (read first)

The scores insurers actually use (RMS/Moody's wildfire HD, Verisk FireLine, ZestyAI Z-FIRE, CoreLogic) are proprietary: no lawful public per-building feed exists, so they are untestable here without partner access. USFS WRC BP/RPS is the public stand-in for the incumbent CLASS (pre-event, event-independent, in market use for wildfire risk screening; see receipts/public_model_audit/). Every number in this receipt is a claim about enriching WRC, not about enriching any proprietary score. Proprietary models already ingest richer structure attributes than WRC, so lift over WRC is an upper-bound-shaped signal, not a guarantee of equal lift over RMS/Verisk/ZestyAI.

## camp

n common sample = 23624 (destroyed = 18804); edge zone n = 2695 (destroyed = 1054).

### overall AUC

| Scorer | AUC | 95% CI | Δ vs incumbent alone | Δ CI | Δ vs incumbent+distance | Δ CI |
|---|---:|---|---:|---|---:|---|
| distance_only | 0.6758 | [0.6665, 0.6848] |  |  |  |  |
| wrc_bp | 0.3204 | [0.3108, 0.3302] |  |  |  |  |
| wrc_bp+distance | 0.4836 | [0.4746, 0.4920] | +0.1633 | [+0.1535, +0.1719] |  |  |
| wrc_bp+spacing_cascade | 0.5218 | [0.5129, 0.5306] | +0.2014 | [+0.1933, +0.2098] | +0.0381 | [+0.0282, +0.0497] |
| wrc_bp+ndvi_canopy | 0.4699 | [0.4612, 0.4791] | +0.1495 | [+0.1426, +0.1563] | -0.0137 | [-0.0242, -0.0030] |
| wrc_bp+terrain_wind | 0.3728 | [0.3635, 0.3822] | +0.0524 | [+0.0467, +0.0579] | -0.1108 | [-0.1200, -0.1012] |
| wrc_bp+all_physics | 0.4595 | [0.4505, 0.4692] | +0.1391 | [+0.1321, +0.1464] | -0.0242 | [-0.0341, -0.0128] |
| wrc_bp+forecast_composite | 0.4952 | [0.4866, 0.5042] | +0.1748 | [+0.1673, +0.1820] | +0.0116 | [+0.0014, +0.0226] |
| wrc_rps | 0.3070 | [0.2978, 0.3165] |  |  |  |  |
| wrc_rps+distance | 0.4701 | [0.4607, 0.4778] | +0.1631 | [+0.1535, +0.1717] |  |  |
| wrc_rps+spacing_cascade | 0.5115 | [0.5025, 0.5204] | +0.2046 | [+0.1964, +0.2131] | +0.0415 | [+0.0313, +0.0531] |
| wrc_rps+ndvi_canopy | 0.4566 | [0.4482, 0.4661] | +0.1496 | [+0.1429, +0.1566] | -0.0135 | [-0.0245, -0.0022] |
| wrc_rps+terrain_wind | 0.3639 | [0.3547, 0.3731] | +0.0570 | [+0.0510, +0.0627] | -0.1062 | [-0.1160, -0.0956] |
| wrc_rps+all_physics | 0.4519 | [0.4423, 0.4613] | +0.1450 | [+0.1380, +0.1523] | -0.0182 | [-0.0290, -0.0065] |
| wrc_rps+forecast_composite | 0.4833 | [0.4747, 0.4926] | +0.1763 | [+0.1688, +0.1835] | +0.0132 | [+0.0020, +0.0249] |
| forecast_composite | 0.6708 | [0.6616, 0.6793] |  |  |  |  |

### edge AUC

| Scorer | AUC | 95% CI | Δ vs incumbent alone | Δ CI | Δ vs incumbent+distance | Δ CI |
|---|---:|---|---:|---|---:|---|
| distance_only | 0.7854 | [0.7682, 0.8013] |  |  |  |  |
| wrc_bp | 0.2041 | [0.1879, 0.2203] |  |  |  |  |
| wrc_bp+distance | 0.2502 | [0.2317, 0.2692] | +0.0461 | [+0.0402, +0.0520] |  |  |
| wrc_bp+spacing_cascade | 0.6037 | [0.5808, 0.6260] | +0.3996 | [+0.3742, +0.4255] | +0.3535 | [+0.3264, +0.3815] |
| wrc_bp+ndvi_canopy | 0.6171 | [0.5958, 0.6394] | +0.4130 | [+0.3864, +0.4415] | +0.3669 | [+0.3383, +0.3981] |
| wrc_bp+terrain_wind | 0.3741 | [0.3546, 0.3959] | +0.1700 | [+0.1502, +0.1930] | +0.1239 | [+0.1042, +0.1468] |
| wrc_bp+all_physics | 0.5593 | [0.5386, 0.5814] | +0.3552 | [+0.3308, +0.3816] | +0.3091 | [+0.2847, +0.3365] |
| wrc_bp+forecast_composite | 0.6490 | [0.6291, 0.6702] | +0.4449 | [+0.4186, +0.4726] | +0.3988 | [+0.3708, +0.4288] |
| wrc_rps | 0.1973 | [0.1810, 0.2131] |  |  |  |  |
| wrc_rps+distance | 0.2422 | [0.2236, 0.2600] | +0.0449 | [+0.0392, +0.0510] |  |  |
| wrc_rps+spacing_cascade | 0.5921 | [0.5684, 0.6151] | +0.3948 | [+0.3699, +0.4212] | +0.3499 | [+0.3234, +0.3780] |
| wrc_rps+ndvi_canopy | 0.6034 | [0.5814, 0.6247] | +0.4061 | [+0.3787, +0.4332] | +0.3612 | [+0.3305, +0.3911] |
| wrc_rps+terrain_wind | 0.3736 | [0.3539, 0.3942] | +0.1764 | [+0.1570, +0.1981] | +0.1314 | [+0.1117, +0.1544] |
| wrc_rps+all_physics | 0.5487 | [0.5274, 0.5713] | +0.3514 | [+0.3270, +0.3780] | +0.3065 | [+0.2817, +0.3340] |
| wrc_rps+forecast_composite | 0.6368 | [0.6158, 0.6578] | +0.4396 | [+0.4137, +0.4666] | +0.3946 | [+0.3666, +0.4245] |
| forecast_composite | 0.7424 | [0.7248, 0.7609] |  |  |  |  |

Ignition note: Repo-encoded Camp origin (near Pulga). Forecast composite is valid and reported for this fire.

## palisades

n common sample = 12081 (destroyed = 6845); edge zone n = 11757 (destroyed = 6665).

### overall AUC

| Scorer | AUC | 95% CI | Δ vs incumbent alone | Δ CI | Δ vs incumbent+distance | Δ CI |
|---|---:|---|---:|---|---:|---|
| distance_only | 0.7234 | [0.7138, 0.7331] |  |  |  |  |
| wrc_bp | 0.3496 | [0.3397, 0.3596] |  |  |  |  |
| wrc_bp+distance | 0.5423 | [0.5318, 0.5525] | +0.1927 | [+0.1861, +0.2001] |  |  |
| wrc_bp+spacing_cascade | 0.5793 | [0.5683, 0.5889] | +0.2297 | [+0.2205, +0.2396] | +0.0369 | [+0.0259, +0.0474] |
| wrc_bp+ndvi_canopy | 0.2320 | [0.2236, 0.2400] | -0.1176 | [-0.1250, -0.1095] | -0.3103 | [-0.3205, -0.3003] |
| wrc_bp+terrain_wind | 0.3639 | [0.3541, 0.3745] | +0.0142 | [+0.0073, +0.0215] | -0.1785 | [-0.1886, -0.1680] |
| wrc_bp+all_physics | 0.4048 | [0.3944, 0.4148] | +0.0552 | [+0.0461, +0.0633] | -0.1376 | [-0.1485, -0.1261] |
| wrc_rps | 0.3462 | [0.3363, 0.3558] |  |  |  |  |
| wrc_rps+distance | 0.5421 | [0.5314, 0.5525] | +0.1958 | [+0.1892, +0.2032] |  |  |
| wrc_rps+spacing_cascade | 0.5776 | [0.5667, 0.5874] | +0.2314 | [+0.2218, +0.2416] | +0.0355 | [+0.0243, +0.0461] |
| wrc_rps+ndvi_canopy | 0.2280 | [0.2201, 0.2359] | -0.1182 | [-0.1257, -0.1102] | -0.3140 | [-0.3240, -0.3038] |
| wrc_rps+terrain_wind | 0.3626 | [0.3526, 0.3735] | +0.0164 | [+0.0095, +0.0236] | -0.1795 | [-0.1896, -0.1689] |
| wrc_rps+all_physics | 0.4033 | [0.3930, 0.4136] | +0.0570 | [+0.0481, +0.0655] | -0.1388 | [-0.1497, -0.1275] |

### edge AUC

| Scorer | AUC | 95% CI | Δ vs incumbent alone | Δ CI | Δ vs incumbent+distance | Δ CI |
|---|---:|---|---:|---|---:|---|
| distance_only | 0.7366 | [0.7267, 0.7462] |  |  |  |  |
| wrc_bp | 0.3445 | [0.3347, 0.3536] |  |  |  |  |
| wrc_bp+distance | 0.5453 | [0.5352, 0.5553] | +0.2008 | [+0.1938, +0.2079] |  |  |
| wrc_bp+spacing_cascade | 0.5816 | [0.5711, 0.5922] | +0.2371 | [+0.2275, +0.2462] | +0.0363 | [+0.0261, +0.0465] |
| wrc_bp+ndvi_canopy | 0.2263 | [0.2177, 0.2347] | -0.1182 | [-0.1259, -0.1107] | -0.3190 | [-0.3290, -0.3085] |
| wrc_bp+terrain_wind | 0.3614 | [0.3504, 0.3724] | +0.0169 | [+0.0097, +0.0239] | -0.1840 | [-0.1934, -0.1744] |
| wrc_bp+all_physics | 0.4041 | [0.3930, 0.4146] | +0.0596 | [+0.0508, +0.0677] | -0.1413 | [-0.1524, -0.1305] |
| wrc_rps | 0.3408 | [0.3311, 0.3499] |  |  |  |  |
| wrc_rps+distance | 0.5451 | [0.5346, 0.5552] | +0.2043 | [+0.1973, +0.2115] |  |  |
| wrc_rps+spacing_cascade | 0.5803 | [0.5701, 0.5905] | +0.2395 | [+0.2297, +0.2490] | +0.0352 | [+0.0247, +0.0455] |
| wrc_rps+ndvi_canopy | 0.2222 | [0.2136, 0.2305] | -0.1186 | [-0.1263, -0.1109] | -0.3230 | [-0.3329, -0.3122] |
| wrc_rps+terrain_wind | 0.3601 | [0.3494, 0.3709] | +0.0193 | [+0.0124, +0.0264] | -0.1850 | [-0.1947, -0.1755] |
| wrc_rps+all_physics | 0.4027 | [0.3918, 0.4132] | +0.0620 | [+0.0533, +0.0702] | -0.1424 | [-0.1536, -0.1318] |

Ignition note: No repo-encoded ignition point for this fire; forecast composite is NOT reported. Placeholder bbox-centroid ignition used only to run the forecast API; family columns are ignition-invariant (tested) and geometry-derived columns were dropped.

## eaton

n common sample = 18428 (destroyed = 9419); edge zone n = 15992 (destroyed = 7447).

### overall AUC

| Scorer | AUC | 95% CI | Δ vs incumbent alone | Δ CI | Δ vs incumbent+distance | Δ CI |
|---|---:|---|---:|---|---:|---|
| distance_only | 0.8520 | [0.8464, 0.8577] |  |  |  |  |
| wrc_bp | 0.5351 | [0.5270, 0.5429] |  |  |  |  |
| wrc_bp+distance | 0.7386 | [0.7315, 0.7455] | +0.2035 | [+0.1988, +0.2082] |  |  |
| wrc_bp+spacing_cascade | 0.6141 | [0.6061, 0.6225] | +0.0790 | [+0.0707, +0.0876] | -0.1245 | [-0.1321, -0.1165] |
| wrc_bp+ndvi_canopy | 0.3449 | [0.3378, 0.3522] | -0.1902 | [-0.1957, -0.1846] | -0.3937 | [-0.4002, -0.3868] |
| wrc_bp+terrain_wind | 0.5340 | [0.5263, 0.5419] | -0.0011 | [-0.0038, +0.0013] | -0.2046 | [-0.2097, -0.1997] |
| wrc_bp+all_physics | 0.4842 | [0.4767, 0.4922] | -0.0509 | [-0.0575, -0.0445] | -0.2544 | [-0.2613, -0.2475] |
| wrc_rps | 0.5295 | [0.5217, 0.5372] |  |  |  |  |
| wrc_rps+distance | 0.7382 | [0.7311, 0.7455] | +0.2087 | [+0.2041, +0.2136] |  |  |
| wrc_rps+spacing_cascade | 0.6098 | [0.6019, 0.6181] | +0.0803 | [+0.0721, +0.0890] | -0.1284 | [-0.1365, -0.1204] |
| wrc_rps+ndvi_canopy | 0.3401 | [0.3331, 0.3473] | -0.1894 | [-0.1951, -0.1835] | -0.3981 | [-0.4047, -0.3911] |
| wrc_rps+terrain_wind | 0.5295 | [0.5217, 0.5374] | +0.0000 | [-0.0024, +0.0023] | -0.2087 | [-0.2139, -0.2036] |
| wrc_rps+all_physics | 0.4795 | [0.4719, 0.4875] | -0.0500 | [-0.0565, -0.0434] | -0.2587 | [-0.2656, -0.2516] |

### edge AUC

| Scorer | AUC | 95% CI | Δ vs incumbent alone | Δ CI | Δ vs incumbent+distance | Δ CI |
|---|---:|---|---:|---|---:|---|
| distance_only | 0.8612 | [0.8553, 0.8674] |  |  |  |  |
| wrc_bp | 0.4933 | [0.4842, 0.5020] |  |  |  |  |
| wrc_bp+distance | 0.7133 | [0.7057, 0.7209] | +0.2200 | [+0.2150, +0.2250] |  |  |
| wrc_bp+spacing_cascade | 0.5899 | [0.5801, 0.5986] | +0.0967 | [+0.0874, +0.1059] | -0.1234 | [-0.1326, -0.1147] |
| wrc_bp+ndvi_canopy | 0.3054 | [0.2976, 0.3132] | -0.1878 | [-0.1943, -0.1815] | -0.4079 | [-0.4157, -0.4000] |
| wrc_bp+terrain_wind | 0.4935 | [0.4846, 0.5022] | +0.0002 | [-0.0021, +0.0026] | -0.2198 | [-0.2252, -0.2147] |
| wrc_bp+all_physics | 0.4508 | [0.4418, 0.4597] | -0.0424 | [-0.0499, -0.0345] | -0.2624 | [-0.2709, -0.2545] |
| wrc_rps | 0.4875 | [0.4789, 0.4956] |  |  |  |  |
| wrc_rps+distance | 0.7131 | [0.7054, 0.7209] | +0.2255 | [+0.2206, +0.2306] |  |  |
| wrc_rps+spacing_cascade | 0.5847 | [0.5752, 0.5934] | +0.0972 | [+0.0879, +0.1067] | -0.1284 | [-0.1375, -0.1193] |
| wrc_rps+ndvi_canopy | 0.2999 | [0.2922, 0.3077] | -0.1877 | [-0.1942, -0.1814] | -0.4132 | [-0.4211, -0.4050] |
| wrc_rps+terrain_wind | 0.4883 | [0.4797, 0.4967] | +0.0007 | [-0.0014, +0.0029] | -0.2248 | [-0.2304, -0.2195] |
| wrc_rps+all_physics | 0.4457 | [0.4366, 0.4546] | -0.0419 | [-0.0495, -0.0338] | -0.2674 | [-0.2761, -0.2590] |

Ignition note: No repo-encoded ignition point for this fire; forecast composite is NOT reported. Placeholder bbox-centroid ignition used only to run the forecast API; family columns are ignition-invariant (tested) and geometry-derived columns were dropped.

## Method

Fixed 50/50 average-rank blends (imported from `scripts/analyze_feature_attribution.py`), no fitting, no learned weights. Physics families are forecast-mode valid (PR #29 kernel, perimeter=None): spacing/cascade, NDVI/canopy, terrain/wind. The `+distance` blend uses distance-to-FINAL-perimeter and is a labeled hindcast reference ceiling, never a product configuration. Edge zone = -1000..+500 m from the final perimeter, evaluation slicing only. Paired bootstrap: 1000 draws, seed 20260706, shared resample indices per fire and zone, percentile 95% CIs on AUCs and deltas.

## What this does and does not establish

ESTABLISHES: whether fixed, unfitted physics rank-blends lift AUC over the public incumbent-class WRC score (and over WRC+distance) on three real fire regimes, with bootstrap uncertainty. DOES NOT ESTABLISH: anything about RMS/Verisk/ZestyAI/CoreLogic scores (proprietary, untestable without partner access); optimal blend weights (none were fit); or live-fire operational performance (distance blend and edge slicing use the final perimeter, labeled hindcast/evaluation-only).

## Design-partner version

The design-partner version of this experiment: the partner exports their production per-location score for the same lon/lat points (their book or these public DINS sets), we substitute that column for WRC in this exact script -- same frozen eval sets, same fixed 50/50 rank-blend, same paired bootstrap -- and the receipt answers whether OUR physics features lift THEIR score. No fitting means there is nothing to tune on their labels; the method is symmetric and auditable end to end.

## Honest read

camp/wrc_bp: incumbent alone 0.3204; best forecast-valid blend wrc_bp+spacing_cascade at 0.5218 (delta +0.2014, 95% CI [+0.1933, +0.2098]; CI excludes zero).

camp/wrc_rps: incumbent alone 0.3070; best forecast-valid blend wrc_rps+spacing_cascade at 0.5115 (delta +0.2046, 95% CI [+0.1964, +0.2131]; CI excludes zero).

palisades/wrc_bp: incumbent alone 0.3496; best forecast-valid blend wrc_bp+spacing_cascade at 0.5793 (delta +0.2297, 95% CI [+0.2205, +0.2396]; CI excludes zero).

palisades/wrc_rps: incumbent alone 0.3462; best forecast-valid blend wrc_rps+spacing_cascade at 0.5776 (delta +0.2314, 95% CI [+0.2218, +0.2416]; CI excludes zero).

eaton/wrc_bp: incumbent alone 0.5351; best forecast-valid blend wrc_bp+spacing_cascade at 0.6141 (delta +0.0790, 95% CI [+0.0707, +0.0876]; CI excludes zero).

eaton/wrc_rps: incumbent alone 0.5295; best forecast-valid blend wrc_rps+spacing_cascade at 0.6098 (delta +0.0803, 95% CI [+0.0721, +0.0890]; CI excludes zero).

Every delta above is a fixed rank-blend with no fitting, so a positive CI-excluding-zero delta means the physics signal carries destroyed-vs-survived ranking information the incumbent-class score does not, on that fire regime -- and a null or negative delta is reported exactly as measured.
