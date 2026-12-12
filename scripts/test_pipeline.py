import sys
import os

sys.path.append(os.path.join(os.path.dirname(os.path.dirname(__file__)), "backend"))

from app.models.schemas import DueDiligenceQuery
from app.services.risk_scorer import RiskAssessmentEngine
from app.services.report_generator import DueDiligenceReportGenerator


def test_pipeline():
    print("Initializing RiskAssessmentEngine (VMRDA Master Plan 2041 — Part 1)...")
    engine = RiskAssessmentEngine()

    # Test case 1: Kagitha Sy 69 (Clean R-1 Residential Zone)
    print("\n--- TEST CASE 1: Kagitha Survey 69 (Clean R-1 Residential) ---")
    q1 = DueDiligenceQuery(
        district="Anakapalli",
        mandal="Nakkapalle",
        village_name="Kagitha",
        survey_number="69",
        purpose="Residential Gated Community Development",
    )
    res1 = engine.run_due_diligence(q1)
    print(f"Report ID: {res1.report_id}")
    print(f"Overall Score: {res1.overall_risk_score} -> Grade {res1.overall_risk_grade} ({res1.risk_status})")
    print(f"Zoning: {res1.zoning.zone_code} - {res1.zoning.zone_name}")
    print(f"Title: {res1.title_legal.land_nature} (22A Prohibited: {res1.title_legal.section_22a_prohibited})")
    print(f"Flood/CRZ: {res1.terrain_flood.flood_hazard_category} (CRZ: {res1.terrain_flood.crz_zone})")
    assert res1.zoning.zone_code == "R-1"
    assert res1.overall_risk_grade in ("A+", "A")
    assert res1.parcel_geometry is not None

    # Test case 2: Nakkapalle Sy 8 (WZ-1 Waterbody + 18M Road Widening Prohibition)
    print("\n--- TEST CASE 2: Nakkapalle Survey 8 (WZ-1 Waterbody & Widening) ---")
    q2 = DueDiligenceQuery(
        district="Anakapalli",
        mandal="Nakkapalle",
        village_name="Nakkapalle",
        survey_number="8",
        purpose="Commercial Real Estate Purchase",
    )
    res2 = engine.run_due_diligence(q2)
    print(f"Report ID: {res2.report_id}")
    print(f"Overall Score: {res2.overall_risk_score} -> Grade {res2.overall_risk_grade} ({res2.risk_status})")
    print(f"Title: {res2.title_legal.land_nature} (22A Prohibited: {res2.title_legal.section_22a_prohibited})")
    print(f"Red Flags: {res2.red_flag_alerts}")
    assert res2.title_legal.section_22a_prohibited is True
    assert res2.overall_risk_grade == "F"
    assert res2.terrain_flood.distance_to_waterbody_meters == 0.0

    # Test case 3: G.Jagannadhapuram Sy S184 (GZ-1 Forest Conservation Zone)
    print("\n--- TEST CASE 3: G.Jagannadhapuram Survey S184 (GZ-1 Forest Conservation) ---")
    q3 = DueDiligenceQuery(
        district="Anakapalli",
        mandal="Nakkapalle",
        village_name="G.Jagannadhapuram",
        survey_number="S184",
        purpose="Villa Subdivision",
    )
    res3 = engine.run_due_diligence(q3)
    print(f"Report ID: {res3.report_id}")
    print(f"Overall Score: {res3.overall_risk_score} -> Grade {res3.overall_risk_grade} ({res3.risk_status})")
    print(f"Restricted Zones: {res3.zoning.restricted_zones}")
    assert res3.zoning.zone_code == "GZ-1"
    assert res3.title_legal.section_22a_prohibited is True

    # Generate 5-Page PDF for Case 1
    print("\nGenerating 5-Page PDF Report for Case 1 with QR Code & SHA-256 Digest...")
    pdf_gen = DueDiligenceReportGenerator()
    pdf_path = pdf_gen.generate_pdf(res1)
    print(f"PDF successfully generated at: {pdf_path}")
    print(f"File size: {os.path.getsize(pdf_path)} bytes")
    assert os.path.getsize(pdf_path) > 10_000
    print("\nALL PART 1 PIPELINE TESTS PASSED!")


if __name__ == "__main__":
    test_pipeline()
