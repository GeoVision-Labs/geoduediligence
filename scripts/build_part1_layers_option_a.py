"""
Option A Layer Builder for Part 1 (p1_georef.tif + parcels.geojson):
Generates:
  1. Output/newp1parcels/vmrda_zoning.geojson      (dissolved zoning polygons)
  2. Output/newp1parcels/water_and_buffers.geojson (inland waterbodies + 9m/30m setbacks + Bay of Bengal coastline + 200m/500m CRZ buffers)
  3. Output/newp1parcels/restricted_zones.geojson  (dissolved Forest/Hills/Eco-sensitive/Water + 50m Industrial Green Buffer)
All metric operations run in EPSG:32644 matching p1_georef.tif and output valid RFC 7946 EPSG:4326 GeoJSON.
"""

import json
import os
import time
import numpy as np
import rasterio
from rasterio.features import shapes
from pyproj import Transformer
from shapely.geometry import shape, mapping, Polygon, MultiPolygon
from shapely.ops import unary_union, transform as shapely_transform

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT_DIR, "Output", "newp1parcels")
PARCELS_PATH = os.path.join(OUT_DIR, "parcels.geojson")
RASTER_PATH = os.path.join(OUT_DIR, "p1_georef.tif")

ZONING_OUT = os.path.join(OUT_DIR, "vmrda_zoning.geojson")
WATER_OUT = os.path.join(OUT_DIR, "water_and_buffers.geojson")
RESTRICTED_OUT = os.path.join(OUT_DIR, "restricted_zones.geojson")

ZONE_META = {
    "Agriculture Use Zone": ("AG-1", "Agricultural Use Zone", 45),
    "Residential Use Zone": ("R-1", "Residential Use Zone", 12),
    "Mixed Use Zone": ("MU-1", "Mixed Use Zone", 18),
    "Commercial Use Zone": ("C-1", "Commercial Use Zone", 15),
    "Industrial - Work Centre Zone": ("IND-1", "Industrial / Work Centre Zone", 25),
    "Public and Semi Public Use": ("PSP-1", "Public & Semi-Public Use", 30),
    "Recreational Use Zone": ("REC-1", "Recreational Use Zone", 75),
    "Road / Open space (unparcelled)": ("RD-1", "Road / Open Space (Unparcelled)", 65),
    "Protected Use Zone - Forest": ("GZ-1", "Protected Use Zone - Forest", 90),
    "Protected Use Zone - Blue (Water)": ("WZ-1", "Protected Use Zone - Water Body", 95),
    "Protected Use Zone - Hills": ("BZ-1", "Protected Use Zone - Hills", 85),
    "Protected Use Zone (Eco-sensitive)": ("ESZ-1", "Protected Use Zone (Eco-sensitive)", 90),
}

TO_UTM = Transformer.from_crs("EPSG:4326", "EPSG:32644", always_xy=True).transform
TO_WGS = Transformer.from_crs("EPSG:32644", "EPSG:4326", always_xy=True).transform


def clean_geom(geom):
    if geom.is_empty:
        return geom
    if not geom.is_valid:
        geom = geom.buffer(0)
    return geom


def dissolve_geoms_utm(geoms, fuse_m: float = 0.75, simplify_m: float = 1.5):
    """Merge adjacent polygons cleanly (closing sub-pixel gaps) in metric EPSG:32644."""
    if not geoms:
        return None
    u = unary_union([clean_geom(g) for g in geoms])
    if fuse_m > 0:
        u = u.buffer(fuse_m).buffer(-fuse_m)
    u = clean_geom(u)
    if simplify_m > 0:
        u = u.simplify(simplify_m, preserve_topology=True)
    return clean_geom(u)


def to_geojson_feature(geom_utm, props: dict) -> dict:
    area_sqm = round(geom_utm.area, 1)
    area_acres = round(area_sqm * 0.000247105381, 3)
    geom_wgs = clean_geom(shapely_transform(TO_WGS, geom_utm))
    p = dict(props)
    p["area_sqm"] = area_sqm
    p["area_acres"] = area_acres
    return {
        "type": "Feature",
        "properties": p,
        "geometry": mapping(geom_wgs),
    }


def save_fc(path: str, name: str, features: list) -> float:
    fc = {
        "type": "FeatureCollection",
        "name": name,
        "features": features,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(fc, f)
    return round(os.path.getsize(path) / (1024 * 1024), 2)


def extract_sea_polygon_utm(raster_path: str):
    """
    Extract the Bay of Bengal sea body from p1_georef.tif (excluding legend sidebar px >= 19160)
    using calibrated sea RGB [180..215, 225..242, 248..255] at 4x decimation.
    """
    with rasterio.open(raster_path) as src:
        factor = 4
        out_h = src.height // factor
        out_w = src.width // factor
        ov = src.read(out_shape=(3, out_h, out_w))
        ov_transform = src.transform * src.transform.scale(
            src.width / out_w, src.height / out_h
        )

        # Restrict strictly to map canvas (px < 19160, py > 5400) so key-map & legend are excluded
        max_ox = 19160 // factor
        min_oy = 5400 // factor
        r, g, b = ov[0], ov[1], ov[2]
        mask = np.zeros((out_h, out_w), dtype=np.uint8)
        sea_cond = (r >= 180) & (r <= 215) & (g >= 225) & (g <= 242) & (b >= 248)
        mask[min_oy:, :max_ox] = sea_cond[min_oy:, :max_ox].astype(np.uint8)

        # Keep large connected sea polygons (>= 20 ha = 200,000 sqm)
        sea_geoms = []
        for geom_dict, val in shapes(mask, mask=mask, transform=ov_transform):
            if val == 1:
                g_utm = clean_geom(shape(geom_dict))
                if g_utm.area >= 200_000.0:
                    sea_geoms.append(g_utm)

        if not sea_geoms:
            return None
        sea_u = unary_union(sea_geoms).buffer(10.0).buffer(-10.0)
        # Fill interior holes caused by "BAY OF BENGAL" map labels stamped inside the sea
        if isinstance(sea_u, Polygon):
            sea_u = Polygon(sea_u.exterior)
        elif isinstance(sea_u, MultiPolygon):
            sea_u = MultiPolygon([Polygon(p.exterior) for p in sea_u.geoms if p.area >= 200_000.0])
        return clean_geom(sea_u.simplify(5.0, preserve_topology=True))


def main():
    t0 = time.time()
    print(f"Loading {PARCELS_PATH}...")
    with open(PARCELS_PATH, "r", encoding="utf-8") as f:
        gj = json.load(f)

    # Project all parcel geometries once into EPSG:32644
    by_landuse = {}
    for feat in gj["features"]:
        lu = feat["properties"].get("landuse") or "Unclassified"
        g_utm = clean_geom(shapely_transform(TO_UTM, shape(feat["geometry"])))
        by_landuse.setdefault(lu, []).append(g_utm)

    print(f"Loaded {len(gj['features'])} features across {len(by_landuse)} landuse classes.")

    # 1. Build vmrda_zoning.geojson
    zoning_features = []
    dissolved_by_lu = {}
    for lu, geoms in sorted(by_landuse.items(), key=lambda kv: -len(kv[1])):
        u = dissolve_geoms_utm(geoms, fuse_m=0.8, simplify_m=1.5)
        dissolved_by_lu[lu] = u
        code, name, risk = ZONE_META.get(lu, ("GEN-1", lu, 40))
        zoning_features.append(
            to_geojson_feature(
                u,
                {
                    "zone_code": code,
                    "zone_name": name,
                    "landuse": lu,
                    "source_feature_count": len(geoms),
                    "base_risk_score": risk,
                },
            )
        )
    z_mb = save_fc(ZONING_OUT, "vmrda_zoning", zoning_features)
    print(f"[1/3] Saved {ZONING_OUT} ({len(zoning_features)} zones, {z_mb} MB)")

    # 2. Build water_and_buffers.geojson
    water_features = []
    inland_water = dissolved_by_lu.get("Protected Use Zone - Blue (Water)")
    if inland_water and not inland_water.is_empty:
        water_features.append(
            to_geojson_feature(
                inland_water,
                {
                    "layer_type": "waterbody",
                    "regulation": "VMRDA Blue Zone (Rivers, Streams, Tanks)",
                    "setback_m": 0,
                    "risk_level": "Critical",
                },
            )
        )
        buf_9m = clean_geom(inland_water.buffer(9.0).difference(inland_water)).simplify(1.5, preserve_topology=True)
        water_features.append(
            to_geojson_feature(
                buf_9m,
                {
                    "layer_type": "water_buffer_9m",
                    "regulation": "AP Building Rules 2017 - 9m Canal/Channel Buffer",
                    "setback_m": 9,
                    "risk_level": "High",
                },
            )
        )
        buf_30m = clean_geom(inland_water.buffer(30.0).difference(inland_water)).simplify(2.0, preserve_topology=True)
        water_features.append(
            to_geojson_feature(
                buf_30m,
                {
                    "layer_type": "water_buffer_30m",
                    "regulation": "AP Building Rules 2017 - 30m Statutory Stream/Nala Buffer",
                    "setback_m": 30,
                    "risk_level": "High",
                },
            )
        )

    sea_poly = extract_sea_polygon_utm(RASTER_PATH)
    if sea_poly and not sea_poly.is_empty:
        water_features.append(
            to_geojson_feature(
                sea_poly,
                {
                    "layer_type": "sea_coast_water",
                    "regulation": "Bay of Bengal High-Tide Marine Extent",
                    "setback_m": 0,
                    "risk_level": "Prohibited",
                },
            )
        )
        crz_200 = clean_geom(sea_poly.buffer(200.0).difference(sea_poly)).simplify(3.0, preserve_topology=True)
        water_features.append(
            to_geojson_feature(
                crz_200,
                {
                    "layer_type": "crz_200m_ndz",
                    "regulation": "CRZ No-Development Zone (0-200m from HTL)",
                    "setback_m": 200,
                    "risk_level": "Critical",
                },
            )
        )
        crz_500 = clean_geom(sea_poly.buffer(500.0).difference(sea_poly)).simplify(3.0, preserve_topology=True)
        water_features.append(
            to_geojson_feature(
                crz_500,
                {
                    "layer_type": "crz_500m_coast",
                    "regulation": "Coastal Regulation Zone (500m from HTL)",
                    "setback_m": 500,
                    "risk_level": "Elevated",
                },
            )
        )

    w_mb = save_fc(WATER_OUT, "water_and_buffers", water_features)
    print(f"[2/3] Saved {WATER_OUT} ({len(water_features)} layers, {w_mb} MB)")

    # 3. Build restricted_zones.geojson
    restricted_features = []
    restricted_specs = [
        ("Protected Use Zone - Forest", "forest_conservation", "Reserve Forest / Green Zone (No Development)", 90),
        ("Protected Use Zone - Hills", "hills_slope_zone", "Brown Zone Hills & Steep Slopes", 85),
        ("Protected Use Zone (Eco-sensitive)", "eco_sensitive_zone", "Eco-Sensitive / Biodiversity Conservation Buffer", 90),
        ("Protected Use Zone - Blue (Water)", "water_body_zone", "Blue Zone Water Body / Drainage Basin", 95),
    ]
    for lu, rtype, desc, risk in restricted_specs:
        g = dissolved_by_lu.get(lu)
        if g and not g.is_empty:
            restricted_features.append(
                to_geojson_feature(
                    g,
                    {
                        "restriction_type": rtype,
                        "landuse": lu,
                        "description": desc,
                        "risk_score": risk,
                    },
                )
            )

    ind_geom = dissolved_by_lu.get("Industrial - Work Centre Zone")
    if ind_geom and not ind_geom.is_empty:
        ind_buf = clean_geom(ind_geom.buffer(50.0).difference(ind_geom)).simplify(2.0, preserve_topology=True)
        restricted_features.append(
            to_geojson_feature(
                ind_buf,
                {
                    "restriction_type": "industrial_50m_green_buffer",
                    "landuse": "Industrial Buffer Zone",
                    "description": "Mandatory 50m Green Buffer around Anakapalli/Nakkapalle Industrial Zones",
                    "risk_score": 65,
                },
            )
        )

    r_mb = save_fc(RESTRICTED_OUT, "restricted_zones", restricted_features)
    print(f"[3/3] Saved {RESTRICTED_OUT} ({len(restricted_features)} layers, {r_mb} MB)")
    print(f"All Option A layers completed in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
