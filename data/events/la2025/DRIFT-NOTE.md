# DRIFT-NOTE — la2025 fbfm40 rasters, re-acquisition drift after #45

The two LANDFIRE FBFM40 fuel rasters in this pack —
`palisades/rasters/palisades_fbfm40.tif` and `eaton/rasters/eaton_fbfm40.tif`,
both in EPSG:5070 (CONUS Albers, meter coordinates) — were fetched before the
bbox-densify fix in PR #45. That fix densifies the request envelope before it is
reprojected to the source CRS, so a fresh re-acquisition of these two rasters
will pull a slightly larger extent and therefore hash differently from the
digests recorded in `MANIFEST.sha256`: expect receipt-visible drift of roughly
1.6 km of additional coverage on the north and south (Y) edges. This is expected
and is not a data-quality regression — the manifest records exactly what *was*
fetched at lock time, and the locked bytes are what every committed la2025
receipt was computed against. If you re-fetch, treat the wider raster as a new
locked artifact under the documented data-lock procedure (new digests, manifest
diff in the PR), never as a silent overwrite of these entries.
