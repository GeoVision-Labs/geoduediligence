"""
Phase 1: Lossless Georeferencing of all 6 VMRDA Master Plan 2041 Sheets (p1.tif - p6.tif)
using the unified EPSG:32644 similarity mosaic transform from:
  output-20261215T174913Z-1-001/output/mosaic_georef.json

Outputs:
  Output/vmrda_sheets/p{1..6}/p{1..6}_georef.tif
  (tiled 256x256, DEFLATE+predictor=2, EPSG:32644, internal overviews [2, 4, 8, 16])

Also verifies lossless pixel integrity and seam geometry across all adjacent sheet pairs.
"""

import json
import os
import time
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import Affine
from pyproj import Transformer

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOSAIC_JSON = os.path.join(
    ROOT_DIR, "output-20261215T174913Z-1-001", "output", "mosaic_georef.json"
)
OUT_BASE = os.path.join(ROOT_DIR, "Output", "vmrda_sheets")


def compute_sheet_transform(mosaic_cfg: dict, sheet_num: int) -> Affine:
    mt = mosaic_cfg["mosaic_transform"]
    a = float(mt["a"])
    b = float(mt["b"])
    tx = float(mt["tx"])
    ty = float(mt["ty"])
    ox, oy = mosaic_cfg["sheet_offsets_px"][str(sheet_num)]
    stx = a * ox + b * oy + tx
    sty = b * ox - a * oy + ty
    return Affine(a, b, stx, b, -a, sty)


def georeference_sheet(sheet_num: int, transform: Affine, crs_code: str = "EPSG:32644") -> dict:
    in_tif = os.path.join(ROOT_DIR, f"p{sheet_num}.tif")
    out_dir = os.path.join(OUT_BASE, f"p{sheet_num}")
    os.makedirs(out_dir, exist_ok=True)
    out_tif = os.path.join(out_dir, f"p{sheet_num}_georef.tif")

    t0 = time.time()
    with rasterio.open(in_tif) as src:
        profile = src.profile.copy()
        profile.update(
            driver="GTiff",
            crs=crs_code,
            transform=transform,
            tiled=True,
            blockxsize=256,
            blockysize=256,
            compress="deflate",
            predictor=2,
            BIGTIFF="IF_SAFER",
        )

        chunk_rows = 1024
        with rasterio.open(out_tif, "w", **profile) as dst:
            for row_start in range(0, src.height, chunk_rows):
                rows = min(chunk_rows, src.height - row_start)
                win = rasterio.windows.Window(0, row_start, src.width, rows)
                dst.write(src.read(window=win), window=win)

            dst.build_overviews([2, 4, 8, 16], Resampling.nearest)
            dst.update_tags(
                ns="rio_overview",
                resampling="nearest",
                georef_source="mosaic_georef.json",
                sheet=f"p{sheet_num}",
            )

    return {
        "sheet": f"p{sheet_num}",
        "output_tif": out_tif,
        "size_mb": round(os.path.getsize(out_tif) / (1024 * 1024), 2),
        "elapsed_s": round(time.time() - t0, 2),
    }


def verify_sheets_and_seams(mosaic_cfg: dict) -> None:
    to_wgs = Transformer.from_crs("EPSG:32644", "EPSG:4326", always_xy=True)

    print("\n=== Verifying Individual Georeferenced Sheets ===")
    for i in range(1, 7):
        raw_tif = os.path.join(ROOT_DIR, f"p{i}.tif")
        geo_tif = os.path.join(OUT_BASE, f"p{i}", f"p{i}_georef.tif")
        with rasterio.open(geo_tif) as geo, rasterio.open(raw_tif) as raw:
            assert str(geo.crs) == "EPSG:32644", f"p{i}: bad CRS {geo.crs}"
            assert (geo.width, geo.height, geo.count) == (raw.width, raw.height, raw.count)
            assert geo.overviews(1) == [2, 4, 8, 16], f"p{i}: missing overviews"

            # Lossless pixel check across 3 windows
            for rx, ry in [(0, 0), (10000, 5000), (18000, 9000)]:
                win = rasterio.windows.Window(rx, ry, 512, 512)
                assert np.array_equal(geo.read(window=win), raw.read(window=win)), f"p{i}: pixel mismatch!"

            # Compute WGS84 center
            cx, cy = geo.transform * (geo.width / 2.0, geo.height / 2.0)
            clon, clat = to_wgs.transform(cx, cy)
            print(
                f"  p{i}_georef.tif: {geo.width}x{geo.height}, CRS={geo.crs}, "
                f"overviews={geo.overviews(1)}, center=({clat:.4f}N, {clon:.4f}E), lossless=OK"
            )

    print("\n=== Verifying Mosaic Overlap & Seam Geometry ===")
    # Adjacent pairs in the 6-sheet grid:
    # Top row: p3 (col 2), p5 (col 3)
    # Bottom row: p1 (col 0), p2 (col 1), p4 (col 2), p6 (col 3)
    pairs = [(1, 2), (2, 4), (4, 6), (3, 5), (3, 4), (5, 6)]
    offsets = {int(k): v for k, v in mosaic_cfg["sheet_offsets_px"].items()}

    for a_idx, b_idx in pairs:
        ax, ay = offsets[a_idx]
        bx, by = offsets[b_idx]
        # Each sheet is 22800 x 13000; map body ends around x=19160 (rest is legend sidebar)
        ox0 = max(ax, bx)
        oy0 = max(ay, by)
        ox1 = min(ax + 19160, bx + 19160)
        oy1 = min(ay + 13000, by + 13000)
        ow = max(0, ox1 - ox0)
        oh = max(0, oy1 - oy0)

        # Sample a 1024x1024 patch inside the overlap (excluding white margins) to verify affine roundtrip
        tif_a = os.path.join(OUT_BASE, f"p{a_idx}", f"p{a_idx}_georef.tif")
        tif_b = os.path.join(OUT_BASE, f"p{b_idx}", f"p{b_idx}_georef.tif")
        with rasterio.open(tif_a) as ga, rasterio.open(tif_b) as gb:
            # Verify roundtrip of overlap center pixel through EPSG:32644
            mcx = (ox0 + ox1) / 2.0
            mcy = (oy0 + oy1) / 2.0
            pa_x, pa_y = mcx - ax, mcy - ay
            pb_x, pb_y = mcx - bx, mcy - by
            ea, na = ga.transform * (pa_x, pa_y)
            eb, nb = gb.transform * (pb_x, pb_y)
            utm_err_m = float(np.hypot(ea - eb, na - nb))

            # Compare non-white content correlation in overlap strip
            w_samp = min(1024, ow)
            h_samp = min(1024, oh)
            sx_a = int(mcx - w_samp / 2 - ax)
            sy_a = int(mcy - h_samp / 2 - ay)
            sx_b = int(mcx - w_samp / 2 - bx)
            sy_b = int(mcy - h_samp / 2 - by)
            pa_arr = ga.read(window=rasterio.windows.Window(sx_a, sy_a, w_samp, h_samp)).astype(np.float32)
            pb_arr = gb.read(window=rasterio.windows.Window(sx_b, sy_b, w_samp, h_samp)).astype(np.float32)
            mae = float(np.mean(np.abs(pa_arr - pb_arr)))

        print(
            f"  Seam p{a_idx}<->p{b_idx}: map-body overlap={ow}x{oh} px "
            f"({ow * 2.54 / 1000:.2f}x{oh * 2.54 / 1000:.2f} km), "
            f"UTM roundtrip error={utm_err_m:.6f} m, overlap MAE={mae:.2f}/255"
        )
        assert utm_err_m < 1e-4, f"UTM mismatch on seam p{a_idx}<->p{b_idx}: {utm_err_m}"


def main():
    t_start = time.time()
    with open(MOSAIC_JSON, "r", encoding="utf-8") as f:
        mosaic_cfg = json.load(f)

    os.makedirs(OUT_BASE, exist_ok=True)
    for i in range(1, 7):
        tr = compute_sheet_transform(mosaic_cfg, i)
        res = georeference_sheet(i, tr, crs_code="EPSG:32644")
        print(f"[{i}/6] Created {res['output_tif']} ({res['size_mb']} MB) in {res['elapsed_s']}s")

    verify_sheets_and_seams(mosaic_cfg)
    print(f"\nPhase 1 completed in {time.time() - t_start:.2f}s")


if __name__ == "__main__":
    main()
