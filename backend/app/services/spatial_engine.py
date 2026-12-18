from typing import Dict, Any, List, Optional
from shapely.geometry import Point, mapping

from .geo_layers import get_geo_store, ZONE_RULES


class SpatialEngine:
    """
    True Shapely STRtree Spatial Query Engine backed exclusively by
    VMR Master Plan 2041 Part 1 geospatial layers in Output/newp1parcels/.
    """

    def __init__(self, data_dir: Optional[str] = None):
        self.geo_store = get_geo_store() if data_dir is None else get_geo_store()
        # Expose village dict shape for /api/v1/health compatibility
        self.data = {"villages": {v["village_name"]: v for v in self.geo_store.villages_summary}}

    def list_villages(self) -> List[Dict[str, Any]]:
        return list(self.geo_store.villages_summary)

    def list_surveys_for_village(self, village_name: str) -> List[str]:
        v_key = village_name.strip().lower()
        return [p["survey_no"] for p in self.geo_store.parcels_by_village.get(v_key, [])]

    def get_survey_record(self, village_name: str, survey_number: str) -> Optional[Dict[str, Any]]:
        rec = self.geo_store.get_parcel(village_name, survey_number)
        if not rec:
            return None
        return {
            "parcel_uid": rec["parcel_uid"],
            "village_name": rec["village_name"],
            "mandal": rec["mandal"],
            "district": rec["district"],
            "survey_no": rec["survey_no"],
            "latitude": rec["latitude"],
            "longitude": rec["longitude"],
            "extent_acres": rec["extent_acres"],
            "landuse": rec["landuse"],
            "zone_code": rec["zone_code"],
            "section_22a_prohibited": rec["section_22a_prohibited"],
            "polygon_wgs": rec["polygon_wgs"],
            "geojson": rec.get("geojson") or (mapping(rec["polygon_wgs"]) if rec.get("polygon_wgs") is not None else None),
        }

    def compute_spatial_profile(self, parcel_rec: Optional[Dict[str, Any]], lat: float, lon: float) -> Dict[str, Any]:
        geom = parcel_rec["polygon_wgs"] if (parcel_rec and parcel_rec.get("polygon_wgs") is not None) else Point(lon, lat)
        return self.geo_store.query_spatial_profile(geom)

    def query_zoning(
        self,
        village_name: str,
        survey_number: str,
        district: str = "Anakapalli",
        mandal: str = "Nakkapalle",
        parcel_rec: Optional[Dict[str, Any]] = None,
        spatial_profile: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Determines VMRDA 2041 Part 1 zoning, road widening reservation, protected restrictions,
        and railway proximity via true Shapely STRtree intersections in EPSG:32644.
        """
        if parcel_rec is None:
            parcel_rec = self.get_survey_record(village_name, survey_number)

        lat = parcel_rec["latitude"] if parcel_rec else 17.4350
        lon = parcel_rec["longitude"] if parcel_rec else 82.6850

        if spatial_profile is None:
            spatial_profile = self.compute_spatial_profile(parcel_rec, lat, lon)

        z_list = spatial_profile.get("zoning_breakdown") or []
        if z_list:
            primary = z_list[0]
            z_code = primary["zone_code"]
            z_name = primary["zone_name"]
            z_risk = float(primary["base_risk_score"])
        elif parcel_rec:
            z_code = parcel_rec.get("zone_code", "AG-1")
            z_name = parcel_rec.get("landuse", "Agricultural Use Zone")
            z_risk = 45.0 if z_code == "AG-1" else 20.0
        else:
            z_code = "AG-1"
            z_name = "Agricultural Use Zone"
            z_risk = 45.0

        rules = ZONE_RULES.get(z_code, ZONE_RULES["AG-1"])

        # Road widening reservation from road_widening_buffers.geojson & roads.geojson
        widen_hits = spatial_profile.get("widening_hits") or []
        if widen_hits:
            top_w = widen_hits[0]
            widen_m = int(top_w["row_width_m"])
            widen_desc = (
                f"Encroaches {widen_m}M Master Plan RoW corridor "
                f"({top_w['half_row_m']}m half-RoW, {top_w['affected_sqm']} sq.m affected)"
            )
            z_risk = max(z_risk, 55.0 if widen_m >= 45 else 38.0)
        else:
            widen_m = 0
            nr_m = spatial_profile.get("nearest_road_m")
            nr_desc = spatial_profile.get("nearest_road_desc") or "Master Plan Road"
            if nr_m is not None:
                widen_desc = f"No widening encroachment (nearest {nr_desc} is {nr_m}m away)"
            else:
                widen_desc = "No Master Plan road widening encroachment detected"

        # Restricted zones escalation
        restr_hits = spatial_profile.get("restricted_hits") or []
        restr_labels = []
        for rh in restr_hits:
            restr_labels.append(f"{rh['description']} ({rh['overlap_pct']}% overlap)")
            z_risk = max(z_risk, float(rh["risk_score"]))

        # Railway 30m proximity check
        rail_m = spatial_profile.get("dist_rail_m")
        if rail_m is not None and rail_m < 30.0:
            z_risk = max(z_risk, 68.0)
            restr_labels.append(f"Within 30m Chennai-Howrah Railway safety corridor ({rail_m}m)")

        if z_risk >= 75:
            risk_level = "Critical Risk"
        elif z_risk >= 50:
            risk_level = "High Risk"
        elif z_risk >= 28:
            risk_level = "Moderate Risk"
        else:
            risk_level = "Low Risk"

        return {
            "zone_code": z_code,
            "zone_name": z_name,
            "permitted_uses": rules["permitted_uses"],
            "restricted_uses": rules["restricted_uses"],
            "road_widening_reservation": widen_desc,
            "road_widening_m": widen_m,
            "master_plan_reference": "VMRDA Master Plan 2041 (Part 1 — Payakaraopeta / Nakkapalle / S.Rayavaram)",
            "zoning_risk_score": round(z_risk, 1),
            "risk_level": risk_level,
            "zoning_breakdown": z_list,
            "restricted_zones": restr_labels,
            "railway_distance_m": rail_m,
        }
