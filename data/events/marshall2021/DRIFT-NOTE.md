# Marshall fbfm40 re-lock note (2026-07-08)

One file in this pack was re-acquired and its manifest entry updated:
`rasters/marshall_fbfm40_lf2016.tif` (old sha256 4116620c…, new fec3c5e1…).

Why, in plain words: the original drill fetched this raster with export code
that silently clipped about 1.6 km off two edges of the requested area (the
bbox reprojection defect fixed in PR #45). The re-acquisition on 2026-07-08
used the fixed code and returned the full requested window, so the bytes —
and therefore the hash — changed. Every other file in the pack reproduced
hash-identical from public sources. The reproduce-mode guard (PR #53/#54)
refused to lock until this change was explicitly accepted through the
documented update-manifest procedure, which is what this commit records.
No analysis has ever consumed this pack (the W1-04 experiment is
pre-registered for after the Jul 20 review), so no computed result is
affected.
