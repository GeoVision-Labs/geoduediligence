"""
Step 2 (Phase 2 & Phase 3): Extract Cadastral Parcels + Option A Derived Layers
for all 6 VMRDA Master Plan 2041 sheets (p1 - p6) into Output/vmrda_sheets/p{1..6}/.

Fast implementation:
  - OpenCV morphological dilation for metric 9m / 30m water buffers & 50m industrial buffers
  - Shapely 2.x vectorized EPSG:32644 -> EPSG:4326 coordinate transforms
  - PDF text label enrichment for p4 and p6
"""

import argparse
import json
import os
import re
import time
import cv2
import fitz
import numpy as np
import rasterio
from rasterio.features import shapes
from pyproj import Transformer
import shapely
from shapely.geometry import Point, Polygon, MultiPolygon, mapping, shape
from shapely.ops import unary_union
from shapely.strtree import STRtree

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_BASE = os.path.join(ROOT_DIR, "Output", "vmrda_sheets")

PDF_MAP = {
    4: os.path.join(ROOT_DIR, "VMR Master Plan 2041_Part4.pdf"),
    6: os.path.join(ROOT_DIR, "VMR Master Plan 2041_Part6.pdf"),
}

_TO_WGS = Transformer.from_crs("EPSG:32644", "EPSG:4326", always_xy=True)


def vec_to_wgs(geom):
    return shapely.transform(geom, lambda c: np.column_stack(_TO_WGS.transform(c[:, 0], c[:, 1])))


ZONES = {
    1: ("Agriculture Use Zone", "AG-1", 45),
    2: ("Residential Use Zone", "R-1", 12),
    3: ("Mixed Use Zone", "MU-1", 18),
    4: ("Commercial Use Zone", "C-1", 15),
    5: ("Industrial - Work Centre Zone", "IND-1", 25),
    6: ("Public and Semi Public Use", "PSP-1", 30),
    7: ("Recreational Use Zone", "REC-1", 75),
    8: ("Protected Use Zone - Forest", "GZ-1", 90),
    9: ("Protected Use Zone - Blue (Water)", "WZ-1", 95),
    10: ("Protected Use Zone - Hills", "BZ-1", 85),
    11: ("Protected Use Zone (Eco-sensitive)", "ESZ-1", 90),
    12: ("Special Area Use Zone", "SP-1", 70),
    13: ("Road / Open space (unparcelled)", "RD-1", 65),
}

SURVEY_RE = re.compile(r"^\d{1,4}(?:/[0-9A-Za-z]{1,4})?$")
NON_VILLAGE_RE = re.compile(
    r"^(?:M|\d+\s*M|LP.*|DPMS.*|DTCP.*|\d+(?:/\d+)?)$", re.IGNORECASE
)


def clean_geom(geom):
    if geom is None or geom.is_empty:
        return geom
    if not geom.is_valid:
        geom = geom.buffer(0)
    return geom


def save_fc(path: str, name: str, features: list) -> float:
    fc = {"type": "FeatureCollection", "name": name, "features": features}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(fc, f)
    return round(os.path.getsize(path) / (1024 * 1024), 2)


def to_wgs_feature(geom_utm, props: dict) -> dict:
    area_sqm = round(geom_utm.area, 1)
    area_acres = round(area_sqm * 0.000247105381, 3)
    geom_wgs = clean_geom(vec_to_wgs(geom_utm))
    p = dict(props)
    p["area_sqm"] = area_sqm
    p["area_acres"] = area_acres
    return {"type": "Feature", "properties": p, "geometry": mapping(geom_wgs)}


def to_wgs_features_batch(geoms_utm: list, props_list: list) -> list:
    if not geoms_utm:
        return []
    wgs_arr = shapely.transform(
        np.array(geoms_utm, dtype=object),
        lambda c: np.round(np.column_stack(_TO_WGS.transform(c[:, 0], c[:, 1])), 7),
    )
    feats = []
    for g_utm, g_wgs, props in zip(geoms_utm, wgs_arr, props_list):
        area_sqm = round(g_utm.area, 1)
        p = dict(props)
        p["area_sqm"] = area_sqm
        p["area_acres"] = round(area_sqm * 0.000247105381, 3)
        feats.append({"type": "Feature", "properties": p, "geometry": mapping(g_wgs)})
    return feats


def vectorize_binary_mask(bin_mask: np.ndarray, transform, min_area_sqm: float, simplify_m: float):
    """Vectorize a uint8 binary mask into a single clean Polygon/MultiPolygon in UTM."""
    if int(bin_mask.sum()) < 10:
        return None
    polys = []
    for gd, v in shapes(bin_mask, mask=bin_mask, transform=transform):
        if v != 1:
            continue
        g = clean_geom(shape(gd))
        if g.is_empty or g.area < min_area_sqm:
            continue
        gs = clean_geom(g.simplify(simplify_m, preserve_topology=True))
        if gs.is_empty or gs.area < min_area_sqm:
            continue
        if isinstance(gs, MultiPolygon):
            polys.extend([p for p in gs.geoms if p.area >= min_area_sqm])
        elif isinstance(gs, Polygon):
            polys.append(gs)
    if not polys:
        return None
    return polys[0] if len(polys) == 1 else MultiPolygon(polys)


def classify_rgb_array(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    r = rgb[0].astype(np.int16)
    g = rgb[1].astype(np.int16)
    b = rgb[2].astype(np.int16)

    zone = np.zeros(r.shape, dtype=np.uint8)
    sea_mask = (r >= 175) & (r <= 215) & (g >= 220) & (g <= 245) & (b >= 245)

    is_forest = (r < 75) & (g >= 80) & (g <= 155) & (b < 105)
    is_special = (r < 55) & (g < 70) & (b >= 80) & (b <= 155)
    is_dark_line = (r < 110) & (g < 110) & (b < 110) & (~is_forest) & (~is_special)

    zone[(r >= 175) & (r <= 235) & (g >= 225) & (b >= 150) & (b <= 220)] = 1
    zone[(r >= 220) & (g >= 220) & (b >= 110) & (b <= 185)] = 2
    zone[(r >= 215) & (g >= 120) & (g <= 200) & (b < 80)] = 3
    zone[(r < 50) & (g < 50) & (b >= 200)] = 4
    zone[(r >= 175) & (g >= 75) & (g <= 160) & (b >= 200)] = 5
    zone[(r >= 195) & (g < 75) & (b < 75)] = 6
    zone[(r < 60) & (g >= 205) & (b < 60)] = 7
    zone[is_forest] = 8
    zone[(r >= 80) & (r <= 155) & (g >= 185) & (g <= 240) & (b >= 225)] = 9
    zone[(r >= 130) & (r <= 195) & (g >= 80) & (g <= 145) & (b < 55)] = 10
    zone[(zone == 0) & (r >= 130) & (r <= 185) & (g >= 165) & (g <= 215) & (b >= 110) & (b <= 165) & (g > r)] = 11
    zone[is_special] = 12
    zone[(zone == 0) & (np.abs(r - g) < 12) & (np.abs(g - b) < 12) & (r >= 115) & (r <= 175)] = 13

    zone[sea_mask] = 0
    return zone, sea_mask, is_dark_line


def extract_pdf_labels_utm(pdf_path: str, raster_transform) -> tuple[list, list]:
    doc = fitz.open(pdf_path)
    page = doc[0]
    scale_px = 22800.0 / page.rect.width
    surveys, villages = [], []
    for b in page.get_text("blocks"):
        if b[0] >= 6900:
            continue
        txt = b[4].strip().replace("\n", " ")
        if not txt or len(txt) > 40:
            continue
        px = ((b[0] + b[2]) / 2.0) * scale_px
        py = ((b[1] + b[3]) / 2.0) * scale_px
        e, n = raster_transform * (px, py)
        pt = Point(e, n)
        if SURVEY_RE.match(txt):
            surveys.append((pt, txt))
        elif not NON_VILLAGE_RE.match(txt) and sum(c.isalpha() for c in txt) >= 4:
            if not any(w in txt.lower() for w in ["bay of bengal", "district", "road", "zone", "buffer", "forest"]):
                villages.append((pt, txt))
    return surveys, villages


def process_raster_sheet(sheet_num: int) -> dict:
    tif_path = os.path.join(OUT_BASE, f"p{sheet_num}", f"p{sheet_num}_georef.tif")
    out_dir = os.path.join(OUT_BASE, f"p{sheet_num}")
    os.makedirs(out_dir, exist_ok=True)

    with rasterio.open(tif_path) as src:
        map_w, map_h = 19160, src.height
        dw, dh = map_w // 2, map_h // 2
        rgb = src.read(window=rasterio.windows.Window(0, 0, map_w, map_h), out_shape=(3, dh, dw))
        d_transform = src.transform * src.transform.scale(map_w / dw, map_h / dh)
        full_transform = src.transform

    zone_mask, sea_mask, dark_line = classify_rgb_array(rgb)

    # 1. Sea polygon
    sea_poly_utm = None
    if int(sea_mask.sum()) > 5000:
        sea_u8 = sea_mask.astype(np.uint8)
        sea_geoms = [clean_geom(shape(gd)) for gd, v in shapes(sea_u8, mask=sea_u8, transform=d_transform) if v == 1]
        sea_geoms = [sg for sg in sea_geoms if sg.area >= 200_000.0]
        if sea_geoms:
            su = unary_union(sea_geoms).buffer(10.0).buffer(-10.0)
            if isinstance(su, Polygon):
                su = Polygon(su.exterior)
            elif isinstance(su, MultiPolygon):
                su = MultiPolygon([Polygon(p.exterior) for p in su.geoms if p.area >= 200_000.0])
            sea_poly_utm = clean_geom(su.simplify(6.0, preserve_topology=True))

    # 2. Dissolved Zoning (vmrda_zoning.geojson)
    k3 = np.ones((3, 3), dtype=np.uint8)
    zoning_feats = []
    dissolved = {}
    zone_bins = {}
    for zid in range(1, 14):
        z_bin = (zone_mask == zid).astype(np.uint8)
        if int(z_bin.sum()) < 25:
            continue
        z_closed = cv2.morphologyEx(z_bin, cv2.MORPH_CLOSE, k3)
        zone_bins[zid] = z_closed
        lu_name, z_code, risk = ZONES[zid]
        u = vectorize_binary_mask(z_closed, d_transform, min_area_sqm=2000.0, simplify_m=6.0)
        if u is None:
            continue
        dissolved[lu_name] = u
        zoning_feats.append(
            to_wgs_feature(
                u,
                {
                    "sheet": f"p{sheet_num}",
                    "zone_code": z_code,
                    "zone_name": lu_name,
                    "landuse": lu_name,
                    "base_risk_score": risk,
                },
            )
        )
    z_mb = save_fc(os.path.join(out_dir, "vmrda_zoning.geojson"), f"p{sheet_num}_zoning", zoning_feats)
    print(f"    zoning: {len(zoning_feats)} zones ({z_mb} MB)", flush=True)

    # 3. Water & Buffers + CRZ (fast OpenCV circular dilation at ~5.08 m/px)
    water_feats = []
    w_bin = zone_bins.get(9)
    inland_water = dissolved.get("Protected Use Zone - Blue (Water)")
    if w_bin is not None and inland_water is not None:
        water_feats.append(to_wgs_feature(inland_water, {"sheet": f"p{sheet_num}", "layer_type": "waterbody", "setback_m": 0, "risk_level": "Critical"}))
        # 9m ~ 2px radius; 30m ~ 6px radius
        k_9m = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        b9_mask = ((cv2.dilate(w_bin, k_9m) > 0) & (w_bin == 0)).astype(np.uint8)
        b9 = vectorize_binary_mask(b9_mask, d_transform, min_area_sqm=600.0, simplify_m=5.0)
        if b9 is not None:
            water_feats.append(to_wgs_feature(b9, {"sheet": f"p{sheet_num}", "layer_type": "water_buffer_9m", "setback_m": 9, "risk_level": "High"}))

        k_30m = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))
        b30_mask = ((cv2.dilate(w_bin, k_30m) > 0) & (w_bin == 0)).astype(np.uint8)
        b30 = vectorize_binary_mask(b30_mask, d_transform, min_area_sqm=1200.0, simplify_m=6.0)
        if b30 is not None:
            water_feats.append(to_wgs_feature(b30, {"sheet": f"p{sheet_num}", "layer_type": "water_buffer_30m", "setback_m": 30, "risk_level": "High"}))

    if sea_poly_utm and not sea_poly_utm.is_empty:
        water_feats.append(to_wgs_feature(sea_poly_utm, {"sheet": f"p{sheet_num}", "layer_type": "sea_coast_water", "setback_m": 0, "risk_level": "Prohibited"}))
        c200 = clean_geom(sea_poly_utm.buffer(200.0).difference(sea_poly_utm)).simplify(5.0, preserve_topology=True)
        water_feats.append(to_wgs_feature(c200, {"sheet": f"p{sheet_num}", "layer_type": "crz_200m_ndz", "setback_m": 200, "risk_level": "Critical"}))
        c500 = clean_geom(sea_poly_utm.buffer(500.0).difference(sea_poly_utm)).simplify(5.0, preserve_topology=True)
        water_feats.append(to_wgs_feature(c500, {"sheet": f"p{sheet_num}", "layer_type": "crz_500m_coast", "setback_m": 500, "risk_level": "Elevated"}))

    w_mb = save_fc(os.path.join(out_dir, "water_and_buffers.geojson"), f"p{sheet_num}_water_buffers", water_feats)
    print(f"    water: {len(water_feats)} layers ({w_mb} MB)", flush=True)

    # 4. Restricted Zones
    rest_feats = []
    specs = [
        ("Protected Use Zone - Forest", "forest_conservation", "Reserve Forest / Green Zone", 90),
        ("Protected Use Zone - Hills", "hills_slope_zone", "Brown Zone Hills & Steep Slopes", 85),
        ("Protected Use Zone (Eco-sensitive)", "eco_sensitive_zone", "Eco-Sensitive Conservation Buffer", 90),
        ("Protected Use Zone - Blue (Water)", "water_body_zone", "Blue Zone Water Body", 95),
        ("Special Area Use Zone", "special_area_zone", "Special Area / Naval / Port Restricted Zone", 70),
    ]
    for lu, rtype, desc, risk in specs:
        g = dissolved.get(lu)
        if g and not g.is_empty:
            rest_feats.append(to_wgs_feature(g, {"sheet": f"p{sheet_num}", "restriction_type": rtype, "landuse": lu, "description": desc, "risk_score": risk}))

    ind_bin = zone_bins.get(5)
    if ind_bin is not None:
        # 50m ~ 10px radius
        k_50m = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (21, 21))
        ibuf_mask = ((cv2.dilate(ind_bin, k_50m) > 0) & (ind_bin == 0)).astype(np.uint8)
        ibuf = vectorize_binary_mask(ibuf_mask, d_transform, min_area_sqm=1500.0, simplify_m=6.0)
        if ibuf is not None:
            rest_feats.append(to_wgs_feature(ibuf, {"sheet": f"p{sheet_num}", "restriction_type": "industrial_50m_green_buffer", "landuse": "Industrial Buffer Zone", "description": "Mandatory 50m Green Buffer around Industrial Zones", "risk_score": 65}))

    r_mb = save_fc(os.path.join(out_dir, "restricted_zones.geojson"), f"p{sheet_num}_restricted", rest_feats)
    print(f"    restricted: {len(rest_feats)} layers ({r_mb} MB)", flush=True)

    # 5. Individual Parcels (split by dark survey lines)
    parcel_zone = zone_mask.copy()
    parcel_zone[dark_line] = 0

    survey_pts, village_pts = ([], [])
    if sheet_num in PDF_MAP and os.path.exists(PDF_MAP[sheet_num]):
        survey_pts, village_pts = extract_pdf_labels_utm(PDF_MAP[sheet_num], full_transform)

    s_tree = STRtree([pt for pt, _ in survey_pts]) if survey_pts else None
    v_tree = STRtree([pt for pt, _ in village_pts]) if village_pts else None

    parcel_utms = []
    parcel_props = []
    min_area_sqm = 750.0
    idx_counter = 0
    k2 = np.ones((2, 2), dtype=np.uint8)

    for zid in range(1, 14):
        z_bin = (parcel_zone == zid).astype(np.uint8)
        if int(z_bin.sum()) < 30:
            continue
        z_bin = cv2.morphologyEx(z_bin, cv2.MORPH_OPEN, k2)
        lu_name, z_code, _ = ZONES[zid]
        for gd, val in shapes(z_bin, mask=z_bin, transform=d_transform):
            if val != 1:
                continue
            g = clean_geom(shape(gd))
            if g.is_empty or g.area < min_area_sqm:
                continue
            g = clean_geom(g.simplify(5.0, preserve_topology=True))
            if g.is_empty or g.area < min_area_sqm:
                continue

            idx_counter += 1
            survey_no = f"S{idx_counter}"
            id_source = "synthetic"
            if s_tree is not None:
                cands = s_tree.query(g, predicate="intersects")
                if len(cands) > 0:
                    survey_no = survey_pts[int(cands[0])][1]
                    id_source = "pdf_text"

            village = None
            if v_tree is not None:
                nearest_idx = v_tree.nearest(g.centroid)
                if nearest_idx is not None:
                    v_pt, v_name = village_pts[int(nearest_idx)]
                    if g.centroid.distance(v_pt) <= 3500.0:
                        village = v_name

            parcel_utms.append(g)
            parcel_props.append({
                "parcel_uid": f"VMR-P{sheet_num}-{survey_no}-{idx_counter}",
                "parcel_type": "road_or_open" if zid == 13 else "parcel",
                "survey_no": survey_no,
                "id_source": id_source,
                "village": village,
                "sheet": f"p{sheet_num}",
                "landuse": lu_name,
                "zone_code": z_code,
            })

    parcel_feats = to_wgs_features_batch(parcel_utms, parcel_props)
    p_mb = save_fc(os.path.join(out_dir, "parcels.geojson"), f"p{sheet_num}_parcels", parcel_feats)
    return {"parcels": len(parcel_feats), "p_mb": p_mb, "z_mb": z_mb, "w_mb": w_mb, "r_mb": r_mb}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sheets", nargs="+", type=int, default=[2, 3, 4, 5, 6])
    args = parser.parse_args()

    t0 = time.time()
    for i in args.sheets:
        ts = time.time()
        print(f"[P{i}] Extracting parcels + Option A layers...", flush=True)
        res = process_raster_sheet(i)
        print(
            f"  p{i} COMPLETE: {res['parcels']} parcels ({res['p_mb']} MB) in {time.time() - ts:.1f}s",
            flush=True,
        )
    print(f"\nStep 2 (sheets {args.sheets}) completed in {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
