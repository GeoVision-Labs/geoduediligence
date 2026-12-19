import hashlib
import uuid
from datetime import datetime, timezone
from typing import List

from .spatial_engine import SpatialEngine
from .meebhoomi_service import MeeBhoomiService
from .layout_service import LayoutService
from .flood_service import FloodTerrainService
from ..models.schemas import (
    DueDiligenceQuery,
    DueDiligenceResult,
    ZoningDetails,
    LegalTitleDetails,
    LayoutLegitimacyDetails,
    FloodTerrainDetails,
)


class RiskAssessmentEngine:
    def __init__(self):
        self.spatial_engine = SpatialEngine()
        self.meebhoomi_service = MeeBhoomiService()
        self.layout_service = LayoutService()
        self.flood_service = FloodTerrainService()

    def run_due_diligence(self, query: DueDiligenceQuery) -> DueDiligenceResult:
        v_name = query.village_name.strip()
        s_no = query.survey_number.strip()

        # 1. Resolve real Part 1 cadastral parcel & run single-pass STRtree spatial profile
        survey_rec = self.spatial_engine.get_survey_record(v_name, s_no)
        mandal_name = (survey_rec.get("mandal") if survey_rec else None) or query.mandal or "Nakkapalle"
        district_name = (survey_rec.get("district") if survey_rec else None) or query.district or "Anakapalli"
        lat = survey_rec["latitude"] if survey_rec else 17.4350
        lon = survey_rec["longitude"] if survey_rec else 82.6850

        spatial_profile = self.spatial_engine.compute_spatial_profile(survey_rec, lat, lon)
        zoning_data = self.spatial_engine.query_zoning(
            v_name,
            s_no,
            district=district_name,
            mandal=mandal_name,
            parcel_rec=survey_rec,
            spatial_profile=spatial_profile,
        )

        # 2. MeeBhoomi Title & 22A Check
        title_data = self.meebhoomi_service.verify_title_records(
            village_name=v_name,
            survey_number=s_no,
            district_name=district_name,
            mandal_name=mandal_name,
        )
        if survey_rec and survey_rec.get("extent_acres"):
            title_data["extent_acres"] = survey_rec["extent_acres"]
        # Protected statutory zones (Forest / Water / Hills / Eco-sensitive) are non-alienable
        if survey_rec and survey_rec.get("section_22a_prohibited"):
            title_data["section_22a_prohibited"] = True
            title_data["land_nature"] = f"Restricted / Statutory Protected ({zoning_data['zone_name']})"
            title_data["title_risk_score"] = 95.0
            title_data["risk_level"] = "Critical Risk"

        # 3. Layout Clearance Check
        layout_data = self.layout_service.check_layout_clearance(v_name, s_no)

        # 4. Flood, Water Buffer & CRZ Check (real metric STRtree distances)
        flood_data = self.flood_service.evaluate_flood_hazard(
            v_name, s_no, lat, lon, spatial_profile=spatial_profile
        )

        # 5. Composite Weighted Risk Calculation (Zoning 30%, Title 35%, Layout 20%, Flood/CRZ 15%)
        rz = zoning_data["zoning_risk_score"]
        rt = title_data["title_risk_score"]
        rl = layout_data["layout_risk_score"]
        rf = flood_data["climate_risk_score"]

        if title_data["section_22a_prohibited"]:
            rt = 100.0
        if layout_data["is_unauthorized_list"]:
            rl = max(rl, 85.0)
        if flood_data.get("in_9m_buffer") or flood_data["distance_to_waterbody_meters"] == 0.0:
            rf = max(rf, 95.0)

        composite_score = round(0.30 * rz + 0.35 * rt + 0.20 * rl + 0.15 * rf, 1)

        # 6. Alerts & Positive Indicators from real spatial findings
        red_flags: List[str] = []
        positive_indicators: List[str] = []

        if title_data["section_22a_prohibited"]:
            red_flags.append(
                f"CRITICAL: Parcel flagged under Section 22A / Statutory Protected Land ({title_data['land_nature']})."
            )
        else:
            positive_indicators.append("Verified clear title under MeeBhoomi Rayituwari Patta registry.")

        if layout_data["is_unauthorized_list"]:
            red_flags.append("ALERT: Plot falls inside an unauthorized layout notified by VMRDA Enforcement Wing.")
        elif layout_data.get("lp_number"):
            positive_indicators.append(f"Approved Layout Permission ({layout_data['lp_number']}) confirmed in VMRDA database.")

        if flood_data["distance_to_waterbody_meters"] == 0.0:
            red_flags.append("CRITICAL WATERBODY ENCROACHMENT: Parcel overlaps VMRDA Blue Zone waterbody.")
        elif flood_data.get("in_30m_buffer"):
            red_flags.append(
                f"ENVIRONMENTAL BUFFER VIOLATION: Parcel is {flood_data['distance_to_waterbody_meters']}m from waterbody (violates 30m statutory buffer)."
            )
        else:
            positive_indicators.append(
                f"Clear of 30m waterbody setbacks (nearest waterbody {flood_data['distance_to_waterbody_meters']}m away)."
            )

        if flood_data.get("crz_applicable"):
            red_flags.append(f"COASTAL REGULATION: Falls inside {flood_data['crz_zone']}.")

        for rz_desc in zoning_data.get("restricted_zones") or []:
            red_flags.append(f"PROTECTED RESTRICTION: {rz_desc}.")

        if (zoning_data.get("road_widening_m") or 0) > 0:
            red_flags.append(f"ROAD WIDENING CORRIDOR: {zoning_data['road_widening_reservation']}.")

        if zoning_data["zoning_risk_score"] > 60:
            red_flags.append(
                f"ZONING RESTRICTION: Master Plan 2041 Part 1 designates parcel as '{zoning_data['zone_name']}'."
            )
        else:
            positive_indicators.append(f"Conforming Master Plan 2041 Part 1 zoning ({zoning_data['zone_name']}).")

        if composite_score <= 18:
            grade, status = "A+", "SAFE TO ACQUIRE / PRIME ASSET"
            verdict = "Clear title, compliant VMRDA 2041 Part 1 zoning, and no water/CRZ/widening encumbrances detected."
        elif composite_score <= 32:
            grade, status = "A", "LOW RISK / PROCEED WITH STANDARD DUE DILIGENCE"
            verdict = "Overall low risk. Standard conversion (NALA) or layout plan verification required prior to construction."
        elif composite_score <= 48:
            grade, status = "B", "MODERATE RISK / CONDITIONAL ACQUISITION"
            verdict = "Notable spatial conditions detected (e.g., road widening setback, CRZ 500m, or NALA conversion needed)."
        elif composite_score <= 65:
            grade, status = "C", "ELEVATED RISK / LEGAL REMEDIATION REQUIRED"
            verdict = "Requires Layout Regularisation Scheme (LRS), setback clearance, or Master Plan zoning variance."
        elif composite_score <= 80:
            grade, status = "D", "HIGH RISK / TRANSACTION DISCOURAGED"
            verdict = "Severe zoning, protected buffer, or flood catchment risk."
        else:
            grade, status = "F", "CRITICAL RISK / DO NOT PROCEED (PROHIBITED)"
            verdict = "Acquisition blocked by Section 22A / protected zone / waterbody prohibition."

        if title_data["section_22a_prohibited"]:
            recommended_next_step = (
                "Do not proceed with acquisition. Verify Section 22A / statutory prohibited status "
                "with District Collector / SRO before any transaction."
            )
        elif flood_data["distance_to_waterbody_meters"] == 0.0 or flood_data.get("in_9m_buffer"):
            recommended_next_step = (
                "Do not proceed on encroached area. Obtain Irrigation / Revenue Department FTL "
                "and 9m buffer demarcation survey."
            )
        elif layout_data["is_unauthorized_list"]:
            recommended_next_step = (
                "Apply for VMRDA Layout Regularisation Scheme (LRS) clearance and verify plot "
                "regularization eligibility before purchase."
            )
        elif flood_data.get("in_30m_buffer"):
            recommended_next_step = (
                "Obtain Irrigation NOC / 30m waterbody buffer setback demarcation and restrict "
                "construction outside the buffer zone."
            )
        elif (zoning_data.get("road_widening_m") or 0) > 0:
            recommended_next_step = (
                f"Verify VMRDA road-widening setback ({zoning_data['road_widening_m']}m RoW) "
                "and plan development within the net buildable footprint."
            )
        elif zoning_data["zoning_risk_score"] > 60:
            recommended_next_step = (
                f"Verify Master Plan 2041 land-use compatibility ({zoning_data['zone_name']}) "
                "and apply for Change of Land Use (CLU) / NALA if required."
            )
        elif zoning_data["zone_code"] == "AG-1":
            recommended_next_step = (
                "Obtain NALA (Agricultural to Non-Agricultural) conversion and SRO 30-year EC "
                "(Form 15) prior to development."
            )
        else:
            recommended_next_step = (
                "Proceed with standard legal due diligence: obtain 30-year SRO Non-Encumbrance "
                "Certificate (Form 15) and original link documents."
            )

        now_utc = datetime.now(timezone.utc)
        report_uuid = f"GDD-{now_utc.strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        raw_signature = (
            f"{report_uuid}|{district_name}|{mandal_name}|{v_name}|{s_no}|{composite_score}|{grade}|"
            f"{title_data['pattadar_name']}|{title_data['section_22a_prohibited']}|{zoning_data['zone_code']}"
        )
        report_hash = hashlib.sha256(raw_signature.encode("utf-8")).hexdigest()
        verification_url = f"http://127.0.0.1:8000/verify/{report_hash}"

        return DueDiligenceResult(
            report_id=report_uuid,
            generated_at=now_utc.strftime("%Y-%m-%d %H:%M:%S UTC"),
            target_parcel={
                "district": district_name,
                "mandal": mandal_name,
                "village_name": survey_rec["village_name"] if survey_rec else v_name,
                "survey_number": survey_rec["survey_no"] if survey_rec else s_no,
                "parcel_uid": survey_rec["parcel_uid"] if survey_rec else None,
                "purpose": query.purpose,
                "master_plan_reference": zoning_data.get("master_plan_reference"),
            },
            overall_risk_score=composite_score,
            overall_risk_grade=grade,
            risk_status=status,
            red_flag_alerts=red_flags,
            positive_indicators=positive_indicators,
            zoning=ZoningDetails(**zoning_data),
            title_legal=LegalTitleDetails(**title_data),
            layout=LayoutLegitimacyDetails(**layout_data),
            terrain_flood=FloodTerrainDetails(**flood_data),
            coordinates={"latitude": lat, "longitude": lon},
            parcel_geometry=survey_rec.get("geojson") if survey_rec else None,
            area_impact=spatial_profile.get("area_impact"),
            recommended_next_step=recommended_next_step,
            summary_verdict=verdict,
            report_hash=report_hash,
            verification_url=verification_url,
        )
