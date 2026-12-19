import os
import math
import gzip
import logging
from typing import Dict, Any, List, Optional, Tuple
from shapely.geometry import box
import mercantile
import mapbox_vector_tile

from .geo_layers import get_geo_store

try:
    from pmtiles.writer import Writer as PMTilesWriter
    from pmtiles.tile import TileType, Compression, zxy_to_tileid
    PMTILES_AVAILABLE = True
except ImportError:
    PMTILES_AVAILABLE = False

logger = logging.getLogger(__name__)


class VectorTileService:
    """
    Sub-second Cadastral Vector Tile & PMTiles engine for VMRDA Master Plan 2041 — Part 1
    (Payakaraopeta, Nakkapalle & S.Rayavaram Mandals, Anakapalli District).
    Serves Mapbox Vector Tiles (.pbf / .mvt) and PMTiles archives backed exclusively by
    calibrated Part 1 GeoJSON layers in Output/newp1parcels/.
    """

    GRID_CELL_SIZE = 0.01  # ~1.1 km spatial partitioning bin
    VMRDA_BOUNDS = (82.30, 17.15, 84.05, 18.60)  # Full 6-sheet VMRDA extent (WGS84)

    def __init__(self, data_dir: Optional[str] = None):
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
        self.pmtiles_path = os.path.join(base_dir, "data", "processed", "vmrda_parcels.pmtiles")

        # Spatial Grid Index for Cadastral Parcels: (gx, gy) -> List[Dict]
        self.spatial_grid: Dict[Tuple[int, int], List[Dict[str, Any]]] = {}
        self.parcels_list: List[Dict[str, Any]] = []

        # Shared Part 1 STRtree GeoStore
        self.geo_store = get_geo_store() if data_dir is None else get_geo_store()

        # In-Memory LRU Tile Cache: (layer, z, x, y) -> mvt_bytes
        self._tile_cache: Dict[Tuple[str, int, int, int], bytes] = {}
        self._cache_max_size = 4096

        # Load Part 1 cadastral parcels into spatial grid
        self._load_and_index_parcels()

    def _load_and_index_parcels(self):
        """Loads and indexes all 14,367 Part 1 cadastral polygon parcels into spatial bins."""
        for p in self.geo_store.parcels:
            parcel = {
                "survey_no": p["survey_no"],
                "parcel_uid": p["parcel_uid"],
                "village_name": p["village_name"],
                "district": p["district"],
                "mandal": p["mandal"],
                "latitude": p["latitude"],
                "longitude": p["longitude"],
                "extent_acres": p["extent_acres"],
                "zone_code": p["zone_code"],
                "landuse": p["landuse"],
                "section_22a_prohibited": p["section_22a_prohibited"],
                "is_unauthorized": p["is_unauthorized"],
                "has_lp": p["has_lp"],
                "lp_number": p["lp_number"],
                "polygon_wgs": p["polygon_wgs"],
            }
            self.parcels_list.append(parcel)
            gx = math.floor(parcel["longitude"] / self.GRID_CELL_SIZE)
            gy = math.floor(parcel["latitude"] / self.GRID_CELL_SIZE)
            self.spatial_grid.setdefault((gx, gy), []).append(parcel)

        logger.info(
            f"Indexed {len(self.parcels_list)} VMRDA cadastral parcels across {len(self.spatial_grid)} spatial grid bins."
        )

    def get_tile(
        self,
        layer_name: str,
        z: int,
        x: int,
        y: int,
        compress: bool = False
    ) -> bytes:
        """
        Dynamically generates and returns a Mapbox Vector Tile (.pbf / .mvt)
        for Part 1 with zoom-based visibility, geometry clipping, and LRU caching.
        """
        cache_key = (layer_name, z, x, y)
        if cache_key in self._tile_cache:
            data = self._tile_cache[cache_key]
            return gzip.compress(data) if compress else data

        bbox = mercantile.bounds(x, y, z)
        tile_box = box(bbox.west, bbox.south, bbox.east, bbox.north)
        quantize_opts = {"quantize_bounds": (bbox.west, bbox.south, bbox.east, bbox.north)}

        layers_to_encode = []

        # 1. Cadastral Parcels Layer (rendered at z >= 14; also served if explicitly requested at z13+)
        if layer_name in ["all", "cadastral_parcels", "parcels", "public.cadastral_parcels"]:
            if z >= 14 or (layer_name != "all" and z >= 13):
                min_gx = math.floor(bbox.west / self.GRID_CELL_SIZE)
                max_gx = math.floor(bbox.east / self.GRID_CELL_SIZE)
                min_gy = math.floor(bbox.south / self.GRID_CELL_SIZE)
                max_gy = math.floor(bbox.north / self.GRID_CELL_SIZE)

                parcel_features = []
                for gx in range(min_gx, max_gx + 1):
                    for gy in range(min_gy, max_gy + 1):
                        for p in self.spatial_grid.get((gx, gy), []):
                            if bbox.west <= p["longitude"] <= bbox.east and bbox.south <= p["latitude"] <= bbox.north:
                                geom_wkt = p["polygon_wgs"].wkt if z >= 14 else f"POINT ({p['longitude']} {p['latitude']})"
                                parcel_features.append({
                                    "geometry": geom_wkt,
                                    "properties": {
                                        "survey_no": p["survey_no"],
                                        "parcel_uid": p["parcel_uid"],
                                        "village_name": p["village_name"],
                                        "mandal": p["mandal"],
                                        "zone_code": p["zone_code"],
                                        "landuse": p["landuse"],
                                        "extent_acres": p["extent_acres"],
                                        "section_22a": p["section_22a_prohibited"],
                                        "is_unauthorized": p["is_unauthorized"],
                                        "has_lp": p["has_lp"],
                                    }
                                })
                if parcel_features:
                    layers_to_encode.append({"name": "cadastral_parcels", "features": parcel_features})

        # 2. VMRDA 2041 Zoning Layer (z10 - z17)
        if layer_name in ["all", "vmrda_zoning", "vmrda_zoning_2041", "zoning", "public.vmrda_zoning", "public.vmrda_zoning_2041"]:
            if self.geo_store.zoning_layer:
                zoning_matches = self.geo_store.zoning_layer.query_tile(tile_box, z)
                if zoning_matches:
                    layers_to_encode.append({"name": "vmrda_zoning", "features": zoning_matches})

        # 3. Waterbodies, 9m/30m Buffers & CRZ Coastline Layer (z10 - z17)
        if layer_name in ["all", "water_buffers", "water_and_buffers", "water", "public.water_buffers"]:
            if self.geo_store.water_layer:
                buf_matches = self.geo_store.water_layer.query_tile(
                    tile_box,
                    z,
                    props_filter=lambda p, zm: not (zm < 12 and p.get("layer_type") == "water_buffer_9m"),
                )
                if buf_matches:
                    layers_to_encode.append({"name": "water_buffers", "features": buf_matches})

        # 4. Restricted / Protected Zones Layer (z10 - z17)
        if layer_name in ["all", "restricted_zones", "restricted", "public.restricted_zones"]:
            if self.geo_store.restricted_layer:
                res_matches = self.geo_store.restricted_layer.query_tile(tile_box, z)
                if res_matches:
                    layers_to_encode.append({"name": "restricted_zones", "features": res_matches})

        # 5. Roads Network Layer (zoom-filtered arterial vs local proposed roads)
        if layer_name in ["all", "roads", "public.roads"]:
            if self.geo_store.roads_layer:
                def _road_filter(p, zm):
                    rc = p.get("road_class", "")
                    if zm < 13:
                        return rc in ("national_highway", "state_highway", "major_district_road") or (
                            rc in ("proposed_master_plan_road", "existing_road_masterplan_row") and (p.get("row_width_m") or 0) >= 30
                        )
                    if zm < 14 and rc == "unparcelled_road_open_space":
                        return False
                    return True

                road_matches = self.geo_store.roads_layer.query_tile(tile_box, z, props_filter=_road_filter)
                if road_matches:
                    layers_to_encode.append({"name": "roads", "features": road_matches})

        # 6. Road Widening & RoW Corridor Buffers (z12 - z17)
        if layer_name in ["all", "road_widening_buffers", "widening", "public.road_widening_buffers"]:
            if z >= 12 and self.geo_store.widening_layer:
                widen_matches = self.geo_store.widening_layer.query_tile(
                    tile_box,
                    z,
                    props_filter=lambda p, zm: p.get("feature_role") == "widening_corridor" or zm >= 14,
                )
                if widen_matches:
                    layers_to_encode.append({"name": "road_widening_buffers", "features": widen_matches})

        # 7. Railways Layer (z10 - z17)
        if layer_name in ["all", "railways", "public.railways"]:
            if self.geo_store.railways_layer:
                rail_matches = self.geo_store.railways_layer.query_tile(tile_box, z)
                if rail_matches:
                    layers_to_encode.append({"name": "railways", "features": rail_matches})

        # 8. Administrative Boundaries & Village/Mandal Polygons (z10 - z17)
        if layer_name in ["all", "admin_boundaries", "boundaries", "public.admin_boundaries"]:
            if self.geo_store.admin_layer:
                def _admin_filter(p, zm):
                    bt = p.get("boundary_type", "")
                    if zm < 11:
                        return bt in ("vmrda_boundary", "district_boundary", "mandal_polygon")
                    return True

                admin_matches = self.geo_store.admin_layer.query_tile(tile_box, z, props_filter=_admin_filter)
                if admin_matches:
                    layers_to_encode.append({"name": "admin_boundaries", "features": admin_matches})

        if layers_to_encode:
            mvt_bytes = mapbox_vector_tile.encode(layers_to_encode, default_options=quantize_opts)
        else:
            mvt_bytes = b""

        if len(self._tile_cache) >= self._cache_max_size:
            evict_keys = list(self._tile_cache.keys())[:int(self._cache_max_size * 0.2)]
            for k in evict_keys:
                self._tile_cache.pop(k, None)

        self._tile_cache[cache_key] = mvt_bytes
        return gzip.compress(mvt_bytes) if compress else mvt_bytes

    def get_tilejson(self, base_url: str) -> Dict[str, Any]:
        """Returns official TileJSON 3.0.0 specification for VMRDA Master Plan 2041 Part 1."""
        clean_base = base_url.rstrip("/")
        return {
            "tilejson": "3.0.0",
            "name": "VMRDA Master Plan 2041 (Sheets P1-P6) Vector Tiles",
            "description": f"Vector tile service covering {len(self.parcels_list):,} VMRDA cadastral parcels & 7 Master Plan spatial layers across 7,328 km²",
            "version": "2.1.0",
            "attribution": "&copy; VMRDA 2041 Master Plan (P1-P6) & GeoDueDiligence",
            "scheme": "xyz",
            "tiles": [f"{clean_base}/api/v1/tiles/all/{{z}}/{{x}}/{{y}}.pbf"],
            "minzoom": 10,
            "maxzoom": 17,
            "bounds": list(self.VMRDA_BOUNDS),
            "center": [83.20, 17.78, 11],
            "vector_layers": [
                {
                    "id": "cadastral_parcels",
                    "description": "Part 1 cadastral survey parcels with zoning, extent, and restriction status",
                    "minzoom": 14,
                    "maxzoom": 17,
                    "fields": {
                        "survey_no": "String",
                        "parcel_uid": "String",
                        "village_name": "String",
                        "zone_code": "String",
                        "extent_acres": "Number",
                        "section_22a": "Boolean",
                        "is_unauthorized": "Boolean",
                        "has_lp": "Boolean",
                    },
                },
                {
                    "id": "vmrda_zoning",
                    "description": "VMRDA 2041 Part 1 dissolved land use zones",
                    "minzoom": 10,
                    "maxzoom": 17,
                    "fields": {"zone_code": "String", "zone_name": "String", "category": "String"},
                },
                {
                    "id": "water_buffers",
                    "description": "Inland waterbodies, 9m/30m stream buffers, Bay of Bengal coastline, and 200m/500m CRZ setbacks",
                    "minzoom": 10,
                    "maxzoom": 17,
                    "fields": {"layer_type": "String", "buffer_name": "String", "violation_risk": "String", "setback_m": "Number"},
                },
                {
                    "id": "restricted_zones",
                    "description": "Forest, hills, eco-sensitive, water, and 50m industrial green buffers",
                    "minzoom": 10,
                    "maxzoom": 17,
                    "fields": {"restriction_type": "String", "description": "String", "risk_score": "Number"},
                },
                {
                    "id": "roads",
                    "description": "NH, SH, MDR, ODR, and Master Plan 18M-80M proposed roads",
                    "minzoom": 10,
                    "maxzoom": 17,
                    "fields": {"road_class": "String", "status": "String", "row_width_m": "Number"},
                },
                {
                    "id": "road_widening_buffers",
                    "description": "Half-RoW widening reservation corridors (18M-80M) and widening markers",
                    "minzoom": 12,
                    "maxzoom": 17,
                    "fields": {"feature_role": "String", "row_width_m": "Number", "half_row_m": "Number"},
                },
                {
                    "id": "railways",
                    "description": "Chennai-Howrah / East Coast Broad Gauge Railway Line",
                    "minzoom": 10,
                    "maxzoom": 17,
                    "fields": {"rail_class": "String", "line_name": "String", "status": "String"},
                },
                {
                    "id": "admin_boundaries",
                    "description": "VMRDA, District, Mandal, and Village boundaries and polygons",
                    "minzoom": 10,
                    "maxzoom": 17,
                    "fields": {"feature_type": "String", "boundary_type": "String", "village_name": "String", "mandal_name": "String"},
                },
            ],
        }

    def bake_pmtiles_archive(
        self,
        output_file: Optional[str] = None,
        min_zoom: int = 11,
        max_zoom: int = 14
    ) -> str:
        """
        Bakes single-file PMTiles archive covering VMRDA Master Plan 2041 Part 1 extent.
        """
        if not PMTILES_AVAILABLE:
            raise RuntimeError("pmtiles library is not installed")

        target_path = output_file or self.pmtiles_path
        os.makedirs(os.path.dirname(target_path), exist_ok=True)

        west, south, east, north = self.VMRDA_BOUNDS
        logger.info(f"Generating Part 1 PMTiles archive ({target_path}) from zoom {min_zoom} to {max_zoom}...")

        tiles_to_bake = []
        for z in range(min_zoom, max_zoom + 1):
            for t in mercantile.tiles(west, south, east, north, zooms=[z]):
                tiles_to_bake.append((t.z, t.x, t.y))

        logger.info(f"Scanning {len(tiles_to_bake)} Part 1 tiles...")

        with open(target_path, "wb") as f:
            writer = PMTilesWriter(f)
            sorted_tiles = sorted(tiles_to_bake, key=lambda t: zxy_to_tileid(t[0], t[1], t[2]))
            written_count = 0
            for tz, tx, ty in sorted_tiles:
                mvt = self.get_tile("all", tz, tx, ty, compress=False)
                if mvt:
                    tid = zxy_to_tileid(tz, tx, ty)
                    writer.write_tile(tid, mvt)
                    written_count += 1

            header = {
                "spec_version": 3,
                "root_dir_offset": 0,
                "root_dir_bytes": 0,
                "json_metadata_offset": 0,
                "json_metadata_bytes": 0,
                "leaf_dirs_offset": 0,
                "leaf_dirs_bytes": 0,
                "tile_data_offset": 0,
                "tile_data_bytes": 0,
                "addressed_tiles_count": written_count,
                "tile_entries_count": written_count,
                "tile_contents_count": written_count,
                "clustered": True,
                "internal_compression": Compression.GZIP,
                "tile_compression": Compression.NONE,
                "tile_type": TileType.MVT,
                "min_zoom": min_zoom,
                "max_zoom": max_zoom,
                "min_lon_e7": int(west * 1e7),
                "min_lat_e7": int(south * 1e7),
                "max_lon_e7": int(east * 1e7),
                "max_lat_e7": int(north * 1e7),
                "center_zoom": 11,
                "center_lon_e7": int(83.20 * 1e7),
                "center_lat_e7": int(17.78 * 1e7),
            }
            writer.finalize(header, metadata=self.get_tilejson("http://127.0.0.1:8000"))

        file_sz = os.path.getsize(target_path)
        logger.info(f"Full-region VMRDA PMTiles archive created: {file_sz / (1024 * 1024):.2f} MB ({written_count} non-empty tiles written)")
        return target_path


_tile_service_instance: Optional[VectorTileService] = None


def get_tile_service() -> VectorTileService:
    global _tile_service_instance
    if _tile_service_instance is None:
        _tile_service_instance = VectorTileService()
    return _tile_service_instance
