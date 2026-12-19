import asyncio
import csv
import io
import os
import sys
from pathlib import Path

import fitz
from starlette.datastructures import UploadFile

# Ensure repository root is on sys.path for `backend.*` imports
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.api.routes import (
    download_cached_report,
    get_villages,
    health_check,
    verify_document_pdf,
    verify_parcel,
)
from backend.app.core.security import DEFAULT_ORGANIZATIONS
from backend.app.models.b2b_schemas import BatchUnderwriteItem
from backend.app.models.schemas import DueDiligenceQuery
from backend.app.services.batch_processor import BatchProcessor
from backend.app.services.underwriting_service import UnderwritingService


def _build_form15_ec_pdf() -> bytes:
    """Create a synthetic Form 15 Encumbrance Certificate PDF in memory."""
    doc = fitz.open()
    page = doc.new_page()
    lines = [
        "Form 15 - Encumbrance Certificate",
        "Village: Kagitha",
        "Sy. No: 69",
        "Extent: 2.50 Acres",
        "LP No: 72/2021",
        "Doc No: 1245/2023",
    ]
    y = 72
    for line in lines:
        page.insert_text((72, y), line, fontsize=12)
        y += 22
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def test_health_check():
    res = health_check()
    assert res["status"] == "healthy"
    assert res["indexed_villages_count"] > 0


def test_get_villages():
    villages = get_villages()
    assert isinstance(villages, list)
    assert len(villages) > 0


def test_verify_parcel_kagitha_69():
    query = DueDiligenceQuery(
        village_name="Kagitha",
        survey_number="69",
        mandal="Nakkapalle",
        district="Anakapalli",
    )
    result = verify_parcel(query)

    assert result.area_impact is not None
    assert "gross_area_sqyds" in result.area_impact
    assert "net_buildable_sqyds" in result.area_impact
    assert "net_buildable_pct" in result.area_impact
    assert result.area_impact["gross_area_sqyds"] > 0
    assert result.area_impact["net_buildable_sqyds"] >= 0
    assert 0.0 <= result.area_impact["net_buildable_pct"] <= 100.0

    assert isinstance(result.recommended_next_step, str)
    assert len(result.recommended_next_step.strip()) > 0
    assert result.report_id
    assert result.report_hash


def test_verify_parcel_restricted_buffer_flags_risk():
    query = DueDiligenceQuery(
        village_name="Nakkapalle",
        survey_number="8",
        mandal="Nakkapalle",
        district="Anakapalli",
    )
    result = verify_parcel(query)

    assert len(result.red_flag_alerts) > 0
    assert result.overall_risk_score >= 50.0
    assert result.area_impact is not None
    assert result.area_impact["total_affected_sqyds"] > 0


def test_verify_document_pdf_form15_ec():
    pdf_bytes = _build_form15_ec_pdf()
    upload = UploadFile(file=io.BytesIO(pdf_bytes), filename="form15_ec.pdf")

    payload = asyncio.run(
        verify_document_pdf(
            file=upload,
            village_name=None,
            survey_number=None,
            mandal=None,
            district=None,
        )
    )

    extracted = payload["extracted"]
    assert extracted["village_name"] == "Kagitha"
    assert extracted["survey_number"] == "69"
    assert extracted["extent_acres"] == 2.5
    assert extracted["lp_number"] == "72/2021"
    assert extracted["document_number"] == "1245/2023"
    assert payload.get("audit_result") is not None


def test_download_cached_report_generates_valid_pdf():
    query = DueDiligenceQuery(
        village_name="Kagitha",
        survey_number="69",
        mandal="Nakkapalle",
        district="Anakapalli",
    )
    result = verify_parcel(query)
    response = download_cached_report(result.report_id)

    assert os.path.exists(response.path)
    with open(response.path, "rb") as f:
        header = f.read(4)
        f.seek(0, os.SEEK_END)
        size = f.tell()

    assert size > 0
    assert header == b"%PDF"


def test_batch_processor_sqlite_persistence_and_csv_export():
    org = DEFAULT_ORGANIZATIONS["gdd_live_sbi_enterprise_991823"]
    processor = BatchProcessor()
    items = [
        BatchUnderwriteItem(
            case_ref="QA-REG-001",
            applicant_name="QA Regression Estates",
            loan_amount_inr=5000000.0,
            district="Anakapalli",
            mandal="Nakkapalle",
            village_name="Kagitha",
            survey_number="69",
            extent_acres=2.5,
        )
    ]

    job = processor.create_batch_job("QA Regression Batch", org, items)
    completed = processor.process_batch_sync(job.batch_id, org, items)
    assert completed.status == "COMPLETED"

    # Re-instantiate BatchProcessor to ensure retrieval comes from SQLite, not in-memory state
    fresh_processor = BatchProcessor()
    persisted = fresh_processor.get_job(job.batch_id)
    assert persisted is not None
    assert persisted.status == "COMPLETED"
    assert persisted.processed_records == 1
    assert len(persisted.results) == 1

    csv_text = fresh_processor.export_batch_to_csv(job.batch_id)
    assert csv_text
    rows = list(csv.reader(io.StringIO(csv_text)))
    assert len(rows) == 2
    assert rows[0][0] == "Case Reference"
    assert len(rows[1]) == len(rows[0])
    assert rows[1][0] == "QA-REG-001"
    assert rows[1][1] == "QA Regression Estates"


def test_underwriting_valuation_benchmark_r1_vs_ag1():
    service = UnderwritingService()
    r1 = service.get_valuation_benchmark("Kagitha", "Nakkapalle", "R-1")
    ag1 = service.get_valuation_benchmark("Kagitha", "Nakkapalle", "AG-1")

    assert r1["zone_code"] == "R-1"
    assert ag1["zone_code"] == "AG-1"
    assert r1["zone_multiplier"] != ag1["zone_multiplier"]
    assert r1["guidance_rate_per_acre_inr"] > ag1["guidance_rate_per_acre_inr"]
    assert r1["market_rate_per_acre_inr"] > ag1["market_rate_per_acre_inr"]
