"""
Step 3 (Phase 5): Merge all 6 VMRDA Master Plan 2041 sheets (P1 - P6)
from Output/vmrda_sheets/p{1..6}/ into unified regional GeoJSON layers
under data/processed/vmrda_2041/ and generate a regional summary manifest.
"""

import json
import os
import time

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHEETS_DIR = os.path.join(ROOT_DIR, "Output", "vmrda_sheets")
MERGED_DIR = os.path.join(ROOT_DIR, "data", "processed", "vmrda_2041")

LAYER_FILES = [
    ("vmrda_zoning.geojson", "vmrda_zoning_all.geojson", "vmrda_zoning_2041"),
    ("water_and_buffers.geojson", "vmrda_water_buffers_all.geojson", "vmrda_water_buffers_2041"),
    ("restricted_zones.geojson", "vmrda_restricted_all.geojson", "vmrda_restricted_2041"),
    ("roads.geojson", "vmrda_roads_all.geojson", "vmrda_roads_2041"),
    ("road_widening_buffers.geojson", "vmrda_road_buffers_all.geojson", "vmrda_road_buffers_2041"),
    ("railways.geojson", "vmrda_railways_all.geojson", "vmrda_railways_2041"),
    ("admin_boundaries.geojson", "vmrda_admin_boundaries_all.geojson", "vmrda_admin_boundaries_2041"),
]


def main():
    t0 = time.time()
    os.makedirs(MERGED_DIR, exist_ok=True)
    manifest = {"sheets": [f"p{i}" for i in range(1, 7)], "layers": {}, "parcels_by_sheet": {}}

    for src_name, dst_name, fc_name in LAYER_FILES:
        merged_features = []
        for i in range(1, 7):
            p = os.path.join(SHEETS_DIR, f"p{i}", src_name)
            if not os.path.exists(p):
                continue
            with open(p, "r", encoding="utf-8") as f:
                gj = json.load(f)
            feats = gj.get("features", [])
            for feat in feats:
                feat.setdefault("properties", {})["sheet"] = f"p{i}"
            merged_features.extend(feats)

        dst_path = os.path.join(MERGED_DIR, dst_name)
        with open(dst_path, "w", encoding="utf-8") as f:
            json.dump({"type": "FeatureCollection", "name": fc_name, "features": merged_features}, f)
        mb = round(os.path.getsize(dst_path) / (1024 * 1024), 2)
        manifest["layers"][dst_name] = {"features": len(merged_features), "size_mb": mb}
        print(f"  Merged {dst_name}: {len(merged_features)} features ({mb} MB)", flush=True)

    # Index parcel sheet files without duplicating 528 MB into a single monolithic JSON
    total_parcels = 0
    for i in range(1, 7):
        pp = os.path.join(SHEETS_DIR, f"p{i}", "parcels.geojson")
        if os.path.exists(pp):
            with open(pp, "r", encoding="utf-8") as f:
                cnt = len(json.load(f).get("features", []))
            total_parcels += cnt
            manifest["parcels_by_sheet"][f"p{i}"] = {
                "path": os.path.relpath(pp, ROOT_DIR).replace("\\", "/"),
                "count": cnt,
                "size_mb": round(os.path.getsize(pp) / (1024 * 1024), 2),
            }
    manifest["total_parcels"] = total_parcels

    manifest_path = os.path.join(MERGED_DIR, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    print(f"\nRegional merge complete in {time.time() - t0:.1f}s. Total parcels indexed: {total_parcels}")


if __name__ == "__main__":
    main()
