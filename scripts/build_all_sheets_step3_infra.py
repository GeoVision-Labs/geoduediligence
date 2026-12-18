"""
Step 3 (Phase 4): Extract Roads, Road Widening Buffers, Railways, and Admin Boundaries
for all 6 VMRDA Master Plan 2041 sheets (p1 - p6) into Output/vmrda_sheets/p{1..6}/.

- For P1: re-projects existing Option B layers (roads, road_widening_buffers, railways, admin_boundaries)
  from Output/newp1parcels onto the unified mosaic_georef.json transform.
- For P2-P6: extracts raster + PDF hybrid infrastructure layers from p{i}_georef.tif
  (plus Part4/Part6 PDF boundary/width enrichment for P4 and P6).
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
from shapely.geometry import LineString, MultiLineString, Polygon, MultiPolygon, Point, mapping, shape
from shapely.ops import linemerge, unary_union
from shapely.strtree import STRtree

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_BASE = os.path.join(ROOT_DIR, "Output", "vmrda_sheets")
P1_OLD_DIR = os.path.join(ROOT_DIR, "Output", "newp1parcels")

PDF_MAP = {
    4: os.path.join(ROOT_DIR, "VMR Master Plan 2041_Part4.pdf"),
    6: os.path.join(ROOT_DIR, "VMR Master Plan 2041_Part6.pdf"),
}

_TO_UTM = Transformer.from_crs("EPSG:4326", "EPSG:32644", always_xy=True)
_TO_WGS = Transformer.from_crs("EPSG:32644", "EPSG:4326", always_xy=True)

ROAD_WIDTH_RE = re.compile(r"^(18|24|30|45|60|75|80)\s*M$", re.IGNORECASE)


def vec_to_wgs(geom):
    return shapely.transform(
        geom, lambda c: np.round(np.column_stack(_TO_WGS.transform(c[:, 0], c[:, 1])), 7)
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


def skeletonize_binary(bin_mask: np.ndarray, max_iters: int = 25) -> np.ndarray:
    """Fast OpenCV morphological thinning/skeletonization."""
    img = (bin_mask > 0).astype(np.uint8) * 255
    skel = np.zeros_like(img)
    element = cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3))
    for _ in range(max_iters):
        eroded = cv2.erode(img, element)
        temp = cv2.dilate(eroded, element)
        temp = cv2.subtract(img, temp)
        skel = cv2.bitwise_or(skel, temp)
        img = eroded
        if cv2.countNonZero(img) == 0:
            break
    return (skel > 0).astype(np.uint8)


def trace_skeleton_lines_utm(skel: np.ndarray, transform, min_len_m: float = 80.0, simplify_m: float = 5.0) -> list:
    """
    Convert a 1-px skeleton mask into simplified LineStrings in EPSG:32644 using
    connected components + contour/polygonal centerline approximation.
    """
    if int(skel.sum()) < 8:
        return []
    # Dilate by 1px and extract contours, or trace connected pixel components
    # Using cv2.findContours on slightly dilated skeleton + taking half-loop or direct RDP
    # Better: trace pixel graph on each connected component directly!
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(skel, connectivity=8)
    lines = []
    for lbl in range(1, num_labels):
        area = stats[lbl, cv2.CC_STAT_AREA]
        if area < 8:
            continue
        x0, y0, w, h = stats[lbl, cv2.CC_STAT_LEFT], stats[lbl, cv2.CC_STAT_TOP], stats[lbl, cv2.CC_STAT_WIDTH], stats[lbl, cv2.CC_STAT_HEIGHT]
        comp = (labels[y0 : y0 + h, x0 : x0 + w] == lbl)
        # Order pixels via simple greedy 8-neighbor walk from endpoints
        ys, xs = np.where(comp)
        pts_set = set(zip(xs.tolist(), ys.tolist()))
        if len(pts_set) < 8:
            continue

        # Find degree-1 endpoints to start walking
        nbrs_map = {}
        for x, y in pts_set:
            nbs = []
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    if (x + dx, y + dy) in pts_set:
                        nbs.append((x + dx, y + dy))
            nbrs_map[(x, y)] = nbs

        visited = set()
        endpoints = [p for p, nbs in nbrs_map.items() if len(nbs) == 1]
        seeds = endpoints + [p for p in pts_set]

        for start in seeds:
            if start in visited:
                continue
            stack = [(start, [start])]
            visited.add(start)
            while stack:
                curr, chain = stack.pop()
                next_nbs = [nb for nb in nbrs_map[curr] if nb not in visited]
                if not next_nbs:
                    if len(chain) >= 6:
                        utm_pts = [transform * (px + x0 + 0.5, py + y0 + 0.5) for px, py in chain]
                        ls = LineString(utm_pts).simplify(simplify_m, preserve_topology=False)
                        if ls.length >= min_len_m:
                            lines.append(ls)
                    continue
                # Continue first neighbor on same chain, push branches as new chains
                first = next_nbs[0]
                visited.add(first)
                for extra in next_nbs[1:]:
                    visited.add(extra)
                    stack.append((extra, [curr, extra]))
                stack.append((first, chain + [first]))
    return lines


def reproject_p1_infra() -> dict:
    """Re-project P1 Option B GeoJSONs from Output/newp1parcels onto unified mosaic grid."""
    with open(os.path.join(P1_OLD_DIR, "georeference_gcps.json"), "r", encoding="utf-8") as f:
        old_t = json.load(f)["t"]
    old_a, old_b, old_tx, old_ty = old_t["a"], old_t["b"], old_t["tx"], old_t["ty"]
    old_det = old_a * old_a + old_b * old_b

    p1_out = os.path.join(OUT_BASE, "p1")
    with rasterio.open(os.path.join(p1_out, "p1_georef.tif")) as src:
        new_t = src.transform

    def shift_wgs_to_new_utm(coords):
        e_old, n_old = _TO_UTM.transform(coords[:, 0], coords[:, 1])
        de, dn = e_old - old_tx, n_old - old_ty
        px = (old_a * de + old_b * dn) / old_det
        py = (old_b * de - old_a * dn) / old_det
        e_new = new_t.a * px + new_t.b * py + new_t.c
        n_new = new_t.d * px + new_t.e * py + new_t.f
        return np.round(np.column_stack(_TO_WGS.transform(e_new, n_new)), 7)

    stats = {}
    for fname in ["roads.geojson", "road_widening_buffers.geojson", "railways.geojson", "admin_boundaries.geojson"]:
        src_path = os.path.join(P1_OLD_DIR, fname)
        dst_path = os.path.join(p1_out, fname)
        with open(src_path, "r", encoding="utf-8") as f:
            gj = json.load(f)
        geoms = [shape(feat["geometry"]) for feat in gj["features"]]
        if geoms:
            shifted = shapely.transform(np.array(geoms, dtype=object), shift_wgs_to_new_utm)
            for feat, g_new in zip(gj["features"], shifted):
                feat["geometry"] = mapping(clean_geom(g_new))
                feat["properties"]["sheet"] = "p1"
        mb = save_fc(dst_path, f"p1_{fname.replace('.geojson', '')}", gj["features"])
        stats[fname] = (len(gj["features"]), mb)
    return stats


def extract_pdf_boundaries_and_widths(pdf_path: str, full_transform) -> tuple[list, list]:
    """Extract (admin_boundary_features_utm, road_width_pts_utm) from Part4/Part6 PDFs."""
    doc = fitz.open(pdf_path)
    page = doc[0]
    scale_px = 22800.0 / page.rect.width

    # 1. Road width markers from text blocks
    width_pts = []
    for b in page.get_text("blocks"):
        if b[0] >= 6900:
            continue
        txt = b[4].strip().replace("\n", " ")
        m = ROAD_WIDTH_RE.match(txt)
        if m:
            px = ((b[0] + b[2]) / 2.0) * scale_px
            py = ((b[1] + b[3]) / 2.0) * scale_px
            e, n = full_transform * (px, py)
            width_pts.append((Point(e, n), int(m.group(1))))

    # 2. Vector boundary strokes from PDF drawings
    # Legend styles: VMR Boundary=(0,0,0) w=3.96; District=(1,0,0) w=2.16; Mandal=(0,0.15,0.45) w=2.88; Village=(0.45,0,0) w=1.80
    b_lines = {"vmrda_boundary": [], "district_boundary": [], "mandal_boundary": [], "village_boundary": []}
    for d in page.get_drawings():
        r = d["rect"]
        if r.x1 >= 6900:
            continue
        col = d.get("color")
        if not col:
            continue
        w = round(float(d.get("width") or 0.0), 2)
        cr, cg, cb = round(col[0], 2), round(col[1], 2), round(col[2], 2)

        btype = None
        if (cr, cg, cb) == (0.0, 0.0, 0.0) and w >= 3.5:
            btype = "vmrda_boundary"
        elif cr >= 0.9 and cg <= 0.1 and cb <= 0.1 and 1.8 <= w <= 2.4:
            btype = "district_boundary"
        elif cr <= 0.05 and 0.1 <= cg <= 0.2 and cb >= 0.4 and 1.8 <= w <= 3.2:
            btype = "mandal_boundary"
        elif 0.4 <= cr <= 0.5 and cg <= 0.05 and cb <= 0.05 and 0.8 <= w <= 2.1:
            btype = "village_boundary"
        elif cr <= 0.05 and cg <= 0.05 and cb >= 0.9 and 1.5 <= w <= 2.6:
            btype = "municipal_boundary"
        elif cr <= 0.05 and 0.35 <= cg <= 0.55 and cb >= 0.9 and w >= 2.5:
            btype = "baia_influence_boundary"
        if not btype:
            continue

        pts = []
        for it in d.get("items", []):
            if it[0] == "l":
                p1, p2 = it[1], it[2]
                if not pts or (abs(pts[-1][0] - p1.x) > 0.5 or abs(pts[-1][1] - p1.y) > 0.5):
                    if len(pts) >= 2:
                        utm_pts = [full_transform * (x * scale_px, y * scale_px) for x, y in pts]
                        ls = LineString(utm_pts).simplify(2.0, preserve_topology=False)
                        if ls.length >= 5.0:
                            b_lines.setdefault(btype, []).append(ls)
                    pts = [(p1.x, p1.y), (p2.x, p2.y)]
                else:
                    pts.append((p2.x, p2.y))
        if len(pts) >= 2:
            utm_pts = [full_transform * (x * scale_px, y * scale_px) for x, y in pts]
            ls = LineString(utm_pts).simplify(2.0, preserve_topology=False)
            if ls.length >= 5.0:
                b_lines.setdefault(btype, []).append(ls)

    admin_feats_utm = []
    for btype, lines in b_lines.items():
        if not lines:
            continue
        merged = linemerge(lines)
        geoms = list(merged.geoms) if isinstance(merged, MultiLineString) else [merged]
        for g in geoms:
            if g.length >= 30.0:
                admin_feats_utm.append((g, {"boundary_type": btype}))

    return admin_feats_utm, width_pts


def process_sheet_infra(sheet_num: int, only_rail_admin: bool = False) -> dict:
    out_dir = os.path.join(OUT_BASE, f"p{sheet_num}")
    tif_path = os.path.join(out_dir, f"p{sheet_num}_georef.tif")

    with rasterio.open(tif_path) as src:
        map_w, map_h = 19160, src.height
        dw, dh = map_w // 2, map_h // 2
        rgb = src.read(window=rasterio.windows.Window(0, 0, map_w, map_h), out_shape=(3, dh, dw))
        d_transform = src.transform * src.transform.scale(map_w / dw, map_h / dh)
        full_transform = src.transform

    r = rgb[0].astype(np.int16)
    g = rgb[1].astype(np.int16)
    b = rgb[2].astype(np.int16)

    # PDF enrichment for P4 & P6
    pdf_admin_utm, width_pts = ([], [])
    if sheet_num in PDF_MAP and os.path.exists(PDF_MAP[sheet_num]):
        pdf_admin_utm, width_pts = extract_pdf_boundaries_and_widths(PDF_MAP[sheet_num], full_transform)
    w_tree = STRtree([pt for pt, _ in width_pts]) if width_pts else None

    r_mb, rb_mb = 0.0, 0.0
    road_feats, buf_feats = [], []
    if not only_rail_admin:
        # 1. Roads masks
        red_px = ((r >= 205) & (g <= 65) & (b <= 65)).astype(np.uint8)
        num_l, lbls, st, _ = cv2.connectedComponentsWithStats(red_px, connectivity=8)
        red_linear = np.zeros_like(red_px)
        for l in range(1, num_l):
            area = st[l, cv2.CC_STAT_AREA]
            bw, bh = st[l, cv2.CC_STAT_WIDTH], st[l, cv2.CC_STAT_HEIGHT]
            if area >= 15 and (max(bw, bh) >= 18 and area / max(1, bw * bh) < 0.45):
                red_linear[lbls == l] = 1

        grey_road = (
            (np.abs(r - g) < 12) & (np.abs(g - b) < 12) & (r >= 115) & (r <= 175)
        ).astype(np.uint8)
        grey_road = cv2.morphologyEx(grey_road, cv2.MORPH_CLOSE, np.ones((3, 3), dtype=np.uint8))

        road_utms = []
        road_props = []

        for rclass, mask, default_row_m, min_len in [
            ("proposed_master_plan_road", red_linear, 30, 120.0),
            ("existing_arterial_road", grey_road, 30, 150.0),
        ]:
            skel = skeletonize_binary(mask, max_iters=15)
            lines = trace_skeleton_lines_utm(skel, d_transform, min_len_m=min_len, simplify_m=6.0)
            for ls in lines:
                row_m = default_row_m
                if w_tree is not None:
                    n_idx = w_tree.nearest(ls.centroid)
                    if n_idx is not None and ls.centroid.distance(width_pts[int(n_idx)][0]) <= 350.0:
                        row_m = width_pts[int(n_idx)][1]
                road_utms.append(ls)
                road_props.append({
                    "sheet": f"p{sheet_num}",
                    "road_class": rclass,
                    "row_width_m": row_m,
                    "length_m": round(ls.length, 1),
                })

        if road_utms:
            wgs_arr = vec_to_wgs(np.array(road_utms, dtype=object))
            for g_wgs, props in zip(wgs_arr, road_props):
                road_feats.append({"type": "Feature", "properties": props, "geometry": mapping(g_wgs)})
        r_mb = save_fc(os.path.join(out_dir, "roads.geojson"), f"p{sheet_num}_roads", road_feats)

        # 2. Road Widening Buffers
        by_tier = {}
        for ls, props in zip(road_utms, road_props):
            by_tier.setdefault(props["row_width_m"], []).append(ls)
        for row_m, lines in sorted(by_tier.items()):
            half_m = row_m / 2.0
            u = unary_union([ls.buffer(half_m) for ls in lines]).simplify(5.0, preserve_topology=True)
            u = clean_geom(u)
            if not u.is_empty:
                gwgs = clean_geom(vec_to_wgs(u))
                buf_feats.append({
                    "type": "Feature",
                    "properties": {
                        "sheet": f"p{sheet_num}",
                        "row_width_m": row_m,
                        "half_row_buffer_m": half_m,
                        "area_acres": round(u.area * 0.000247105381, 2),
                    },
                    "geometry": mapping(gwgs),
                })
        rb_mb = save_fc(os.path.join(out_dir, "road_widening_buffers.geojson"), f"p{sheet_num}_road_buffers", buf_feats)

    # 3. Railways (neutral-grey 95..165 railway corridor closed with 11x11 kernel, matching Part 1)
    rail_raw = (
        (r >= 95) & (r <= 165) & ((np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)) <= 8)
    ).astype(np.uint8)
    rail_raw[:25, :] = 0
    rail_raw[-25:, :] = 0
    rail_raw[:, :25] = 0
    rail_closed = cv2.morphologyEx(rail_raw, cv2.MORPH_CLOSE, np.ones((11, 11), dtype=np.uint8))
    num_rl, rlbls, rst, _ = cv2.connectedComponentsWithStats(rail_closed, connectivity=8)
    rail_filtered = np.zeros_like(rail_closed)
    for l in range(1, num_rl):
        area = rst[l, cv2.CC_STAT_AREA]
        bw, bh = rst[l, cv2.CC_STAT_WIDTH], rst[l, cv2.CC_STAT_HEIGHT]
        if area >= 1500 and max(bw, bh) >= 150:
            rail_filtered[rlbls == l] = 1
    rail_skel = skeletonize_binary(rail_filtered, max_iters=14)
    rail_lines = trace_skeleton_lines_utm(rail_skel, d_transform, min_len_m=400.0, simplify_m=6.0)
    rail_feats = []
    if rail_lines:
        wgs_rails = vec_to_wgs(np.array(rail_lines, dtype=object))
        for ls_utm, ls_wgs in zip(rail_lines, wgs_rails):
            rail_feats.append({
                "type": "Feature",
                "properties": {"sheet": f"p{sheet_num}", "rail_type": "railway_line", "length_m": round(ls_utm.length, 1)},
                "geometry": mapping(ls_wgs),
            })
    rl_mb = save_fc(os.path.join(out_dir, "railways.geojson"), f"p{sheet_num}_railways", rail_feats)

    # 4. Admin Boundaries
    admin_utms = []
    admin_props = []
    if pdf_admin_utm:
        for g_utm, props in pdf_admin_utm:
            p = dict(props)
            p["sheet"] = f"p{sheet_num}"
            p["length_m"] = round(g_utm.length, 1)
            admin_utms.append(g_utm)
            admin_props.append(p)
    else:
        mandal_mask = ((r < 45) & (g < 70) & (b >= 80) & (b <= 155)).astype(np.uint8)
        m_skel = skeletonize_binary(mandal_mask, max_iters=8)
        for ls in trace_skeleton_lines_utm(m_skel, d_transform, min_len_m=200.0, simplify_m=6.0):
            admin_utms.append(ls)
            admin_props.append({"sheet": f"p{sheet_num}", "boundary_type": "mandal_or_special_boundary", "length_m": round(ls.length, 1)})

        dist_mask = ((r >= 205) & (g <= 65) & (b <= 65)).astype(np.uint8)
        dist_closed = cv2.morphologyEx(dist_mask, cv2.MORPH_CLOSE, np.ones((7, 7), dtype=np.uint8))
        d_skel = skeletonize_binary(dist_closed, max_iters=8)
        for ls in trace_skeleton_lines_utm(d_skel, d_transform, min_len_m=500.0, simplify_m=8.0):
            admin_utms.append(ls)
            admin_props.append({"sheet": f"p{sheet_num}", "boundary_type": "district_or_corridor_boundary", "length_m": round(ls.length, 1)})

    admin_feats = []
    if admin_utms:
        wgs_adm = vec_to_wgs(np.array(admin_utms, dtype=object))
        for g_wgs, props in zip(wgs_adm, admin_props):
            admin_feats.append({"type": "Feature", "properties": props, "geometry": mapping(g_wgs)})
    ab_mb = save_fc(os.path.join(out_dir, "admin_boundaries.geojson"), f"p{sheet_num}_admin_boundaries", admin_feats)

    return {
        "roads": (len(road_feats), r_mb),
        "buffers": (len(buf_feats), rb_mb),
        "railways": (len(rail_feats), rl_mb),
        "admin": (len(admin_feats), ab_mb),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sheets", nargs="+", type=int, default=[1, 2, 3, 4, 5, 6])
    parser.add_argument("--only-rail-admin", action="store_true")
    args = parser.parse_args()

    t0 = time.time()
    for i in args.sheets:
        ts = time.time()
        print(f"[P{i}] Extracting Step 3 infrastructure...", flush=True)
        if i == 1:
            res = reproject_p1_infra()
        else:
            res = process_sheet_infra(i, only_rail_admin=args.only_rail_admin)
        print(f"  p{i} done in {time.time() - ts:.1f}s -> {res}", flush=True)
    print(f"\nStep 3 infrastructure completed in {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
