"""
Automated Test & Benchmark Suite for VMRDA Master Plan 2041 (Part 1)
Direct PMTiles / Vector Tile Serving & STRtree Spatial API Verification.
"""

import sys
import time
import json
import urllib.request
import mapbox_vector_tile
from pmtiles.reader import Reader as PMTilesReader, MemorySource

BASE_URL = "http://127.0.0.1:8000"
# Tile 14/11954/7386 covers Nakkapalle / Kagitha in Part 1 (~17.42 N, 82.68 E)
PART1_TILE = "14/11954/7386"


def test_tilejson_endpoint():
    print("[TEST 1] TileJSON 3.0.0 Specification Endpoint (Part 1)...")
    url = f"{BASE_URL}/api/v1/tiles/tilejson.json"
    with urllib.request.urlopen(urllib.request.Request(url)) as resp:
        assert resp.status == 200, f"Expected 200, got {resp.status}"
        data = json.loads(resp.read().decode("utf-8"))

        assert data.get("tilejson") == "3.0.0", "Invalid TileJSON version"
        assert "tiles" in data and len(data["tiles"]) > 0, "Missing tile URL templates"
        assert data.get("minzoom") == 10, "Invalid minzoom"
        assert data.get("maxzoom") == 17, "Invalid maxzoom"

        layer_ids = [l["id"] for l in data.get("vector_layers", [])]
        for req_layer in (
            "cadastral_parcels",
            "vmrda_zoning",
            "water_buffers",
            "restricted_zones",
            "roads",
            "road_widening_buffers",
            "railways",
            "admin_boundaries",
        ):
            assert req_layer in layer_ids, f"Missing {req_layer} layer in TileJSON"

        print(f"  --> PASSED: TileJSON 3.0.0 valid with all {len(layer_ids)} Part 1 layers: {layer_ids}")


def test_tile_stats_endpoint():
    print("[TEST 2] Vector Tile Engine Diagnostics & Statistics (Part 1)...")
    url = f"{BASE_URL}/api/v1/tiles/stats"
    with urllib.request.urlopen(url) as resp:
        assert resp.status == 200
        stats = json.loads(resp.read().decode("utf-8"))
        assert stats["status"] == "healthy"
        assert stats["indexed_parcels"] == 14367, f"Expected 14367 Part 1 parcels, got {stats['indexed_parcels']}"
        assert stats["spatial_grid_cells"] > 200, f"Expected >200 grid cells, got {stats['spatial_grid_cells']}"
        assert stats["pmtiles_archive"]["exists"] is True, "PMTiles archive missing"
        print(
            f"  --> PASSED: Indexed {stats['indexed_parcels']} Part 1 parcels in {stats['spatial_grid_cells']} bins. "
            f"PMTiles size: {stats['pmtiles_archive']['size_mb']} MB"
        )


def test_dynamic_mvt_serving_and_decoding():
    print(f"[TEST 3] Dynamic MVT Serving & Protobuf Decoding (Part 1 Tile {PART1_TILE})...")
    url = f"{BASE_URL}/api/v1/tiles/all/{PART1_TILE}.pbf"
    t0 = time.time()
    with urllib.request.urlopen(url) as resp:
        dur = (time.time() - t0) * 1000
        assert resp.status == 200
        assert "application/vnd.mapbox-vector-tile" in resp.headers.get("Content-Type", "")
        raw_pbf = resp.read()
        assert len(raw_pbf) > 5000, f"Tile too small: {len(raw_pbf)} bytes"

        decoded = mapbox_vector_tile.decode(raw_pbf)
        for req_layer in ("cadastral_parcels", "vmrda_zoning", "water_buffers", "roads", "admin_boundaries"):
            assert req_layer in decoded, f"{req_layer} missing from decoded Part 1 MVT"

        parcels = decoded["cadastral_parcels"]["features"]
        assert len(parcels) > 100, f"Expected >100 Part 1 parcels in {PART1_TILE}, got {len(parcels)}"

        sample = parcels[0]["properties"]
        assert "survey_no" in sample
        assert "village_name" in sample
        assert "zone_code" in sample
        print(
            f"  --> PASSED: Decoded {len(parcels)} parcels across {len(decoded)} layers in {dur:.2f} ms. "
            f"Sample Sy No: {sample['survey_no']}, Village: {sample['village_name']}, Zone: {sample['zone_code']}"
        )


def test_pg_tileserv_compatibility():
    print("[TEST 4] pg_tileserv Drop-In Compatibility Endpoints (Part 1)...")
    url1 = f"{BASE_URL}/api/v1/tiles/public.cadastral_parcels/{PART1_TILE}.pbf"
    with urllib.request.urlopen(url1) as resp:
        assert resp.status == 200
        decoded = mapbox_vector_tile.decode(resp.read())
        assert "cadastral_parcels" in decoded
        assert "vmrda_zoning" not in decoded, "Layer isolation failed for cadastral_parcels"

    url2 = f"{BASE_URL}/api/v1/tiles/public.vmrda_zoning_2041/{PART1_TILE}.pbf"
    with urllib.request.urlopen(url2) as resp:
        assert resp.status == 200
        decoded = mapbox_vector_tile.decode(resp.read())
        assert "vmrda_zoning" in decoded

    print("  --> PASSED: Drop-in compatibility confirmed for public.cadastral_parcels and public.vmrda_zoning_2041")


def test_pmtiles_head_and_range_requests():
    print("[TEST 5] Static PMTiles Archive HTTP 206 Byte-Range Access (Part 1)...")
    pmtiles_url = f"{BASE_URL}/api/v1/tiles/pmtiles/vmrda_parcels.pmtiles"

    head_req = urllib.request.Request(pmtiles_url, method="HEAD")
    with urllib.request.urlopen(head_req) as resp:
        assert resp.status == 200
        assert resp.headers.get("Accept-Ranges") == "bytes"
        content_len = int(resp.headers.get("Content-Length", 0))
        assert content_len > 1_000_000, f"Expected >1MB PMTiles file, got {content_len}"

    range_req = urllib.request.Request(pmtiles_url, headers={"Range": "bytes=0-127"})
    t0 = time.time()
    with urllib.request.urlopen(range_req) as resp:
        dur = (time.time() - t0) * 1000
        assert resp.status == 206, f"Expected 206 Partial Content, got {resp.status}"
        assert resp.headers.get("Content-Range") == f"bytes 0-127/{content_len}"
        header_bytes = resp.read()
        assert len(header_bytes) == 128
        assert header_bytes[:7] == b"PMTiles", "Invalid PMTiles magic bytes"

    reader_req = urllib.request.Request(pmtiles_url, headers={"Range": f"bytes=0-{min(content_len-1, 65535)}"})
    with urllib.request.urlopen(reader_req) as resp:
        root_data = resp.read()

    reader = PMTilesReader(MemorySource(root_data))
    hdr = reader.header()
    assert hdr.get("version") == 3, f"Expected PMTiles spec version 3, got {hdr.get('version')}"
    print(
        f"  --> PASSED: HTTP 206 Partial Content verified ({dur:.2f} ms). "
        f"Magic: 'PMTiles', Spec v3, Addressed tiles: {hdr.get('addressed_tiles_count')}"
    )


def test_sub_second_latency_benchmarks():
    print("[TEST 6] Latency Benchmarking (MVT + /api/v1/verify Part 1 STRtree)...")
    url = f"{BASE_URL}/api/v1/tiles/all/{PART1_TILE}.pbf"

    latencies = []
    for _ in range(10):
        t0 = time.perf_counter()
        with urllib.request.urlopen(url) as resp:
            resp.read()
        latencies.append((time.perf_counter() - t0) * 1000)

    min_lat = min(latencies)
    avg_lat = sum(latencies) / len(latencies)
    p95_lat = sorted(latencies)[int(len(latencies) * 0.95)]
    print(f"  --> 10 Consecutive Tile Requests: Min={min_lat:.2f} ms, Avg={avg_lat:.2f} ms, P95={p95_lat:.2f} ms")
    assert avg_lat < 50.0, f"Average tile latency too high: {avg_lat:.2f} ms"

    # Benchmark /api/v1/verify (warm cache)
    verify_url = f"{BASE_URL}/api/v1/verify"
    payload = json.dumps({
        "district": "Anakapalli",
        "mandal": "Nakkapalle",
        "village_name": "Kagitha",
        "survey_number": "69",
        "purpose": "Residential Development",
    }).encode("utf-8")
    # Warm-up call (first call exercises MeeBhoomi cache population)
    req = urllib.request.Request(verify_url, data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as resp:
        assert resp.status == 200
        v_res = json.loads(resp.read().decode("utf-8"))
        assert v_res["zoning"]["zone_code"] == "R-1"
        assert v_res["parcel_geometry"] is not None

    t_v = time.perf_counter()
    with urllib.request.urlopen(urllib.request.Request(verify_url, data=payload, headers={"Content-Type": "application/json"})) as resp:
        assert resp.status == 200
        resp.read()
    v_ms = (time.perf_counter() - t_v) * 1000
    print(f"  --> /api/v1/verify warm STRtree latency: {v_ms:.2f} ms (Target < 1000 ms)")
    assert v_ms < 1000.0, f"/api/v1/verify exceeded sub-second target: {v_ms:.2f} ms"
    print("  --> PASSED: Sub-second vector tile & spatial verify benchmark fulfilled!")


if __name__ == "__main__":
    print("=" * 70)
    print("  VMRDA 2041 (PART 1) VECTOR TILE & SPATIAL API TEST SUITE")
    print("=" * 70)
    try:
        test_tilejson_endpoint()
        test_tile_stats_endpoint()
        test_dynamic_mvt_serving_and_decoding()
        test_pg_tileserv_compatibility()
        test_pmtiles_head_and_range_requests()
        test_sub_second_latency_benchmarks()
        print("=" * 70)
        print("  ALL 6/6 VECTOR TILE & PMTILES TESTS PASSED SUCCESSFULLY!")
        print("=" * 70)
        sys.exit(0)
    except AssertionError as e:
        print(f"\n[FAIL] Assertion error: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] Unexpected test exception: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(2)
