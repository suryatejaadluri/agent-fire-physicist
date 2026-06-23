# GIS Analyst — Skills Registry

Skills created by the GIS Analyst agent. Each corresponds to a SKILL.md file in `.claude/skills/gis-*/`.

**Last Updated:** 2026-02-11 (Micro Fire Animation Session)

| Date | Skill | Path | Description |
|------|-------|------|-------------|
| 2026-02-10 | gis-crs-check | .claude/skills/gis-crs-check/SKILL.md | Detect and validate coordinate reference systems |
| 2026-02-10 | gis-spatial-join | .claude/skills/gis-spatial-join/SKILL.md | Join building points to polygons (perimeters, parcels) |
| 2026-02-10 | gis-data-quality | .claude/skills/gis-data-quality/SKILL.md | Comprehensive data quality audit for geospatial datasets |
| 2026-02-10 | gis-damage-validation | .claude/skills/gis-damage-validation/SKILL.md | Validate damage scores against ground truth labels |
| 2026-02-10 | gis-crs-reverse-engineer | .claude/skills/gis-crs-reverse-engineer/SKILL.md | Reverse-engineer unknown CRS using a dual-coordinate reference file (Rosetta Stone method) |
| 2026-02-11 | gis-fire-animation | .claude/skills/gis-fire-animation/SKILL.md | Build interactive fire progression HTML animation from perimeter + building data |
| 2026-02-11 | gis-dem-contours | .claude/skills/gis-dem-contours/SKILL.md | Extract contour lines from DEM raster for web map overlay |
| 2026-02-11 | gis-micro-fire-animation | .claude/skills/gis-micro-fire-animation/SKILL.md | Build micro-level building-by-building fire progression animation |

| 2026-04-09 | gis-entity-matching | .claude/skills/gis-entity-matching/SKILL.md | Multi-strategy building entity matching across datasets (APN, spatial, address, probabilistic) |

## How to Add New Skills

1. Create a new directory: `.claude/skills/gis-<skill-name>/`
2. Write `SKILL.md` with YAML frontmatter (name, description, user-invocable)
3. Include clear step-by-step instructions and code examples
4. Add entry to this table
5. Test by referencing the skill in a new session
