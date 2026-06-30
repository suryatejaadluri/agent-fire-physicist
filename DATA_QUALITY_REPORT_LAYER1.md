# Layer 1 Data Lock Evidence

Generated UTC: `2026-06-30T07:09:44Z`

## Dataset

- Manifest: `data/processed/camp_fire_layer1_clean/MANIFEST.json`
- Dataset: `camp_fire_layer1_clean`
- Verify status: `pass`
- Locked: `True`
- CRS: `EPSG:4326`
- Feature count: `23625`
- Coverage pct: `100.0`
- Critical findings: `0`
- Warning count: `0`

## Cleanup Evidence

- CSV input rows: `23624`
- CSV output rows: `23624`
- CSV columns dropped: `7`
- Dropped columns: `zip_code, battalion, num_units, damaged_outbuildings, undamaged_outbuildings, damaged_cars, secondary_fire`
- Perimeter input features: `36`
- Perimeter output features: `1`
- Duplicate perimeter geometries dropped: `1`
- Non-target perimeter features dropped: `34`
- Perimeter columns dropped: `3`

## Commands

- `[ -e data/processed ] || ln -s ~/agent-fire-physicist/data/processed data/processed`
- `[ -e data/raw ] || ln -s ~/agent-fire-physicist/data/raw data/raw`
- `[ -e data/external ] || ln -s ~/agent-fire-physicist/data/external data/external`
- `/Users/jarvis-ops/agent-fire-physicist/.venv/bin/python scripts/acquire_verify.py clean-camp-fire --lock --output-dir data/processed/camp_fire_layer1_clean`
- `/Users/jarvis-ops/agent-fire-physicist/.venv/bin/python -m pytest -q tests/test_acquire_verify.py`
- `/Users/jarvis-ops/agent-fire-physicist/.venv/bin/ruff check scripts/acquire_verify.py scripts/gis_cross_check_audit.py tests/test_acquire_verify.py`
- `/Users/jarvis-ops/agent-fire-physicist/.venv/bin/python scripts/data_quality_audit.py`
- `/Users/jarvis-ops/agent-fire-physicist/.venv/bin/python scripts/gis_cross_check_audit.py --input data/processed/camp_fire_layer1_clean --output reports/gis_cross_check_audit.md --json-output reports/gis_cross_check_audit.json`
