"""
Shared Geospatial Layer Store & STRtree Index for VMRDA Master Plan 2041 (Part 1).
Loads all verified layers from Output/newp1parcels/ once in memory and exposes:
  - Exploded, zoom-simplified WGS84 spatial indexes for sub-second MVT tile clipping
  - Metric EPSG:32644 STRtree indexes for exact zoning %, road widening, CRZ/water,
    railway, and restricted-zone due-diligence queries.
"""

import gc
import json
import logging
import os
import pickle
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import MultiPolygon, MultiLineString, Polygon, Point, box, shape
from shapely.ops import unary_union
from shapely.strtree import STRtree

logger = logging.getLogger(__name__)

_TO_UTM = Transformer.from_crs("EPSG:4326", "EPSG:32644", always_xy=True)


def to_utm_fast(geom):
    """Vectorized Shapely 2.0 + pyproj coordinate transform (~20x faster than Python vertex callback)."""
    return shapely.transform(
        geom, lambda pts: np.column_stack(_TO_UTM.transform(pts[:, 0], pts[:, 1]))
    )


ZONE_RULES: Dict[str, Dict[str, Any]] = {
    "R-1": {
        "permitted_uses": [
            "Group Housing",
            "Residential Apartments",
            "Gated Communities",
            "Neighborhood Retail",
            "Primary Schools",
        ],
        "restricted_uses": ["Heavy Industries", "Hazardous Storage", "Quarrying"],
    },
    "MU-1": {
        "permitted_uses": [
            "IT / ITES Data Centers",
            "Commercial Offices",
            "Hotels & Convention",
            "Residential Multi-family",
        ],
        "restricted_uses": ["Polluting Industries", "Hazardous Chemical Storage"],
    },
    "C-1": {
        "permitted_uses": [
            "Commercial Complexes",
            "Retail Malls",
            "Offices",
            "Hospitality",
        ],
        "restricted_uses": ["Heavy Manufacturing", "Quarrying"],
    },
    "IND-1": {
        "permitted_uses": [
            "Manufacturing & Assembly",
            "Logistics & Warehousing",
            "APIIC / SEZ Industrial Units",
        ],
        "restricted_uses": ["Residential Plotted Layouts", "Schools", "Hospitals"],
    },
    "AG-1": {
        "permitted_uses": [
            "Agriculture",
            "Farm Houses (min 1 acre)",
            "Solar Farms",
            "Agro-processing (NALA required)",
        ],
        "restricted_uses": [
            "Commercial Layouts without NALA / CLU Conversion Approval"
        ],
    },
    "PSP-1": {
        "permitted_uses": [
            "Government Offices",
            "Educational Institutions",
            "Hospitals",
            "Civic Utilities",
        ],
        "restricted_uses": [
            "Private Speculative Residential Plats",
            "Industrial Units",
        ],
    },
    "REC-1": {
        "permitted_uses": ["Parks & Playgrounds", "Layout Open Space", "Eco-Tourism"],
        "restricted_uses": [
            "Residential Construction",
            "Commercial Buildings",
            "Industrial Use",
        ],
    },
    "RD-1": {
        "permitted_uses": ["Public Road Right-of-Way", "Transport Infrastructure"],
        "restricted_uses": [
            "Private Construction",
            "Residential / Commercial Building",
        ],
    },
    "GZ-1": {
        "permitted_uses": ["Reserve Forest Conservation", "Afforestation"],
        "restricted_uses": [
            "All Private Development",
            "Residential / Industrial Construction",
        ],
    },
    "WZ-1": {
        "permitted_uses": ["Natural Waterbody / Tank / River Drainage"],
        "restricted_uses": ["All Construction", "Landfilling", "Plotted Layouts"],
    },
    "BZ-1": {
        "permitted_uses": ["Natural Hill Conservation", "Slope Stabilization"],
        "restricted_uses": ["High-Rise Construction", "Quarrying without Clearance"],
    },
    "ESZ-1": {
        "permitted_uses": ["Eco-Sensitive Biodiversity Buffer", "Green Conservation"],
        "restricted_uses": ["All Polluting or High-Density Development"],
    },
    "SP-1": {
        "permitted_uses": ["Special Area / Defense / Port Infrastructure"],
        "restricted_uses": ["Private Residential / Commercial Development"],
    },
}


def _explode_geoms(geom) -> list:
    if geom is None or geom.is_empty:
        return []
    if isinstance(geom, (MultiPolygon, MultiLineString)):
        return [g for g in geom.geoms if not g.is_empty]
    if geom.geom_type == "GeometryCollection":
        out = []
        for g in geom.geoms:
            out.extend(_explode_geoms(g))
        return out
    return [geom]


def _clean(geom):
    if geom is None or geom.is_empty:
        return geom
    if not geom.is_valid:
        geom = geom.buffer(0)
    return geom


class IndexedLayer:
    """Holds exploded geometries + STRtree in WGS84 (and optional UTM) with zoom-level caches."""

    def __init__(
        self, name: str, records: List[Dict[str, Any]], build_utm: bool = False
    ):
        self.name = name
        self.records = records
        self.geoms_wgs = [r["wgs"] for r in records]
        self.tree_wgs = STRtree(self.geoms_wgs) if self.geoms_wgs else None
        self.geoms_utm = [r["utm"] for r in records] if build_utm else []
        self.tree_utm = (
            STRtree(self.geoms_utm) if (build_utm and self.geoms_utm) else None
        )

    def query_tile(
        self, tile_box: Polygon, zoom: int, props_filter=None
    ) -> List[Dict[str, Any]]:
        """Clips indexed features intersecting tile_box at the appropriate simplification tier."""
        if not self.tree_wgs:
            return []
        idxs = self.tree_wgs.query(tile_box)
        if len(idxs) == 0:
            return []

        tier = "z10" if zoom <= 11 else ("z12" if zoom <= 13 else "full")
        out = []
        for i in idxs:
            rec = self.records[int(i)]
            if props_filter and not props_filter(rec["props"], zoom):
                continue
            geom = rec.get(tier) or rec["wgs"]
            if geom is None or geom.is_empty:
                continue
            try:
                clipped = geom.intersection(tile_box)
            except Exception:
                clipped = _clean(geom).intersection(tile_box)
            if clipped.is_empty:
                continue
            # Filter out degenerate point/line remnants on polygon layers
            if rec["is_poly"] and clipped.geom_type in (
                "Point",
                "MultiPoint",
                "LineString",
                "MultiLineString",
            ):
                continue
            out.append({"geometry": clipped.wkt, "properties": rec["props"]})
        return out


class Part1GeoStore:
    """Singleton repository of Part 1 VMR Master Plan 2041 geospatial layers."""

    # Bounding box covering Part 1 (Payakaraopeta / Nakkapalle / S.Rayavaram)
    PART1_BOUNDS = (82.30, 17.25, 82.92, 17.65)

    def __init__(self, data_dir: Optional[str] = None):
        base_dir = os.path.dirname(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        )
        merged_dir = os.path.join(base_dir, "data", "processed", "vmrda_2041")
        self.base_dir = base_dir
        full_region_files = (
            "vmrda_zoning_all.geojson",
            "vmrda_water_buffers_all.geojson",
            "vmrda_restricted_all.geojson",
            "vmrda_roads_all.geojson",
            "vmrda_road_buffers_all.geojson",
            "vmrda_railways_all.geojson",
            "vmrda_admin_boundaries_all.geojson",
        )

        self.is_full_region = (
            data_dir is None
            and os.path.isdir(merged_dir)
            and all(
                os.path.isfile(os.path.join(merged_dir, filename))
                for filename in full_region_files
            )
        )

        if data_dir is None and os.path.isdir(merged_dir) and not self.is_full_region:
            logger.warning(
                "Full-region VMRDA dataset is incomplete. Falling back to Part 1 data."
            )

        self.data_dir = data_dir or (
            merged_dir
            if self.is_full_region
            else os.path.join(base_dir, "Output", "newp1parcels")
        )

        self.sheets_dir = os.path.join(base_dir, "Output", "vmrda_sheets")

        self.loaded = False
        self.parcels: List[Dict[str, Any]] = []
        self.parcels_by_village: Dict[str, List[Dict[str, Any]]] = {}
        self.villages_summary: List[Dict[str, Any]] = []

        self.zoning_layer: Optional[IndexedLayer] = None
        self.water_layer: Optional[IndexedLayer] = None
        self.restricted_layer: Optional[IndexedLayer] = None
        self.roads_layer: Optional[IndexedLayer] = None
        self.widening_layer: Optional[IndexedLayer] = None
        self.railways_layer: Optional[IndexedLayer] = None
        self.admin_layer: Optional[IndexedLayer] = None

        self._load_all()

    def _load_json(self, filename: str) -> Optional[Dict[str, Any]]:
        path = os.path.join(self.data_dir, filename)
        if not os.path.exists(path):
            logger.warning(f"Part 1 layer file missing: {path}")
            return None
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _build_layer(
        self,
        filename: str,
        build_utm: bool = False,
        keep_fn=None,
        props_fn=None,
        simplify_low: bool = True,
    ) -> Optional[IndexedLayer]:
        gj = self._load_json(filename)
        if not gj:
            return None
        records = []
        for feat in gj.get("features", []):
            props = feat.get("properties", {})
            if keep_fn and not keep_fn(props):
                continue
            clean_props = props_fn(props) if props_fn else dict(props)
            raw_geom = shape(feat["geometry"])
            wgs_parts = _explode_geoms(raw_geom)
            utm_parts = (
                _explode_geoms(to_utm_fast(raw_geom))
                if build_utm
                else [None] * len(wgs_parts)
            )
            for idx_p, part in enumerate(wgs_parts):
                if simplify_low:
                    part = _clean(part)
                if part is None or part.is_empty:
                    continue
                is_poly = part.geom_type in ("Polygon", "MultiPolygon")
                rec: Dict[str, Any] = {
                    "wgs": part,
                    "props": clean_props,
                    "is_poly": is_poly,
                }
                if simplify_low:
                    n_pts = shapely.get_num_coordinates(part)
                    if n_pts > 25:
                        rec["z10"] = _clean(
                            part.simplify(0.00018, preserve_topology=True)
                        )
                        rec["z12"] = _clean(
                            part.simplify(0.00005, preserve_topology=True)
                        )
                    else:
                        rec["z10"] = part
                        rec["z12"] = part
                if build_utm:
                    u_part = (
                        utm_parts[idx_p]
                        if idx_p < len(utm_parts)
                        else to_utm_fast(part)
                    )
                    rec["utm"] = _clean(u_part) if simplify_low else u_part
                records.append(rec)
        return IndexedLayer(filename, records, build_utm=build_utm)

    def _load_all(self):
        t0 = time.time()
        if not os.path.isdir(self.data_dir):
            logger.warning(f"Part 1 GeoJSON directory not found: {self.data_dir}")
            return

        full_cache_pkl = (
            os.path.join(self.data_dir, "geo_store_cache.pkl")
            if self.is_full_region
            else None
        )
        if full_cache_pkl and os.path.exists(full_cache_pkl):
            with open(full_cache_pkl, "rb") as f:
                cached = pickle.load(f)
            for attr, (lname, recs, butm) in cached["layers"].items():
                setattr(
                    self,
                    attr,
                    (
                        IndexedLayer(lname, recs, build_utm=butm)
                        if recs is not None
                        else None
                    ),
                )
            self.parcels = cached["parcels"]
            self.parcels_by_village = cached["parcels_by_village"]
            self.villages_summary = cached["villages_summary"]
            self.loaded = True
            logger.info(
                f"GeoStore loaded from binary cache in {time.time() - t0:.2f}s: {len(self.parcels)} parcels."
            )
            return

        zoning_file = (
            "vmrda_zoning_all.geojson"
            if self.is_full_region
            else "vmrda_zoning.geojson"
        )
        water_file = (
            "vmrda_water_buffers_all.geojson"
            if self.is_full_region
            else "water_and_buffers.geojson"
        )
        rest_file = (
            "vmrda_restricted_all.geojson"
            if self.is_full_region
            else "restricted_zones.geojson"
        )
        roads_file = (
            "vmrda_roads_all.geojson" if self.is_full_region else "roads.geojson"
        )
        widen_file = (
            "vmrda_road_buffers_all.geojson"
            if self.is_full_region
            else "road_widening_buffers.geojson"
        )
        rail_file = (
            "vmrda_railways_all.geojson" if self.is_full_region else "railways.geojson"
        )
        admin_file = (
            "vmrda_admin_boundaries_all.geojson"
            if self.is_full_region
            else "admin_boundaries.geojson"
        )

        # 1. Zoning (exploded polygon parts for <1ms tile clipping + metric intersection)
        simplify_tiles = not self.is_full_region
        self.zoning_layer = self._build_layer(
            zoning_file,
            build_utm=True,
            simplify_low=simplify_tiles,
            props_fn=lambda p: {
                "zone_code": p.get("zone_code", "GEN-1"),
                "zone_name": p.get("zone_name", "General"),
                "landuse": p.get("landuse", ""),
                "base_risk_score": p.get("base_risk_score", 40),
                "category": p.get("landuse", ""),
            },
        )

        # 2. Water & CRZ buffers
        self.water_layer = self._build_layer(
            water_file,
            build_utm=True,
            simplify_low=simplify_tiles,
            props_fn=lambda p: {
                "layer_type": p.get("layer_type", "waterbody"),
                "buffer_name": p.get("regulation", p.get("layer_type", "")),
                "regulation": p.get("regulation", ""),
                "setback_m": p.get("setback_m", 0),
                "violation_risk": p.get("risk_level", "High"),
                "risk_level": p.get("risk_level", "High"),
            },
        )

        # 3. Restricted / Protected zones
        self.restricted_layer = self._build_layer(
            rest_file,
            build_utm=True,
            simplify_low=simplify_tiles,
            props_fn=lambda p: {
                "restriction_type": p.get("restriction_type", "restricted"),
                "landuse": p.get("landuse", ""),
                "description": p.get("description", ""),
                "risk_score": p.get("risk_score", 85),
            },
        )

        # 4. Roads (centerlines + unparcelled road/open polygons)
        self.roads_layer = self._build_layer(
            roads_file,
            build_utm=True,
            simplify_low=simplify_tiles,
            props_fn=lambda p: {
                "road_class": p.get("road_class", "road"),
                "legend_label": p.get("legend_label", ""),
                "status": p.get("status", "existing"),
                "row_width_m": (
                    int(p["row_width_m"]) if p.get("row_width_m") is not None else 0
                ),
            },
        )

        # 5. Road Widening Corridors & Markers
        self.widening_layer = self._build_layer(
            widen_file,
            build_utm=True,
            simplify_low=simplify_tiles,
            props_fn=lambda p: {
                "feature_role": p.get("feature_role", "widening_corridor"),
                "row_width_m": (
                    int(p["row_width_m"])
                    if p.get("row_width_m") is not None
                    else int(p.get("nearest_row_width_m") or 0)
                ),
                "half_row_m": float(
                    p.get("half_row_m") or p.get("half_row_buffer_m") or 0.0
                ),
                "regulation": p.get("regulation", p.get("legend_label", "")),
            },
        )

        # 6. Railways
        self.railways_layer = self._build_layer(
            rail_file,
            build_utm=True,
            simplify_low=simplify_tiles,
            props_fn=lambda p: {
                "rail_id": p.get("rail_id", ""),
                "rail_class": p.get("rail_class", "broad_gauge_main_line"),
                "line_name": p.get("line_name", "Railway Line"),
                "status": p.get("status", "existing"),
                "corridor_buffer_m": int(p.get("corridor_buffer_m") or 30),
            },
        )

        # 7. Administrative Boundaries (keep continuous lines + polygonized villages/mandals + regional boundaries)
        self.admin_layer = self._build_layer(
            admin_file,
            build_utm=False,
            simplify_low=simplify_tiles,
            keep_fn=lambda p: (
                p.get("feature_type") == "admin_polygon"
                or p.get("stroke_role")
                in ("continuous_halo", "continuous_line", "dashed_line")
                or p.get("boundary_type")
                in (
                    "vmrda_boundary",
                    "district_boundary",
                    "mandal_boundary",
                    "village_boundary",
                    "municipal_boundary",
                    "baia_influence_boundary",
                    "mandal_or_special_boundary",
                    "district_or_corridor_boundary",
                )
            ),
            props_fn=lambda p: {
                "feature_type": p.get("feature_type", "boundary_line"),
                "admin_level": p.get("admin_level", ""),
                "boundary_type": p.get("boundary_type", ""),
                "village_name": p.get("village_name", ""),
                "mandal_name": p.get("mandal_name", ""),
                "stroke_role": p.get("stroke_role", ""),
            },
        )

        # 8. Cadastral Parcels (all 6 sheets when full region is available, else Part 1)
        village_polys = []
        if self.admin_layer:
            for rec_a in self.admin_layer.records:
                if rec_a["props"].get("admin_level") == "village" and rec_a[
                    "props"
                ].get("village_name"):
                    village_polys.append(
                        (
                            rec_a["wgs"],
                            rec_a["props"]["village_name"],
                            rec_a["props"].get("mandal_name", "Nakkapalle"),
                        )
                    )
        v_poly_tree = (
            STRtree([vp[0] for vp in village_polys]) if village_polys else None
        )

        parcel_sources = []
        if self.is_full_region and os.path.isdir(self.sheets_dir):
            for i in range(1, 7):
                sp = os.path.join(self.sheets_dir, f"p{i}", "parcels.geojson")
                if os.path.exists(sp):
                    parcel_sources.append((f"p{i}", sp))
        else:
            sp = os.path.join(self.data_dir, "parcels.geojson")
            if os.path.exists(sp):
                parcel_sources.append(("p1", sp))

        if parcel_sources:
            zone_code_map = {
                "Agriculture Use Zone": "AG-1",
                "Residential Use Zone": "R-1",
                "Mixed Use Zone": "MU-1",
                "Commercial Use Zone": "C-1",
                "Industrial - Work Centre Zone": "IND-1",
                "Public and Semi Public Use": "PSP-1",
                "Recreational Use Zone": "REC-1",
                "Road / Open space (unparcelled)": "RD-1",
                "Protected Use Zone - Forest": "GZ-1",
                "Protected Use Zone - Blue (Water)": "WZ-1",
                "Protected Use Zone - Hills": "BZ-1",
                "Protected Use Zone (Eco-sensitive)": "ESZ-1",
                "Special Area Use Zone": "SP-1",
            }
            sheet_defaults = {
                "p1": ("Anakapalli", "Nakkapalle"),
                "p2": ("Anakapalli", "Atchutapuram"),
                "p3": ("Vizianagaram", "Kothavalasa"),
                "p4": ("Visakhapatnam", "Anandapuram"),
                "p5": ("Vizianagaram", "Bhogapuram"),
                "p6": ("Visakhapatnam", "Bheemunipatnam"),
            }
            village_stats: Dict[str, Dict[str, Any]] = {}
            for sheet_tag, sp in parcel_sources:
                with open(sp, "r", encoding="utf-8") as f:
                    parcels_gj = json.load(f)
                def_dist, def_mandal = sheet_defaults.get(
                    sheet_tag, ("Visakhapatnam", "Anandapuram")
                )
                feats_list = parcels_gj.get("features", [])
                del parcels_gj
                for feat in feats_list:
                    p = feat.get("properties", {})
                    geom = (
                        shape(feat["geometry"])
                        if self.is_full_region
                        else _clean(shape(feat["geometry"]))
                    )
                    if geom is None or geom.is_empty:
                        continue
                    centroid = geom.centroid
                    lu = p.get("landuse") or "Agriculture Use Zone"
                    zcode = zone_code_map.get(lu, p.get("zone_code") or "AG-1")
                    raw_v = (p.get("village") or "").strip()
                    raw_m = (p.get("mandal") or "").strip()
                    if (
                        not raw_v
                        or "unnamed" in raw_v.lower()
                        or "reserve forest" in raw_v.lower()
                    ) and v_poly_tree is not None:
                        hits = v_poly_tree.query(centroid)
                        for hi in hits:
                            poly_v, vn, mn = village_polys[int(hi)]
                            if poly_v.contains(centroid):
                                raw_v = vn
                                if not raw_m:
                                    raw_m = mn
                                break
                    vname = raw_v or f"Unassigned ({sheet_tag.upper()})"
                    mandal = raw_m or def_mandal
                    district = (p.get("district") or "").strip() or def_dist
                    snum = str(p.get("survey_no") or p.get("parcel_uid") or "").strip()
                    is_restricted = zcode in ("GZ-1", "WZ-1", "BZ-1", "ESZ-1")

                    rec = {
                        "parcel_uid": p.get("parcel_uid", ""),
                        "survey_no": snum,
                        "village_name": vname,
                        "mandal": mandal,
                        "district": district,
                        "sheet": sheet_tag,
                        "latitude": round(centroid.y, 7),
                        "longitude": round(centroid.x, 7),
                        "extent_acres": round(float(p.get("area_acres") or 0.0), 3),
                        "area_sqm": float(p.get("area_sqm") or 0.0),
                        "landuse": lu,
                        "zone_code": zcode,
                        "section_22a_prohibited": is_restricted,
                        "is_unauthorized": False,
                        "has_lp": "LP" in snum.upper(),
                        "lp_number": snum if "LP" in snum.upper() else "",
                        "polygon_wgs": geom,
                    }
                    self.parcels.append(rec)
                    if (
                        "unassigned" not in vname.lower()
                        and "unnamed" not in vname.lower()
                        and vname[0].isalpha()
                        and sum(c.isalpha() for c in vname) >= 4
                        and not any(
                            bad in vname.lower()
                            for bad in (
                                "school",
                                "temple",
                                "college",
                                "hospital",
                                "station",
                                "junction",
                                "colony",
                                "layout",
                                "buffer",
                                "zone",
                                "road",
                                "park",
                                "river",
                                "canal",
                                "highway",
                                "railway",
                                "nh-",
                                "sh-",
                                "lp.",
                                "vmrda",
                                "vm rd",
                            )
                        )
                    ):
                        self.parcels_by_village.setdefault(vname.lower(), []).append(
                            rec
                        )
                        vs = village_stats.setdefault(
                            vname,
                            {
                                "village_name": vname,
                                "mandal": mandal,
                                "district": district,
                                "lats": [],
                                "lons": [],
                                "count": 0,
                            },
                        )
                        vs["lats"].append(centroid.y)
                        vs["lons"].append(centroid.x)
                        vs["count"] += 1
                del feats_list
                gc.collect()

            for vname, vs in sorted(village_stats.items()):
                self.villages_summary.append(
                    {
                        "village_name": vname,
                        "mandal": vs["mandal"],
                        "district": vs["district"],
                        "survey_count": vs["count"],
                        "parcel_count": vs["count"],
                        "lat": round(sum(vs["lats"]) / len(vs["lats"]), 6),
                        "lng": round(sum(vs["lons"]) / len(vs["lons"]), 6),
                        "pdf_centroid": [0, 0],
                        "source": "vmrda_2041_cadastral",
                    }
                )

            if full_cache_pkl:
                layer_dump = {}
                for attr, butm in [
                    ("zoning_layer", True),
                    ("water_layer", True),
                    ("restricted_layer", True),
                    ("roads_layer", True),
                    ("widening_layer", True),
                    ("railways_layer", True),
                    ("admin_layer", False),
                ]:
                    lyr = getattr(self, attr)
                    layer_dump[attr] = (
                        (lyr.name, lyr.records, butm) if lyr else (attr, None, butm)
                    )
                with open(full_cache_pkl, "wb") as f:
                    pickle.dump(
                        {
                            "layers": layer_dump,
                            "parcels": self.parcels,
                            "parcels_by_village": self.parcels_by_village,
                            "villages_summary": self.villages_summary,
                        },
                        f,
                        protocol=pickle.HIGHEST_PROTOCOL,
                    )

        self.loaded = True
        logger.info(
            f"Part1GeoStore loaded in {time.time() - t0:.2f}s: {len(self.parcels)} parcels across {len(self.villages_summary)} named villages."
        )

    def has_coverage(self, lat: float, lon: float) -> bool:
        w, s, e, n = self.PART1_BOUNDS
        return w <= lon <= e and s <= lat <= n

    def get_parcel(
        self, village_name: str, survey_number: str
    ) -> Optional[Dict[str, Any]]:
        v_key = village_name.strip().lower()
        s_clean = str(survey_number).strip().lower()
        candidates = self.parcels_by_village.get(v_key, [])
        if not candidates:
            return None
        # Exact match first, then S-prefixed / stripped-S match (e.g. '244' matches 'S244')
        s_alt = (
            s_clean[1:]
            if s_clean.startswith("s") and s_clean[1:].isdigit()
            else f"s{s_clean}"
        )
        for rec in candidates:
            rs = rec["survey_no"].lower()
            if rs == s_clean or rs == s_alt or rec["parcel_uid"].lower() == s_clean:
                return rec
        return None

    def query_spatial_profile(self, geom_wgs) -> Dict[str, Any]:
        """
        Runs exact EPSG:32644 STRtree intersections & distance queries across all Part 1 layers
        for a parcel polygon (or buffered point).
        """
        geom_utm = _clean(to_utm_fast(geom_wgs))
        is_polygon = (
            geom_utm.geom_type in ("Polygon", "MultiPolygon") and geom_utm.area > 0
        )
        if geom_utm.geom_type == "Point":
            # Give a ~15m query footprint around a point coordinate
            query_poly_utm = geom_utm.buffer(15.0)
        else:
            query_poly_utm = geom_utm

        total_area = max(query_poly_utm.area, 1.0)
        widening_inter_geoms = []
        water_inter_geoms = []
        restricted_inter_geoms = []

        # 1. Zoning intersection breakdown (%)
        zoning_hits = []
        if self.zoning_layer and self.zoning_layer.tree_utm:
            for idx in self.zoning_layer.tree_utm.query(query_poly_utm):
                z_utm = self.zoning_layer.geoms_utm[int(idx)]
                inter = query_poly_utm.intersection(z_utm)
                if not inter.is_empty and inter.area > 0:
                    props = self.zoning_layer.records[int(idx)]["props"]
                    pct = round(min(100.0, (inter.area / total_area) * 100.0), 1)
                    zoning_hits.append((inter.area, pct, props))
        zoning_hits.sort(key=lambda x: -x[0])

        # Aggregate same zone_code across exploded parts
        by_zcode: Dict[str, Dict[str, Any]] = {}
        for area_m2, pct, props in zoning_hits:
            zc = props["zone_code"]
            if zc not in by_zcode:
                by_zcode[zc] = {
                    "zone_code": zc,
                    "zone_name": props["zone_name"],
                    "landuse": props["landuse"],
                    "base_risk_score": float(props["base_risk_score"]),
                    "area_sqm": 0.0,
                }
            by_zcode[zc]["area_sqm"] += area_m2

        zoning_breakdown = sorted(by_zcode.values(), key=lambda x: -x["area_sqm"])
        for z in zoning_breakdown:
            z["overlap_pct"] = round(
                min(100.0, (z["area_sqm"] / total_area) * 100.0), 1
            )

        # 2. Road Widening & Roads
        widening_hits = []
        if self.widening_layer and self.widening_layer.tree_utm:
            for idx in self.widening_layer.tree_utm.query(query_poly_utm):
                rec = self.widening_layer.records[int(idx)]
                if rec["props"].get("feature_role") != "widening_corridor":
                    continue
                inter = query_poly_utm.intersection(rec["utm"])
                if not inter.is_empty and inter.area > 0:
                    if is_polygon:
                        widening_inter_geoms.append(inter)
                    widening_hits.append(
                        {
                            "row_width_m": rec["props"]["row_width_m"],
                            "half_row_m": rec["props"]["half_row_m"],
                            "affected_sqm": round(inter.area, 1),
                        }
                    )
        widening_hits.sort(key=lambda x: -x["row_width_m"])

        nearest_road_m = None
        nearest_road_desc = None
        if self.roads_layer and self.roads_layer.tree_utm:
            ni = self.roads_layer.tree_utm.nearest(query_poly_utm)
            if ni is not None:
                r_rec = self.roads_layer.records[int(ni)]
                nearest_road_m = round(query_poly_utm.distance(r_rec["utm"]), 1)
                rw = r_rec["props"].get("row_width_m") or 0
                rcls = (
                    r_rec["props"].get("road_class", "road").replace("_", " ").title()
                )
                nearest_road_desc = f"{rcls} ({rw}M RoW)" if rw else rcls

        # 3. Water & CRZ metric distances
        dist_water_m = 9999.0
        dist_sea_m = 9999.0
        in_water_9m = False
        in_water_30m = False
        in_crz_200m = False
        in_crz_500m = False

        if self.water_layer and self.water_layer.tree_utm:
            # Check intersections within 600m envelope first
            for idx in self.water_layer.tree_utm.query(query_poly_utm.buffer(600.0)):
                w_rec = self.water_layer.records[int(idx)]
                lt = w_rec["props"].get("layer_type")
                d_m = query_poly_utm.distance(w_rec["utm"])
                if lt == "waterbody":
                    dist_water_m = min(dist_water_m, d_m)
                elif lt == "water_buffer_9m" and d_m == 0:
                    in_water_9m = True
                elif lt == "water_buffer_30m" and d_m == 0:
                    in_water_30m = True
                elif lt == "sea_coast_water":
                    dist_sea_m = min(dist_sea_m, d_m)
                elif lt == "crz_200m_ndz" and d_m == 0:
                    in_crz_200m = True
                elif lt == "crz_500m_coast" and d_m == 0:
                    in_crz_500m = True

                if (
                    is_polygon
                    and d_m == 0
                    and lt in ("waterbody", "water_buffer_9m", "water_buffer_30m")
                ):
                    inter = query_poly_utm.intersection(w_rec["utm"])
                    if not inter.is_empty and inter.area > 0:
                        water_inter_geoms.append(inter)

            if dist_water_m >= 9999.0:
                # Fallback nearest waterbody check
                water_geoms = [
                    (i, r["utm"])
                    for i, r in enumerate(self.water_layer.records)
                    if r["props"].get("layer_type") == "waterbody"
                ]
                if water_geoms:
                    dist_water_m = round(
                        min(query_poly_utm.distance(g) for _, g in water_geoms), 1
                    )
            else:
                dist_water_m = round(dist_water_m, 1)

        # 4. Restricted Zones
        restricted_hits = []
        if self.restricted_layer and self.restricted_layer.tree_utm:
            for idx in self.restricted_layer.tree_utm.query(query_poly_utm):
                r_rec = self.restricted_layer.records[int(idx)]
                inter = query_poly_utm.intersection(r_rec["utm"])
                if not inter.is_empty and inter.area > 0:
                    if is_polygon:
                        restricted_inter_geoms.append(inter)
                    restricted_hits.append(
                        {
                            "restriction_type": r_rec["props"]["restriction_type"],
                            "description": r_rec["props"]["description"],
                            "risk_score": r_rec["props"]["risk_score"],
                            "overlap_pct": round(
                                min(100.0, (inter.area / total_area) * 100.0), 1
                            ),
                        }
                    )

        # 5. Railways distance
        dist_rail_m = None
        if self.railways_layer and self.railways_layer.tree_utm:
            ri = self.railways_layer.tree_utm.nearest(query_poly_utm)
            if ri is not None:
                dist_rail_m = round(
                    query_poly_utm.distance(self.railways_layer.geoms_utm[int(ri)]), 1
                )

        # 6. Exact Overlap & Net Buildable Area (Polygons only; None for Point queries)
        area_impact: Optional[Dict[str, Any]] = None
        if is_polygon:
            gross_m2 = float(geom_utm.area)
            widen_union = (
                unary_union(widening_inter_geoms) if widening_inter_geoms else None
            )
            water_union = unary_union(water_inter_geoms) if water_inter_geoms else None
            rest_union = (
                unary_union(restricted_inter_geoms) if restricted_inter_geoms else None
            )

            widen_m2 = (
                min(gross_m2, float(widen_union.area))
                if widen_union and not widen_union.is_empty
                else 0.0
            )
            water_m2 = (
                min(gross_m2, float(water_union.area))
                if water_union and not water_union.is_empty
                else 0.0
            )
            rest_m2 = (
                min(gross_m2, float(rest_union.area))
                if rest_union and not rest_union.is_empty
                else 0.0
            )

            all_parts = [
                g
                for g in (widen_union, water_union, rest_union)
                if g is not None and not g.is_empty
            ]
            if all_parts:
                all_constraints_union = unary_union(all_parts)
                total_affected_m2 = min(gross_m2, float(all_constraints_union.area))
            else:
                total_affected_m2 = 0.0

            net_m2 = max(0.0, gross_m2 - total_affected_m2)

            sqm_to_sqyds = 1.19599005
            sqm_to_acres = 4046.8564224

            area_impact = {
                "gross_area_sqyds": round(gross_m2 * sqm_to_sqyds, 1),
                "road_widening_overlap_sqyds": round(widen_m2 * sqm_to_sqyds, 1),
                "water_buffer_overlap_sqyds": round(water_m2 * sqm_to_sqyds, 1),
                "restricted_overlap_sqyds": round(rest_m2 * sqm_to_sqyds, 1),
                "total_affected_sqyds": round(total_affected_m2 * sqm_to_sqyds, 1),
                "net_buildable_sqyds": round(net_m2 * sqm_to_sqyds, 1),
                "net_buildable_acres": round(net_m2 / sqm_to_acres, 4),
                "net_buildable_pct": (
                    round((net_m2 / gross_m2) * 100.0, 1) if gross_m2 > 0 else 0.0
                ),
            }

        return {
            "zoning_breakdown": zoning_breakdown,
            "widening_hits": widening_hits,
            "nearest_road_m": nearest_road_m,
            "nearest_road_desc": nearest_road_desc,
            "dist_water_m": round(dist_water_m, 1),
            "in_water_9m": in_water_9m,
            "in_water_30m": in_water_30m,
            "dist_sea_m": round(dist_sea_m, 1) if dist_sea_m < 9999.0 else None,
            "in_crz_200m": in_crz_200m,
            "in_crz_500m": in_crz_500m,
            "restricted_hits": restricted_hits,
            "dist_rail_m": dist_rail_m,
            "area_impact": area_impact,
        }


_geo_store_instance: Optional[Part1GeoStore] = None


def get_geo_store() -> Part1GeoStore:
    global _geo_store_instance
    if _geo_store_instance is None:
        _geo_store_instance = Part1GeoStore()
    return _geo_store_instance
