"""
Polish VMRDA 2041 Parcels (P1 - P6):
  1. Overlap Deduplication: Remove border-strip duplicate parcels across P2-P6
     whose centroids fall inside an earlier sheet's map body (using mosaic_georef.json).
  2. Survey Number OCR (RapidOCR) on P2, P3, P5 full-res georeferenced TIFFs:
     Populates real survey_no (id_source='ocr', ocr_conf) for parcels missing PDF text.
"""

import argparse
import json
import os
import re
import time
import numpy as np
import rasterio
from pyproj import Transformer
from rapidocr_onnxruntime import RapidOCR
from shapely.geometry import Point, shape
from shapely.strtree import STRtree

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHEETS_DIR = os.path.join(ROOT_DIR, "Output", "vmrda_sheets")
MOSAIC_JSON = os.path.join(
    ROOT_DIR, "output-20261215T174913Z-1-001", "output", "mosaic_georef.json"
)

_TO_UTM = Transformer.from_crs("EPSG:4326", "EPSG:32644", always_xy=True)
_TO_WGS = Transformer.from_crs("EPSG:32644", "EPSG:4326", always_xy=True)

SURVEY_RE = re.compile(r"^\d{1,4}(?:/[0-9A-Za-z]{1,4})?$")


def deduplicate_sheet_overlaps(sheet_num: int, mosaic_cfg: dict) -> tuple[list, int, int]:
    """Load p{sheet_num}/parcels.geojson and drop parcels whose centroids lie inside any earlier sheet j < sheet_num."""
    p_path = os.path.join(SHEETS_DIR, f"p{sheet_num}", "parcels.geojson")
    with open(p_path, "r", encoding="utf-8") as f:
        gj = json.load(f)
    feats = gj.get("features", [])
    if sheet_num == 1:
        return feats, len(feats), 0

    mt = mosaic_cfg["mosaic_transform"]
    a, b, tx, ty = float(mt["a"]), float(mt["b"]), float(mt["tx"]), float(mt["ty"])
    det = a * a + b * b
    offsets = {int(k): v for k, v in mosaic_cfg["sheet_offsets_px"].items()}

    earlier_boxes = []
    for j in range(1, sheet_num):
        ox, oy = offsets[j]
        earlier_boxes.append((ox, ox + 19160.0, oy, oy + 13000.0))

    kept = []
    dropped = 0
    for feat in feats:
        g = shape(feat["geometry"])
        c = g.centroid
        e, n = _TO_UTM.transform(c.x, c.y)
        de, dn = e - tx, n - ty
        mx = (a * de + b * dn) / det
        my = (b * de - a * dn) / det

        in_earlier = False
        for x0, x1, y0, y1 in earlier_boxes:
            if x0 <= mx <= x1 and y0 <= my <= y1:
                in_earlier = True
                break
        if in_earlier:
            dropped += 1
        else:
            kept.append(feat)

    return kept, len(kept), dropped


def run_ocr_for_sheet(sheet_num: int, features: list) -> int:
    """Run RapidOCR over 1600x1600 map-body tiles of p{sheet_num}_georef.tif and assign survey_no to parcels."""
    tif_path = os.path.join(SHEETS_DIR, f"p{sheet_num}", f"p{sheet_num}_georef.tif")
    if not os.path.exists(tif_path) or not features:
        return 0

    ocr = RapidOCR()
    pts_wgs = []
    hits = []

    tile_sz = 1400
    stride = 1320
    map_w, map_h = 19160, 13000

    with rasterio.open(tif_path) as src:
        tr = src.transform
        # Pre-filter non-empty map tiles
        coords = []
        for y0 in range(0, map_h, stride):
            h = min(tile_sz, map_h - y0)
            for x0 in range(0, map_w, stride):
                w = min(tile_sz, map_w - x0)
                coords.append((x0, y0, w, h))

        scanned = 0
        for idx_t, (x0, y0, w, h) in enumerate(coords, 1):
            win = rasterio.windows.Window(x0, y0, w, h)
            arr = src.read(window=win)
            rgb = np.transpose(arr, (1, 2, 0))
            r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
            # Must have both developable/agri land (light green/yellow/orange) AND dark text pixels
            has_land = np.mean(((r > 165) & (g > 150) & (b < 225)))
            has_dark = np.mean((r < 90) & (g < 90) & (b < 90))
            if has_land < 0.08 or has_dark < 0.003:
                continue

            scanned += 1
            res, _ = ocr(rgb, use_det=True, use_cls=False, use_rec=True)
            if scanned % 10 == 0:
                print(f"    p{sheet_num} OCR progress: {scanned} active tiles (grid {idx_t}/{len(coords)}), {len(pts_wgs)} survey hits", flush=True)
            if not res:
                continue
            for box, txt, conf in res:
                s = str(txt).strip()
                conf_val = float(conf)
                if conf_val < 0.55 or not SURVEY_RE.match(s):
                    continue
                # Ignore 1-digit noise or huge numbers > 2500 unless slash
                if "/" not in s and (not s.isdigit() or int(s) < 1 or int(s) > 2500):
                    continue
                cx = x0 + sum(pt[0] for pt in box) / 4.0
                cy = y0 + sum(pt[1] for pt in box) / 4.0
                e, n = tr * (cx, cy)
                lon, lat = _TO_WGS.transform(e, n)
                pts_wgs.append(Point(lon, lat))
                hits.append((s, int(round(conf_val * 100))))

    if not pts_wgs:
        return 0

    pt_tree = STRtree(pts_wgs)
    matched = 0
    for feat in features:
        props = feat["properties"]
        if props.get("parcel_type") == "road_or_open":
            continue
        g = shape(feat["geometry"])
        cands = pt_tree.query(g, predicate="intersects")
        if len(cands) > 0:
            # Pick highest-confidence OCR hit inside parcel
            best_i = max(cands, key=lambda idx: hits[int(idx)][1])
            snum, conf_pct = hits[int(best_i)]
            props["survey_no"] = snum
            props["id_source"] = "ocr"
            props["ocr_conf"] = conf_pct
            props["parcel_uid"] = f"VMR-P{sheet_num}-{snum}-{props['parcel_uid'].split('-')[-1]}"
            matched += 1

    return matched


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sheets", nargs="+", type=int, default=[2, 3, 4, 5, 6])
    parser.add_argument("--ocr-sheets", nargs="*", type=int, default=[2, 3, 5])
    args = parser.parse_args()

    with open(MOSAIC_JSON, "r", encoding="utf-8") as f:
        mosaic_cfg = json.load(f)

    t0 = time.time()
    for i in args.sheets:
        ts = time.time()
        print(f"[P{i}] Deduplicating overlaps...", flush=True)
        feats, kept, dropped = deduplicate_sheet_overlaps(i, mosaic_cfg)
        print(f"  p{i} overlap dedup: kept={kept}, dropped={dropped}", flush=True)

        ocr_matched = 0
        if i in args.ocr_sheets:
            print(f"  p{i} running RapidOCR for survey numbers...", flush=True)
            ocr_matched = run_ocr_for_sheet(i, feats)
            print(f"  p{i} OCR assigned survey_no to {ocr_matched} parcels", flush=True)

        p_path = os.path.join(SHEETS_DIR, f"p{i}", "parcels.geojson")
        with open(p_path, "w", encoding="utf-8") as f:
            json.dump({"type": "FeatureCollection", "name": f"p{i}_parcels", "features": feats}, f)
        mb = round(os.path.getsize(p_path) / (1024 * 1024), 2)
        print(f"  p{i} saved ({mb} MB) in {time.time() - ts:.1f}s", flush=True)

    print(f"\nPolish completed in {time.time() - t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
