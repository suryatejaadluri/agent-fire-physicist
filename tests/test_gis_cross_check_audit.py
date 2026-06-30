from pyproj import Transformer
import geopandas as gpd
from shapely.geometry import box

from scripts.gis_cross_check_audit import alignment_findings


def test_alignment_reprojects_vector_bounds_before_raster_overlap_check():
    vector_bounds = [-121.64, 39.74, -121.60, 39.78]
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:5070", always_xy=True)
    xs = []
    ys = []
    for lon in (vector_bounds[0], vector_bounds[2]):
        for lat in (vector_bounds[1], vector_bounds[3]):
            x, y = transformer.transform(lon, lat)
            xs.append(x)
            ys.append(y)

    margin = 2_000
    raster_bounds = [
        min(xs) - margin,
        min(ys) - margin,
        max(xs) + margin,
        max(ys) + margin,
    ]
    vector = {
        "kind": "vector",
        "path": "processed/camp_fire.geojson",
        "bounds": vector_bounds,
        "crs": "EPSG:4326",
    }
    raster = {
        "kind": "raster",
        "path": "external/landfire/fbfm40.tif",
        "bounds": raster_bounds,
        "crs": "EPSG:5070",
    }

    findings = alignment_findings([vector, raster])

    alignment_failures = [
        finding
        for finding in findings
        if finding.check == "raster_vector_alignment" and finding.severity == "fail"
    ]
    assert alignment_failures == []


def test_alignment_uses_geometry_overlap_instead_of_outlier_bounds(tmp_path):
    covered_bounds = (-121.64, 39.74, -121.60, 39.78)
    tiny_outlier = (-78.98, 65.30, -78.97, 65.31)
    vector_path = tmp_path / "perimeter.geojson"
    gdf = gpd.GeoDataFrame(
        {"name": ["covered", "outlier"]},
        geometry=[box(*covered_bounds), box(*tiny_outlier)],
        crs="EPSG:4326",
    )
    gdf.to_file(vector_path, driver="GeoJSON")

    transformer = Transformer.from_crs("EPSG:4326", "EPSG:5070", always_xy=True)
    xs = []
    ys = []
    for lon in (covered_bounds[0], covered_bounds[2]):
        for lat in (covered_bounds[1], covered_bounds[3]):
            x, y = transformer.transform(lon, lat)
            xs.append(x)
            ys.append(y)

    margin = 2_000
    raster = {
        "kind": "raster",
        "path": "external/landfire/fbfm40.tif",
        "bounds": [
            min(xs) - margin,
            min(ys) - margin,
            max(xs) + margin,
            max(ys) + margin,
        ],
        "crs": "EPSG:5070",
    }
    vector = {
        "kind": "vector",
        "path": str(vector_path),
        "bounds": [covered_bounds[0], covered_bounds[1], tiny_outlier[2], tiny_outlier[3]],
        "crs": "EPSG:4326",
    }

    findings = alignment_findings([vector, raster])

    coverage_findings = [
        finding for finding in findings if finding.check == "raster_vector_alignment"
    ]
    crs_findings = [finding for finding in findings if finding.check == "raster_vector_crs"]
    assert coverage_findings == []
    assert [finding.severity for finding in crs_findings] == ["info"]
