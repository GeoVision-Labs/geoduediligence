"""
Georeference p1.tif losslessly (Approach 1: Header-Only Rotated GeoTransform)
using the calibrated EPSG:32644 similarity transform from georeference_gcps.json
so that p1_georef.tif aligns pixel-for-pixel with Output/newp1parcels/parcels.geojson.
"""

import json
import os
import time
import numpy as np
import rasterio
from rasterio.transform import Affine
from rasterio.enums import Resampling
from pyproj import Transformer

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INPUT_RASTER = os.path.join(ROOT_DIR, "p1.tif")
GCP_JSON = os.path.join(ROOT_DIR, "Output", "newp1parcels", "georeference_gcps.json")
PARCELS_GEOJSON = os.path.join(ROOT_DIR, "Output", "newp1parcels", "parcels.geojson")
OUTPUT_RASTER = os.path.join(ROOT_DIR, "Output", "newp1parcels", "p1_georef.tif")


def georeference_p1_lossless(
    input_tif: str = INPUT_RASTER,
    gcp_json_path: str = GCP_JSON,
    output_tif: str = OUTPUT_RASTER,
) -> dict:
    """Attach rotated EPSG:32644 GeoTransform to p1.tif without resampling pixels."""
    t0 = time.time()

    with open(gcp_json_path, "r", encoding="utf-8") as f:
        gcp_data = json.load(f)

    crs_code = gcp_data["crs"]
    t_cfg = gcp_data["t"]
    a = float(t_cfg["a"])
    b = float(t_cfg["b"])
    tx = float(t_cfg["tx"])
    ty = float(t_cfg["ty"])

    # E = a*px + b*py + tx,  N = b*px - a*py + ty
    transform = Affine(a, b, tx, b, -a, ty)

    os.makedirs(os.path.dirname(output_tif), exist_ok=True)

    with rasterio.open(input_tif) as src:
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

        # Copy strip-by-strip in memory-safe chunks (no pixel alteration)
        chunk_rows = 1024
        with rasterio.open(output_tif, "w", **profile) as dst:
            for row_start in range(0, src.height, chunk_rows):
                rows = min(chunk_rows, src.height - row_start)
                win = rasterio.windows.Window(0, row_start, src.width, rows)
                data = src.read(window=win)
                dst.write(data, window=win)

            # Build internal pyramid overviews for fast GIS pan/zoom
            dst.build_overviews([2, 4, 8, 16], Resampling.nearest)
            dst.update_tags(
                ns="rio_overview",
                resampling="nearest",
                georef_source="georeference_gcps.json",
                alignment_target="parcels.geojson",
            )

    elapsed = time.time() - t0
    return {
        "output_tif": output_tif,
        "crs": crs_code,
        "transform": transform,
        "size_mb": round(os.path.getsize(output_tif) / (1024 * 1024), 2),
        "elapsed_s": round(elapsed, 2),
    }


def verify_alignment(
    output_tif: str = OUTPUT_RASTER,
    input_tif: str = INPUT_RASTER,
    parcels_geojson: str = PARCELS_GEOJSON,
) -> None:
    """Verify CRS, lossless pixels vs p1.tif, and sub-pixel match with parcels.geojson."""
    with rasterio.open(output_tif) as georef, rasterio.open(input_tif) as raw:
        assert str(georef.crs) == "EPSG:32644", f"Unexpected CRS: {georef.crs}"
        assert (georef.width, georef.height, georef.count) == (raw.width, raw.height, raw.count)

        # Verify sampled windows are byte-for-byte identical to raw p1.tif
        for rx, ry in [(0, 0), (11000, 3500), (18000, 9000)]:
            win = rasterio.windows.Window(rx, ry, 512, 512)
            assert np.array_equal(georef.read(window=win), raw.read(window=win)), "Pixel mismatch!"

        inv_transform = ~georef.transform
        to_utm = Transformer.from_crs("EPSG:4326", georef.crs, always_xy=True)

        with open(parcels_geojson, "r", encoding="utf-8") as f:
            gj = json.load(f)

        max_frac_err = 0.0
        out_of_bounds = 0
        total_vertices = 0

        for feat in gj["features"]:
            geom = feat["geometry"]
            polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
            for poly in polys:
                for lon, lat in poly[0]:
                    e, n = to_utm.transform(lon, lat)
                    px, py = inv_transform * (e, n)
                    total_vertices += 1
                    if not (0 <= px < georef.width and 0 <= py < georef.height):
                        out_of_bounds += 1
                    frac_err = max(abs(px - round(px)), abs(py - round(py)))
                    if frac_err > max_frac_err:
                        max_frac_err = frac_err

        print(f"Verified CRS: {georef.crs}")
        print(f"Verified Transform:\n{georef.transform}")
        print(f"Overviews: {georef.overviews(1)}")
        print(f"Checked {total_vertices} vertices across {len(gj['features'])} parcels:")
        print(f"  Out-of-bounds vertices: {out_of_bounds}")
        print(f"  Max sub-pixel residual vs integer grid: {max_frac_err:.6f} px")
        assert out_of_bounds == 0, "Some parcel vertices fell outside raster bounds!"
        assert max_frac_err < 1e-3, f"Unexpected registration residual: {max_frac_err}"


if __name__ == "__main__":
    info = georeference_p1_lossless()
    print(f"Created {info['output_tif']} ({info['size_mb']} MB) in {info['elapsed_s']}s")
    verify_alignment()
