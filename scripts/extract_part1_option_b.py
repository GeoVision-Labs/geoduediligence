"""
Option B Hybrid Extraction Pipeline for VMR Master Plan 2041 Part 1
(VMR Master Plan 2041_Part1_English.pdf + p1_georef.tif + legend_styles.json + parcels.geojson).

Generates into Output/newp1parcels/:
  1. admin_boundaries.geojson      - Calibrated PDF vector boundaries (VMRDA, District, Mandal, Village)
                                     + polygonized Village & Mandal regions tagged from PDF labels & parcels.
  2. railways.geojson              - Existing Chennai-Howrah / East Coast Main Line extracted from p1_georef.tif
                                     and skeletonized to metric-accurate LineStrings.
  3. roads.geojson                 - Existing classified roads (NH, SH, MDR, ODR) + Master Plan proposed/RoW
                                     corridors (18M-80M) + 346 unparcelled Road/Open Space polygons.
  4. road_widening_buffers.geojson - Metric EPSG:32644 RoW & road-widening setback corridors (half-RoW buffers
                                     by width tier) + 51 calibrated PDF 'Proposed for Widening' markers.
"""

import json
import math
import os
import re
import time
from collections import Counter, defaultdict

import cv2
import fitz
import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.features import rasterize
from shapely.affinity import scale as shapely_scale
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Point, Polygon, mapping, shape
from shapely.ops import linemerge, polygonize, transform as shapely_transform, unary_union
from shapely.strtree import STRtree

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT_DIR, "Output", "newp1parcels")
PDF_PATH = os.path.join(ROOT_DIR, "VMR Master Plan 2041_Part1_English.pdf")
RASTER_PATH = os.path.join(OUT_DIR, "p1_georef.tif")
PARCELS_PATH = os.path.join(OUT_DIR, "parcels.geojson")
LEGEND_PATH = os.path.join(OUT_DIR, "legend_styles.json")
WATER_PATH = os.path.join(OUT_DIR, "water_and_buffers.geojson")

TO_UTM = Transformer.from_crs("EPSG:4326", "EPSG:32644", always_xy=True).transform
TO_WGS = Transformer.from_crs("EPSG:32644", "EPSG:4326", always_xy=True).transform

ROAD_WIDTH_RE = re.compile(r"^(18|24|30|45|60|75|80)\s*M?$", re.IGNORECASE)
NON_VILLAGE_RE = re.compile(
    r"^(?:M|\d+\s*M|M\s*\d+|LP[\s./-].*|DPMS.*|DTCP.*|\d+(?:/\d+)?)$",
    re.IGNORECASE,
)


def clean_geom(geom):
    if geom is None or geom.is_empty:
        return geom
    if not geom.is_valid:
        geom = geom.buffer(0)
    return geom


def save_fc(path: str, name: str, metadata: dict, features: list) -> float:
    fc = {
        "type": "FeatureCollection",
        "name": name,
        "metadata": metadata,
        "features": features,
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(fc, f, separators=(",", ":"))
    return round(os.path.getsize(path) / (1024 * 1024), 2)


def rgb_norm(d: dict):
    c = d.get("color")
    return tuple(round(v, 3) for v in c) if c else None


def curve_points(p0, p1, p2, p3, n: int = 12):
    out = []
    for i in range(1, n + 1):
        t = i / n
        u = 1.0 - t
        out.append((
            u**3 * p0.x + 3 * u * u * t * p1.x + 3 * u * t * t * p2.x + t**3 * p3.x,
            u**3 * p0.y + 3 * u * u * t * p1.y + 3 * u * t * t * p2.y + t**3 * p3.y,
        ))
    return out


def drawing_to_linestrings(d: dict) -> list:
    paths, current = [], []
    for item in d["items"]:
        op = item[0]
        if op == "l":
            a, b = (item[1].x, item[1].y), (item[2].x, item[2].y)
            if not current:
                current = [a, b]
            elif current[-1] == a:
                current.append(b)
            else:
                if len(current) > 1:
                    paths.append(current)
                current = [a, b]
        elif op == "c":
            a, b, c, e = item[1:5]
            a_xy = (a.x, a.y)
            if not current:
                current = [a_xy]
            elif current[-1] != a_xy:
                if len(current) > 1:
                    paths.append(current)
                current = [a_xy]
            current.extend(curve_points(a, b, c, e))
        elif op in ("re", "qu"):
            if len(current) > 1:
                paths.append(current)
            current = []
    if len(current) > 1:
        paths.append(current)

    out = []
    for p in paths:
        if len(p) > 1 and len(set(p)) > 1:
            ls = LineString(p)
            if ls.length > 0:
                out.append(ls)
    return out


def stitch_dash_lines(lines_utm: list, gap_m: float = 12.0, simplify_m: float = 1.5) -> list:
    """Stitch nearby dashed boundary segments into continuous MultiLineString/LineString chains."""
    if not lines_utm:
        return []
    merged = linemerge(unary_union(lines_utm))
    parts = list(merged.geoms) if isinstance(merged, MultiLineString) else [merged]
    parts = [p for p in parts if not p.is_empty and p.length > 0]
    if len(parts) <= 1 or gap_m <= 0:
        return [p.simplify(simplify_m, preserve_topology=True) for p in parts]

    # Spatial grid on endpoints to greedily bridge short dash gaps
    cell = gap_m
    endpoints = []
    grid = defaultdict(list)
    for idx, ls in enumerate(parts):
        coords = list(ls.coords)
        for end_flag, pt in ((0, coords[0]), (1, coords[-1])):
            endpoints.append((idx, end_flag, pt))
            grid[(int(math.floor(pt[0] / cell)), int(math.floor(pt[1] / cell)))].append((idx, end_flag, pt))

    bridges = []
    used = set()
    for idx, end_flag, pt in endpoints:
        if (idx, end_flag) in used:
            continue
        gx, gy = int(math.floor(pt[0] / cell)), int(math.floor(pt[1] / cell))
        best = None
        best_d2 = gap_m * gap_m
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for jdx, jend, q in grid.get((gx + dx, gy + dy), ()):
                    if jdx == idx or (jdx, jend) in used:
                        continue
                    d2 = (pt[0] - q[0]) ** 2 + (pt[1] - q[1]) ** 2
                    if 0 < d2 <= best_d2:
                        best_d2 = d2
                        best = (jdx, jend, q)
        if best is not None:
            jdx, jend, q = best
            used.add((idx, end_flag))
            used.add((jdx, jend))
            bridges.append(LineString([pt, q]))

    remerged = linemerge(unary_union(parts + bridges))
    out = list(remerged.geoms) if isinstance(remerged, MultiLineString) else [remerged]
    return [g.simplify(simplify_m, preserve_topology=True) for g in out if not g.is_empty and g.length > 0]


def zhang_suen_thin(binary_mask: np.ndarray) -> np.ndarray:
    """Fast vectorized Zhang-Suen skeletonization on a tight binary uint8 (0/1) array."""
    img = np.pad(binary_mask.astype(np.uint8), 1, mode="constant", constant_values=0)
    changed = True
    while changed:
        changed = False
        for step in (0, 1):
            p2 = img[:-2, 1:-1]
            p3 = img[:-2, 2:]
            p4 = img[1:-1, 2:]
            p5 = img[2:, 2:]
            p6 = img[2:, 1:-1]
            p7 = img[2:, :-2]
            p8 = img[1:-1, :-2]
            p9 = img[:-2, :-2]
            c = img[1:-1, 1:-1]
            nb = p2 + p3 + p4 + p5 + p6 + p7 + p8 + p9
            ap = (
                ((p2 == 0) & (p3 == 1)).astype(np.uint8)
                + ((p3 == 0) & (p4 == 1)).astype(np.uint8)
                + ((p4 == 0) & (p5 == 1)).astype(np.uint8)
                + ((p5 == 0) & (p6 == 1)).astype(np.uint8)
                + ((p6 == 0) & (p7 == 1)).astype(np.uint8)
                + ((p7 == 0) & (p8 == 1)).astype(np.uint8)
                + ((p8 == 0) & (p9 == 1)).astype(np.uint8)
                + ((p9 == 0) & (p2 == 1)).astype(np.uint8)
            )
            if step == 0:
                cond2 = (p2 * p4 * p6 == 0) & (p4 * p6 * p8 == 0)
            else:
                cond2 = (p2 * p4 * p8 == 0) & (p2 * p6 * p8 == 0)
            rem = (c == 1) & (nb >= 2) & (nb <= 6) & (ap == 1) & cond2
            if np.any(rem):
                img[1:-1, 1:-1][rem] = 0
                changed = True
    return img[1:-1, 1:-1]


def skeleton_to_polylines(skel: np.ndarray, offset_x: int, offset_y: int, min_spur_px: int = 8) -> list:
    """Trace an 8-connected 1px skeleton into clean pixel-coordinate polylines, pruning short spurs."""
    pts_rc = np.argwhere(skel > 0)
    if len(pts_rc) < 2:
        return []
    pt_set = {(int(r), int(c)) for r, c in pts_rc}

    # Build 8-neighbor adjacency, preferring 4-neighbors over redundant diagonal shortcuts in 2x2 corners
    adj = defaultdict(set)
    for r, c in pt_set:
        orth = [(r + dr, c + dc) for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)) if (r + dr, c + dc) in pt_set]
        for q in orth:
            adj[(r, c)].add(q)
            adj[q].add((r, c))
        for dr, dc in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
            q = (r + dr, c + dc)
            if q in pt_set:
                # Skip diagonal if both shared orthogonal neighbors are present
                if (r + dr, c) in pt_set or (r, c + dc) in pt_set:
                    continue
                adj[(r, c)].add(q)
                adj[q].add((r, c))

    # Iteratively prune short terminal spurs ending at a junction
    def trace_from_node(start, nxt):
        chain = [start, nxt]
        prev, cur = start, nxt
        while len(adj[cur]) == 2:
            nbs = adj[cur]
            other = next(iter(nbs - {prev}))
            if other == start:
                chain.append(other)
                break
            chain.append(other)
            prev, cur = cur, other
        return chain, cur

    nodes = [p for p, nbs in adj.items() if len(nbs) != 2]
    visited_edges = set()
    chains = []

    for node in nodes:
        for nb in list(adj[node]):
            edge = tuple(sorted((node, nb)))
            if edge in visited_edges:
                continue
            chain, end_node = trace_from_node(node, nb)
            for a, b in zip(chain[:-1], chain[1:]):
                visited_edges.add(tuple(sorted((a, b))))
            # Prune short dead-end spur attached to a junction
            if min_spur_px > 0 and len(chain) < min_spur_px:
                d_start, d_end = len(adj[chain[0]]), len(adj[end_node])
                if (d_start == 1 and d_end >= 3) or (d_end == 1 and d_start >= 3):
                    continue
            chains.append(chain)

    # Closed loops (all degree == 2)
    for p in pt_set:
        if len(adj[p]) != 2:
            continue
        for nb in adj[p]:
            edge = tuple(sorted((p, nb)))
            if edge not in visited_edges:
                chain, _ = trace_from_node(p, nb)
                for a, b in zip(chain[:-1], chain[1:]):
                    visited_edges.add(tuple(sorted((a, b))))
                if len(chain) >= 4:
                    chains.append(chain)

    return [[(c + offset_x + 0.5, r + offset_y + 0.5) for r, c in ch] for ch in chains if len(ch) >= 2]


def mask_to_centerlines_utm(
    mask: np.ndarray,
    ov_transform,
    min_area_px: int = 60,
    min_spur_px: int = 8,
    min_len_m: float = 40.0,
    simplify_m: float = 2.5,
    extra_filter=None,
) -> list:
    """Thin connected components of a binary mask into simplified EPSG:32644 LineStrings."""
    num, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    out = []
    for cid in range(1, num):
        x, y, w, h, area = [int(v) for v in stats[cid]]
        if area < min_area_px:
            continue
        if extra_filter and not extra_filter(cid, x, y, w, h, area, labels):
            continue
        sub = (labels[y : y + h, x : x + w] == cid).astype(np.uint8)
        skel = zhang_suen_thin(sub)
        for ch_px in skeleton_to_polylines(skel, x, y, min_spur_px=min_spur_px):
            coords_utm = [ov_transform * pt for pt in ch_px]
            ls = LineString(coords_utm)
            if ls.length >= min_len_m:
                ls = ls.simplify(simplify_m, preserve_topology=True)
                if not ls.is_empty and ls.length >= min_len_m:
                    out.append(ls)
    return out


def extract_pdf_text_metadata(page):
    """Extract PDF village names, mandal names, and road width labels (with bbox/centers)."""
    village_labels = []
    mandal_labels = []
    road_widths = []

    for blk in page.get_text("dict")["blocks"]:
        if blk["type"] != 0:
            continue
        bb = blk["bbox"]
        if bb[0] >= 6900 or bb[1] <= 1300:
            continue
        lines_txt = []
        fonts = set()
        sizes = []
        for ln in blk["lines"]:
            t = "".join(s["text"] for s in ln["spans"]).strip()
            if t:
                lines_txt.append(t)
                for s in ln["spans"]:
                    fonts.add(s["font"])
                    sizes.append(s["size"])
            # Also inspect individual lines for road width tags like '18 M', '80 M'
            if ln["bbox"][0] < 6900 and ln["bbox"][1] > 1300:
                l_fonts = {s["font"] for s in ln["spans"]}
                if "Arial-BoldMT" in l_fonts and t:
                    m = ROAD_WIDTH_RE.match(t)
                    if m:
                        w_val = int(m.group(1))
                        lbb = ln["bbox"]
                        road_widths.append((w_val, (lbb[0] + lbb[2]) / 2.0, (lbb[1] + lbb[3]) / 2.0))

        full_t = " ".join(lines_txt).strip()
        if not full_t:
            continue
        cx, cy = (bb[0] + bb[2]) / 2.0, (bb[1] + bb[3]) / 2.0
        avg_sz = sum(sizes) / len(sizes) if sizes else 0.0

        if "ArialNarrow-Bold" in fonts and "MANDAL" in full_t.upper():
            mname = re.sub(r"\s+MANDAL$", "", full_t, flags=re.IGNORECASE).strip().title()
            mandal_labels.append((mname, cx, cy))
        elif "Arial-BoldMT" in fonts and not NON_VILLAGE_RE.match(full_t) and " M " not in f" {full_t} ":
            # Strip stray 'M' or road numbers if a block happened to merge nearby text
            cleaned = re.sub(r"\b(?:18|24|30|45|60|75|80)\s*M\b", "", full_t).strip()
            if cleaned and not NON_VILLAGE_RE.match(cleaned) and len(cleaned) >= 3:
                village_labels.append((cleaned, cx, cy, avg_sz))

    return village_labels, mandal_labels, road_widths


def build_admin_boundaries(page, drawings, pdf_to_utm, parcels_features, legend_entries):
    """Extract VMRDA, District, Mandal, and Village boundaries + polygonized Village & Mandal regions."""
    # Calibrated map-area stroke mapping verified against legend_styles.json & visual QA
    # (legend widths differ slightly from map-canvas widths on Mandal & Village boundaries)
    boundary_styles = {
        ((0.8, 0.8, 0.8), 5.04): ("vmrda_boundary", "VMR Boundary", "continuous_halo", True),
        ((0.0, 0.0, 0.0), 3.96): ("vmrda_boundary", "VMR Boundary", "dashed_center", False),
        ((1.0, 0.0, 0.0), 2.16): ("district_boundary", "District Boundary", "dashed_line", True),
        ((1.0, 0.922, 0.745), 2.16): ("mandal_boundary", "Mandal Boundary", "continuous_halo", True),
        ((0.0, 0.149, 0.451), 2.16): ("mandal_boundary", "Mandal Boundary", "dashed_center", True),
        ((0.451, 0.0, 0.0), 1.08): ("village_boundary", "Village Boundary", "continuous_line", False),
    }

    raw_lines_utm = defaultdict(list)
    for d in drawings:
        r = d["rect"]
        if r.x1 >= 6900 or r.y1 <= 1300 or not d.get("color"):
            continue
        key = (rgb_norm(d), round(float(d.get("width") or 0.0), 2))
        if key not in boundary_styles:
            continue
        for ls in drawing_to_linestrings(d):
            g_utm = shapely_transform(pdf_to_utm, ls)
            if not g_utm.is_empty and g_utm.length > 0:
                raw_lines_utm[key].append(g_utm)

    features = []
    line_counts = {}
    for key, (btype, lbl, role, stitch) in boundary_styles.items():
        geoms = raw_lines_utm.get(key, [])
        if not geoms:
            continue
        if stitch:
            # Stitch dashed chains (district dashes ~28m apart, mandal dashes ~25-35m)
            gap = 36.0 if btype in ("mandal_boundary", "district_boundary") else 15.0
            geoms = stitch_dash_lines(geoms, gap_m=gap, simplify_m=1.5)
        else:
            merged = linemerge(unary_union(geoms))
            parts = list(merged.geoms) if isinstance(merged, MultiLineString) else [merged]
            geoms = [p.simplify(1.5, preserve_topology=True) for p in parts if not p.is_empty and p.length > 0]

        rgb255 = [int(round(c * 255)) for c in key[0]]
        line_counts[f"{btype}:{role}"] = len(geoms)
        for g_utm in geoms:
            g_wgs = shapely_transform(TO_WGS, g_utm)
            features.append({
                "type": "Feature",
                "properties": {
                    "feature_type": "boundary_line",
                    "boundary_type": btype,
                    "legend_label": lbl,
                    "stroke_role": role,
                    "stroke_rgb_255": rgb255,
                    "width_pt": key[1],
                    "length_m": round(g_utm.length, 1),
                },
                "geometry": mapping(g_wgs),
            })

    # Polygonize Village Boundary lines in EPSG:32644
    village_lines = raw_lines_utm.get(((0.451, 0.0, 0.0), 1.08), [])
    village_polys_utm = [
        clean_geom(p)
        for p in polygonize(unary_union(village_lines))
        if p.area >= 25_000.0
    ]

    # Prepare PDF village & mandal label points in UTM + parcel centroid spatial index
    v_labels_pdf, m_labels_pdf, _ = extract_pdf_text_metadata(page)
    v_labels_utm = [(name, pdf_to_utm(x, y), sz) for name, x, y, sz in v_labels_pdf]
    m_labels_utm = [(name, Point(pdf_to_utm(x, y))) for name, x, y in m_labels_pdf]

    parcel_pts = []
    parcel_meta = []
    null_village_parcels = []
    for feat in parcels_features:
        props = feat["properties"]
        g_utm = clean_geom(shapely_transform(TO_UTM, shape(feat["geometry"])))
        c = g_utm.centroid
        parcel_pts.append(c)
        parcel_meta.append((props.get("village"), props.get("mandal")))
        if not props.get("village"):
            null_village_parcels.append(c)

    p_tree = STRtree(parcel_pts)

    village_poly_records = []
    by_mandal = defaultdict(list)

    for idx, poly_utm in enumerate(village_polys_utm):
        # 1. Parcel majority vote inside this village polygon
        cand_idxs = p_tree.query(poly_utm)
        v_votes = Counter()
        m_votes = Counter()
        p_count = 0
        for ci in cand_idxs:
            if poly_utm.contains(parcel_pts[ci]):
                p_count += 1
                v, m = parcel_meta[ci]
                if v and "unnamed" not in v.lower() and "reserve forest" not in v.lower():
                    v_votes[v] += 1
                if m:
                    m_votes[m] += 1

        # 2. PDF village label inside polygon (prefer larger font size when multiple exist)
        pdf_inside = [
            (name, sz)
            for name, pt_xy, sz in v_labels_utm
            if poly_utm.contains(Point(pt_xy))
        ]
        pdf_inside.sort(key=lambda item: -item[1])

        v_name = None
        name_source = None
        if pdf_inside and v_votes:
            # Prefer real parcel-verified village name; use PDF label if clean
            v_name = v_votes.most_common(1)[0][0]
            name_source = "parcels_and_pdf"
        elif pdf_inside:
            v_name = pdf_inside[0][0]
            name_source = "pdf_label"
        elif v_votes:
            v_name = v_votes.most_common(1)[0][0]
            name_source = "parcels_majority"
        else:
            # Nearest PDF village label
            c_pt = poly_utm.centroid
            best_v = min(v_labels_utm, key=lambda item: c_pt.distance(Point(item[1])))
            v_name = best_v[0]
            name_source = "pdf_nearest"

        if m_votes:
            m_name = m_votes.most_common(1)[0][0]
        else:
            c_pt = poly_utm.centroid
            m_name = min(m_labels_utm, key=lambda item: c_pt.distance(item[1]))[0]

        by_mandal[m_name].append(poly_utm)
        village_poly_records.append((poly_utm, v_name, m_name, p_count))

        poly_clean = clean_geom(poly_utm.simplify(1.5, preserve_topology=True))
        area_sqm = round(poly_utm.area, 1)
        g_wgs = clean_geom(shapely_transform(TO_WGS, poly_clean))
        features.append({
            "type": "Feature",
            "properties": {
                "feature_type": "admin_polygon",
                "admin_level": "village",
                "boundary_type": "village_polygon",
                "village_name": v_name,
                "pdf_labels": [x[0] for x in pdf_inside],
                "mandal_name": m_name,
                "name_source": name_source,
                "parcel_count": p_count,
                "area_sqm": area_sqm,
                "area_acres": round(area_sqm * 0.000247105381, 2),
            },
            "geometry": mapping(g_wgs),
        })

    # Dissolve village polygons into Mandal polygons
    for m_name, polys in sorted(by_mandal.items()):
        m_union = clean_geom(clean_geom(unary_union(polys).buffer(1.0).buffer(-1.0)).simplify(2.5, preserve_topology=True))
        area_sqm = round(m_union.area, 1)
        g_wgs = clean_geom(shapely_transform(TO_WGS, m_union))
        features.append({
            "type": "Feature",
            "properties": {
                "feature_type": "admin_polygon",
                "admin_level": "mandal",
                "boundary_type": "mandal_polygon",
                "mandal_name": m_name,
                "village_count": len(polys),
                "area_sqm": area_sqm,
                "area_acres": round(area_sqm * 0.000247105381, 2),
            },
            "geometry": mapping(g_wgs),
        })

    # Measure how many village:null parcels fall cleanly inside the polygonized villages
    v_tree = STRtree([rec[0] for rec in village_poly_records])
    resolved_null = 0
    for pt in null_village_parcels:
        hits = v_tree.query(pt)
        if any(village_poly_records[h][0].contains(pt) for h in hits):
            resolved_null += 1

    village_union_utm = clean_geom(unary_union([rec[0] for rec in village_poly_records]))
    meta = {
        "source": "VMR Master Plan 2041_Part1_English.pdf + legend_styles.json + parcels.geojson",
        "line_counts": line_counts,
        "village_polygons": len(village_poly_records),
        "mandal_polygons": len(by_mandal),
        "null_village_parcels_total": len(null_village_parcels),
        "null_village_parcels_resolvable": resolved_null,
    }
    return features, meta, village_union_utm


def main():
    t0 = time.time()
    with open(LEGEND_PATH, encoding="utf-8") as f:
        legend_entries = json.load(f)["entries"]
    with open(PARCELS_PATH, encoding="utf-8") as f:
        parcels_features = json.load(f)["features"]

    # Load sea_coast_water and Forest/Water polygons to mask false raster hits
    sea_utm = None
    if os.path.exists(WATER_PATH):
        with open(WATER_PATH, encoding="utf-8") as f:
            for feat in json.load(f)["features"]:
                if feat["properties"].get("layer_type") == "sea_coast_water":
                    sea_utm = clean_geom(shapely_transform(TO_UTM, shape(feat["geometry"])))

    forest_water_utm = []
    road_open_parcels = []
    for feat in parcels_features:
        lu = feat["properties"].get("landuse")
        if lu in ("Protected Use Zone - Forest", "Protected Use Zone - Blue (Water)"):
            forest_water_utm.append(clean_geom(shapely_transform(TO_UTM, shape(feat["geometry"]))))
        elif lu == "Road / Open space (unparcelled)":
            road_open_parcels.append(feat)

    doc = fitz.open(PDF_PATH)
    page = doc[0]
    drawings = page.get_drawings()

    with rasterio.open(RASTER_PATH) as src:
        sx = src.width / 8208.0
        sy = src.height / 4680.0
        full_aff = src.transform
        factor = 2
        H, W = src.height // factor, src.width // factor
        ov_sx, ov_sy = W / 8208.0, H / 4680.0
        ov_aff = src.transform * src.transform.scale(src.width / W, src.height / H)

        def pdf_to_utm(x, y, z=None):
            e, n = full_aff * (x * sx, y * sy)
            return (e, n) if z is None else (e, n, z)

        print("[1/4] Extracting Administrative Boundaries & Village/Mandal Polygons...")
        admin_features, admin_meta, village_union_utm = build_admin_boundaries(
            page, drawings, pdf_to_utm, parcels_features, legend_entries
        )
        mb_admin = save_fc(
            os.path.join(OUT_DIR, "admin_boundaries.geojson"),
            "admin_boundaries",
            admin_meta,
            admin_features,
        )
        print(f"      -> admin_boundaries.geojson: {len(admin_features)} features ({mb_admin} MB), meta={admin_meta}")

        # Read 2x decimated raster for map canvas (x < 19160 // 2)
        print("[2/4] Reading 2x decimated p1_georef.tif for Railway & Road extraction...")
        max_ox = 19160 // factor
        img = src.read(out_shape=(3, H, W))[:, :, :max_ox]

    r = img[0].astype(np.int16)
    g = img[1].astype(np.int16)
    b = img[2].astype(np.int16)

    # 2. Extract Existing Railway Line (Chennai-Howrah Main Line)
    print("[3/4] Extracting Railways...")
    rail_raw = (
        (r >= 95) & (r <= 165) & ((np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)) <= 8)
    ).astype(np.uint8)
    # Exclude sheet frame neatline borders (top/bottom/left 25 px at 2x decimation)
    rail_raw[:25, :] = 0
    rail_raw[-25:, :] = 0
    rail_raw[:, :25] = 0
    # 11x11 close fills interior black cross-ties & text without merging adjacent highway casings
    rail_closed = cv2.morphologyEx(rail_raw, cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8))

    def rail_filter(cid, x, y, w, h, area, labels):
        # Must be an elongated track corridor spanning >= 160 px (~800m)
        return area >= 1800 and max(w, h) >= 160

    rail_lines_utm = mask_to_centerlines_utm(
        rail_closed,
        ov_aff,
        min_area_px=1800,
        min_spur_px=30,
        min_len_m=300.0,
        simplify_m=4.0,
        extra_filter=rail_filter,
    )
    # Bridge river/highway overpasses across the continuous track and keep main corridor chains (>= 1.2 km)
    rail_lines_utm = [ls for ls in stitch_dash_lines(rail_lines_utm, gap_m=220.0, simplify_m=4.0) if ls.length >= 1200.0]
    rail_features = []
    for i, ls_utm in enumerate(rail_lines_utm):
        rail_features.append({
            "type": "Feature",
            "properties": {
                "rail_id": f"rail_{i+1}",
                "rail_class": "broad_gauge_main_line",
                "line_name": "Chennai-Howrah / East Coast Main Line",
                "status": "existing",
                "corridor_buffer_m": 30,
                "length_m": round(ls_utm.length, 1),
            },
            "geometry": mapping(shapely_transform(TO_WGS, ls_utm)),
        })
    mb_rail = save_fc(
        os.path.join(OUT_DIR, "railways.geojson"),
        "railways",
        {
            "source": "p1_georef.tif neutral-grey railway corridor + legend_styles.json",
            "note": "No Proposed Railway / Proposed Suburban Railway corridors appear in Part 1 map area.",
            "feature_count": len(rail_features),
            "total_length_km": round(sum(f["properties"]["length_m"] for f in rail_features) / 1000.0, 2),
        },
        rail_features,
    )
    print(f"      -> railways.geojson: {len(rail_features)} features ({mb_rail} MB), total_km={round(sum(f['properties']['length_m'] for f in rail_features)/1000.0, 2)}")

    # 3. Extract Existing Classified Roads + Proposed Master Plan Road Corridors + Widening Buffers
    print("[4/4] Extracting Roads & Widening Buffers...")
    inv_ov = ~ov_aff

    # Rasterize forest/water exclusion mask (so State Highway green [38,115,0] never picks up forest pixels)
    fw_mask = np.zeros((H, max_ox), dtype=np.uint8)
    if forest_water_utm:
        fw_union = clean_geom(unary_union(forest_water_utm))
        fw_px = shapely_transform(lambda x, y, z=None: inv_ov * (x, y), fw_union)
        fw_mask = rasterize([(fw_px, 1)], out_shape=(H, max_ox), dtype=np.uint8)

    # Planned corridor domain: 80m buffered union of 50 villages minus sea
    domain_utm = village_union_utm.buffer(80.0)
    if sea_utm is not None and not sea_utm.is_empty:
        domain_utm = domain_utm.difference(sea_utm)
    domain_px = shapely_transform(lambda x, y, z=None: inv_ov * (x, y), clean_geom(domain_utm))
    domain_mask = rasterize([(domain_px, 1)], out_shape=(H, max_ox), dtype=np.uint8)

    # Color masks calibrated from legend_styles.json & p1_georef.tif
    nh_m = ((np.abs(r - 230) <= 18) & (g <= 18) & (b <= 18)).astype(np.uint8)
    sh_m = ((np.abs(r - 38) <= 15) & (np.abs(g - 115) <= 15) & (b <= 15) & (fw_mask == 0)).astype(np.uint8)
    mdr_m = ((r <= 15) & (np.abs(g - 132) <= 15) & (np.abs(b - 168) <= 15)).astype(np.uint8)
    odr_m = ((np.abs(r - 115) <= 15) & (np.abs(g - 178) <= 15) & (np.abs(b - 255) <= 15)).astype(np.uint8)

    existing_specs = [
        ("national_highway", "National Highway (NH-16)", 80, nh_m, 9, 80, 120.0),
        ("state_highway", "State Highway", 45, sh_m, 9, 80, 120.0),
        ("major_district_road", "Major District Road", 30, mdr_m, 9, 60, 100.0),
        ("other_district_road", "Other District Road", 24, odr_m, 9, 50, 80.0),
    ]

    road_features = []
    existing_lines_by_class = {}
    all_existing_lines_utm = []

    for rclass, rlabel, def_row, raw_m, k_sz, min_px, min_len in existing_specs:
        closed_m = cv2.morphologyEx(raw_m, cv2.MORPH_CLOSE, np.ones((k_sz, k_sz), np.uint8))
        lines_utm = mask_to_centerlines_utm(
            closed_m, ov_aff, min_area_px=min_px, min_spur_px=12, min_len_m=min_len, simplify_m=2.5
        )
        lines_utm = stitch_dash_lines(lines_utm, gap_m=28.0, simplify_m=2.5)
        existing_lines_by_class[rclass] = lines_utm
        all_existing_lines_utm.extend(lines_utm)
        for ls_utm in lines_utm:
            road_features.append({
                "type": "Feature",
                "properties": {
                    "road_class": rclass,
                    "legend_label": rlabel,
                    "status": "existing",
                    "row_width_m": def_row,
                    "source": "p1_georef.tif_calibrated",
                    "length_m": round(ls_utm.length, 1),
                },
                "geometry": mapping(shapely_transform(TO_WGS, ls_utm)),
            })

    # Extract Master Plan white RoW corridors + match PDF width labels (18 M .. 80 M)
    _, _, road_widths_pdf = extract_pdf_text_metadata(page)
    width_pts_utm = [(w_val, Point(pdf_to_utm(x, y))) for w_val, x, y in road_widths_pdf]
    width_pts_px = [(w_val, int(x * ov_sx), int(y * ov_sy)) for w_val, x, y in road_widths_pdf]

    white_m = (r >= 242) & (g >= 242) & (b >= 242)
    corridor_raw = ((white_m | (nh_m == 1) | (sh_m == 1) | (mdr_m == 1) | (odr_m == 1)) & (domain_mask == 1)).astype(np.uint8)
    corridor_closed = cv2.morphologyEx(corridor_raw, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    num_c, labels_c, stats_c, _ = cv2.connectedComponentsWithStats(corridor_closed, connectivity=8)

    # Identify connected components hit by at least one PDF width label
    hit_cids = set()
    for _, px, py in width_pts_px:
        if 0 <= px < max_ox and 0 <= py < H:
            patch = labels_c[max(0, py - 12) : py + 13, max(0, px - 12) : min(max_ox, px + 13)]
            for v in np.unique(patch):
                if v > 0:
                    hit_cids.add(int(v))

    # Also allow large elongated corridor components even if unlabeled
    def corridor_filter(cid, x, y, w, h, area, labels):
        if cid in hit_cids:
            return area >= 120
        if area < 450:
            return False
        sub = (labels[y : y + h, x : x + w] == cid).astype(np.uint8)
        cnts, _ = cv2.findContours(sub, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        perim = sum(cv2.arcLength(c, True) for c in cnts)
        compactness = (perim * perim) / (4.0 * math.pi * area) if area > 0 else 0.0
        return compactness >= 6.5

    corridor_lines_utm = mask_to_centerlines_utm(
        corridor_closed,
        ov_aff,
        min_area_px=120,
        min_spur_px=10,
        min_len_m=45.0,
        simplify_m=2.5,
        extra_filter=corridor_filter,
    )

    # Build spatial indexes for existing roads and PDF width labels
    ex_tree = STRtree(all_existing_lines_utm) if all_existing_lines_utm else None
    w_tree = STRtree([pt for _, pt in width_pts_utm]) if width_pts_utm else None

    widening_by_width = defaultdict(list)
    proposed_count = 0
    existing_row_count = 0

    for ls_utm in corridor_lines_utm:
        # Determine RoW width from nearest PDF label within 220m (default 18m if unlabeled Master Plan spur)
        row_w = None
        if w_tree is not None:
            near_idxs = w_tree.query(ls_utm.buffer(220.0))
            if len(near_idxs) > 0:
                # Distance-weighted / nearest width vote at midpoint & endpoints
                best_i = min(near_idxs, key=lambda idx: ls_utm.distance(width_pts_utm[idx][1]))
                row_w = width_pts_utm[best_i][0]
        if row_w is None:
            row_w = 18

        # Check if this corridor overlaps an already-extracted existing NH/SH/MDR/ODR line
        overlaps_existing = False
        if ex_tree is not None:
            cand_ex = ex_tree.query(ls_utm.buffer(30.0))
            for ei in cand_ex:
                # If most of the corridor segment runs closely parallel to an existing classified road
                ex_buf = all_existing_lines_utm[ei].buffer(32.0)
                if ls_utm.intersection(ex_buf).length >= 0.55 * ls_utm.length:
                    overlaps_existing = True
                    break

        widening_by_width[row_w].append(ls_utm)
        if overlaps_existing:
            existing_row_count += 1
            r_cls = "existing_road_masterplan_row"
            r_stat = "existing_proposed_widening"
        else:
            proposed_count += 1
            r_cls = "proposed_master_plan_road"
            r_stat = "proposed"

        road_features.append({
            "type": "Feature",
            "properties": {
                "road_class": r_cls,
                "legend_label": "Proposed Road Network" if not overlaps_existing else "Proposed for Widening",
                "status": r_stat,
                "row_width_m": row_w,
                "source": "p1_georef.tif_row_corridor_and_pdf_labels",
                "length_m": round(ls_utm.length, 1),
            },
            "geometry": mapping(shapely_transform(TO_WGS, ls_utm)),
        })

    # Include 346 parcel-derived Road / Open space (unparcelled) polygons
    for feat in road_open_parcels:
        p = feat["properties"]
        road_features.append({
            "type": "Feature",
            "properties": {
                "road_class": "unparcelled_road_open_space",
                "legend_label": "Road / Open space (unparcelled)",
                "status": "existing",
                "source": "parcels.geojson",
                "parcel_uid": p.get("parcel_uid"),
                "survey_no": p.get("survey_no"),
                "village": p.get("village"),
                "mandal": p.get("mandal"),
                "area_sqm": p.get("area_sqm"),
                "area_acres": p.get("area_acres"),
            },
            "geometry": feat["geometry"],
        })

    roads_meta = {
        "source": "p1_georef.tif + VMR Master Plan 2041_Part1_English.pdf + legend_styles.json + parcels.geojson",
        "existing_nh_lines": len(existing_lines_by_class["national_highway"]),
        "existing_sh_lines": len(existing_lines_by_class["state_highway"]),
        "existing_mdr_lines": len(existing_lines_by_class["major_district_road"]),
        "existing_odr_lines": len(existing_lines_by_class["other_district_road"]),
        "proposed_master_plan_lines": proposed_count,
        "existing_widening_row_lines": existing_row_count,
        "unparcelled_road_polygons": len(road_open_parcels),
    }
    mb_roads = save_fc(
        os.path.join(OUT_DIR, "roads.geojson"),
        "roads",
        roads_meta,
        road_features,
    )
    print(f"      -> roads.geojson: {len(road_features)} features ({mb_roads} MB), meta={roads_meta}")

    # 4. Build road_widening_buffers.geojson (metric half-RoW polygons + 51 PDF markers)
    widening_features = []
    # Also ensure NH/SH/MDR/ODR have half-RoW corridor coverage even where white casing was thin
    for rclass, _, def_row, _, _, _, _ in existing_specs:
        widening_by_width[def_row].extend(existing_lines_by_class[rclass])

    for row_w, lines_list in sorted(widening_by_width.items(), reverse=True):
        if not lines_list:
            continue
        half_m = row_w / 2.0
        buf_utm = clean_geom(unary_union([ls.buffer(half_m) for ls in lines_list])).simplify(2.0, preserve_topology=True)
        area_sqm = round(buf_utm.area, 1)
        widening_features.append({
            "type": "Feature",
            "properties": {
                "feature_role": "widening_corridor",
                "row_width_m": row_w,
                "half_row_m": half_m,
                "regulation": f"VMRDA Master Plan 2041 - {row_w}M Road RoW / Widening Corridor",
                "area_sqm": area_sqm,
                "area_acres": round(area_sqm * 0.000247105381, 2),
            },
            "geometry": mapping(shapely_transform(TO_WGS, buf_utm)),
        })

    # Add the 51 calibrated PDF 'Proposed for Widening' markers
    widen_style = {
        (tuple(sw["stroke_rgb_norm"]), sw["width_pt"])
        for sw in legend_entries.get("Proposed for Widening", {}).get("swatches", [])
        if sw.get("stroke_rgb_norm")
    }
    marker_count = 0
    for d in drawings:
        r_bb = d["rect"]
        key = (rgb_norm(d), round(float(d.get("width") or 0.0), 2))
        if r_bb.x1 >= 6900 or r_bb.y1 <= 1300 or key not in widen_style:
            continue
        cx_pt, cy_pt = (r_bb.x0 + r_bb.x1) / 2.0, (r_bb.y0 + r_bb.y1) / 2.0
        pt_utm = Point(pdf_to_utm(cx_pt, cy_pt))
        nearest_w = None
        if w_tree is not None:
            ni = w_tree.nearest(pt_utm)
            if pt_utm.distance(width_pts_utm[ni][1]) <= 350.0:
                nearest_w = width_pts_utm[ni][0]
        widening_features.append({
            "type": "Feature",
            "properties": {
                "feature_role": "proposed_for_widening_marker",
                "legend_label": "Proposed for Widening",
                "nearest_row_width_m": nearest_w,
                "stroke_rgb_255": [round(v * 255) for v in key[0]],
                "width_pt": key[1],
            },
            "geometry": mapping(shapely_transform(TO_WGS, pt_utm)),
        })
        marker_count += 1

    mb_widen = save_fc(
        os.path.join(OUT_DIR, "road_widening_buffers.geojson"),
        "road_widening_buffers",
        {
            "source": "Metric EPSG:32644 half-RoW buffers + PDF Proposed for Widening markers",
            "row_width_tiers_m": sorted(widening_by_width.keys()),
            "widening_corridor_features": len(widening_by_width),
            "widening_point_markers": marker_count,
        },
        widening_features,
    )
    print(f"      -> road_widening_buffers.geojson: {len(widening_features)} features ({mb_widen} MB)")
    print(f"Option B extraction completed in {time.time() - t0:.2f}s")


if __name__ == "__main__":
    main()
