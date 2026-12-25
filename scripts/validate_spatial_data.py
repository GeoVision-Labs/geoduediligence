import json
from pathlib import Path
from collections import Counter

from pyproj import CRS

DATA_DIR = Path("Output/newp1parcels")
TARGET_CRS = CRS.from_epsg(4326)

files = [
    "admin_boundaries.geojson",
    "parcels.geojson",
    "railways.geojson",
    "restricted_zones.geojson",
    "road_widening_buffers.geojson",
    "roads.geojson",
    "vmrda_zoning.geojson",
    "water_and_buffers.geojson",
]


def extract_coordinates(coords):
    if isinstance(coords, (list, tuple)):
        if len(coords) >= 2 and all(isinstance(v, (int, float)) for v in coords[:2]):
            yield coords[0], coords[1]
        else:
            for item in coords:
                yield from extract_coordinates(item)


print("TARGET CRS:", TARGET_CRS.to_string())

for filename in files:
    path = DATA_DIR / filename

    print(f"\n{'=' * 55}")
    print("DATASET:", filename)

    if not path.exists():
        print("ERROR: File missing")
        continue

    with path.open(encoding="utf-8") as f:
        data = json.load(f)

    features = data.get("features", [])
    geometries = Counter()
    xs, ys = [], []

    for feature in features:
        geometry = feature.get("geometry")
        if not geometry:
            continue

        geometries[geometry["type"]] += 1

        for x, y in extract_coordinates(geometry["coordinates"]):
            xs.append(x)
            ys.append(y)

    print("Features:", len(features))
    print("Geometry types:", dict(geometries))
    print("Valid coordinates:", len(xs))

    if xs:
        print("X range:", min(xs), max(xs))
        print("Y range:", min(ys), max(ys))

        valid = all(-180 <= x <= 180 for x in xs) and all(-90 <= y <= 90 for y in ys)
        print("Geographic coordinate range:", valid)

    print("Declared CRS:", data.get("crs", "Not declared"))
