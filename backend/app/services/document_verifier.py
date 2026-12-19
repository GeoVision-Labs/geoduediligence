import re
from typing import Any, Dict, List, Optional, Tuple
import fitz  # PyMuPDF

from ..models.schemas import DueDiligenceQuery, DueDiligenceResult
from .risk_scorer import RiskAssessmentEngine


_SURVEY_PATTERNS = [
    re.compile(r"(?:Sy\.?\s*No\.?|Survey\s*No\.?|S\.?\s*No\.?)\s*[:\-]?\s*([A-Za-z]?\d+(?:[\/\-][A-Za-z0-9]+)?)", re.IGNORECASE),
]
_VILLAGE_PATTERN = re.compile(r"(?:Village(?:\s*Name)?)\s*[:\-]?\s*([A-Za-z][A-Za-z.\s]{2,38}?)(?:\s*(?:Mandal|District|,|\n|$))", re.IGNORECASE)
_MANDAL_PATTERN = re.compile(r"(?:Mandal)\s*[:\-]?\s*([A-Za-z][A-Za-z.\s]{2,38}?)(?:\s*(?:District|Village|,|\n|$))", re.IGNORECASE)
_DISTRICT_PATTERN = re.compile(r"(?:District)\s*[:\-]?\s*([A-Za-z][A-Za-z.\s]{2,38}?)(?:\s*(?:Mandal|Village|,|\n|$))", re.IGNORECASE)
_ACRES_PATTERN = re.compile(r"(\d+(?:\.\d+)?)\s*(?:Ac(?:res?)?|Acre)\b", re.IGNORECASE)
_SQYDS_PATTERN = re.compile(r"(\d+(?:,\d{3})*(?:\.\d+)?)\s*(?:Sq\.?\s*Yds?|Square\s*Yards?)\b", re.IGNORECASE)
_CENTS_PATTERN = re.compile(r"(\d+(?:\.\d+)?)\s*(?:Cents?)\b", re.IGNORECASE)
_LP_PATTERN = re.compile(r"(?:LP|L\.P\.?)\s*(?:No\.?)?\s*[:\-]?\s*(\d+\s*\/\s*\d{4})", re.IGNORECASE)
_DOC_NO_PATTERN = re.compile(r"(?:Doc(?:ument)?\s*No\.?|Reg(?:istration)?\s*No\.?)\s*[:\-]?\s*(\d+\s*\/\s*\d{4})", re.IGNORECASE)


def _extract_pdf_text(pdf_bytes: bytes, max_text_pages: int = 8, max_ocr_pages: int = 4) -> Tuple[str, str, int]:
    """Extract embedded text via PyMuPDF, falling back to RapidOCR for scanned PDFs."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    page_count = len(doc)
    text_parts: List[str] = []
    for idx in range(min(page_count, max_text_pages)):
        page_text = doc[idx].get_text("text") or ""
        if page_text.strip():
            text_parts.append(page_text)

    combined = "\n".join(text_parts).strip()
    if len(combined) >= 80:
        doc.close()
        return combined, "pdf_text", page_count

    # Scanned PDF fallback using RapidOCR if available
    try:
        import numpy as np
        from rapidocr_onnxruntime import RapidOCR

        ocr_engine = RapidOCR()
        ocr_parts: List[str] = []
        for idx in range(min(page_count, max_ocr_pages)):
            pix = doc[idx].get_pixmap(dpi=150)
            img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
            if pix.n == 4:
                img = img[:, :, :3]
            result, _ = ocr_engine(img)
            if result:
                ocr_parts.append("\n".join(line[1] for line in result if len(line) >= 2))
        doc.close()
        ocr_text = "\n".join(ocr_parts).strip()
        if ocr_text:
            return ocr_text, "ocr_fallback", page_count
    except Exception:
        doc.close()

    return combined, "none", page_count


def _classify_document(text: str) -> str:
    upper = text.upper()
    if "ENCUMBRANCE" in upper or "FORM 15" in upper or "FORM NO. 15" in upper:
        return "Encumbrance Certificate (EC)"
    if "SALE DEED" in upper or "CONVEYANCE" in upper or "VENDOR" in upper and "VENDEE" in upper:
        return "Sale Deed / Conveyance"
    if "PATTADAR" in upper or "ADANGAL" in upper or "1B" in upper:
        return "Revenue Record / 1B Adangal"
    return "Title / Legal Document"


def _match_known_village(text: str, villages_index: Dict[str, Any]) -> Optional[str]:
    lower_text = text.lower()
    for v_name in sorted(villages_index.keys(), key=len, reverse=True):
        if len(v_name) < 3:
            continue
        if re.search(rf"\b{re.escape(v_name.lower())}\b", lower_text):
            return v_name
    return None


def _parse_extent_acres(text: str) -> Optional[float]:
    acres_match = _ACRES_PATTERN.search(text)
    if acres_match:
        return round(float(acres_match.group(1)), 4)
    sqyds_match = _SQYDS_PATTERN.search(text)
    if sqyds_match:
        sqyds = float(sqyds_match.group(1).replace(",", ""))
        return round(sqyds / 4840.0, 4)
    cents_match = _CENTS_PATTERN.search(text)
    if cents_match:
        return round(float(cents_match.group(1)) / 100.0, 4)
    return None


def extract_document_fields(text: str, villages_index: Dict[str, Any]) -> Dict[str, Any]:
    survey_number = None
    for pat in _SURVEY_PATTERNS:
        m = pat.search(text)
        if m:
            survey_number = m.group(1).strip()
            break

    vm = _VILLAGE_PATTERN.search(text)
    village_name = None
    if vm:
        raw_village = vm.group(1).strip(" .,-")
        village_name = _match_known_village(raw_village, villages_index) or raw_village
    if not village_name:
        village_name = _match_known_village(text, villages_index)

    mandal_match = _MANDAL_PATTERN.search(text)
    district_match = _DISTRICT_PATTERN.search(text)
    lp_match = _LP_PATTERN.search(text)
    doc_match = _DOC_NO_PATTERN.search(text)

    return {
        "document_type": _classify_document(text),
        "village_name": village_name,
        "survey_number": survey_number,
        "mandal": mandal_match.group(1).strip(" .,-") if mandal_match else None,
        "district": district_match.group(1).strip(" .,-") if district_match else None,
        "extent_acres": _parse_extent_acres(text),
        "lp_number": lp_match.group(1).replace(" ", "") if lp_match else None,
        "document_number": doc_match.group(1).replace(" ", "") if doc_match else None,
    }


def verify_document_against_gis(
    pdf_bytes: bytes,
    filename: str,
    engine: RiskAssessmentEngine,
    override_village: Optional[str] = None,
    override_survey: Optional[str] = None,
    override_mandal: Optional[str] = None,
    override_district: Optional[str] = None,
) -> Tuple[Dict[str, Any], Optional[DueDiligenceResult]]:
    """
    Extract parcel identifiers from an EC or Sale Deed PDF and cross-verify
    against the VMRDA spatial & statutory due-diligence engine.
    """
    text, extraction_method, page_count = _extract_pdf_text(pdf_bytes)
    villages_index = engine.spatial_engine.data.get("villages", {})
    extracted = extract_document_fields(text, villages_index)

    target_village = (override_village or extracted.get("village_name") or "").strip()
    target_survey = (override_survey or extracted.get("survey_number") or "").strip()

    village_meta = villages_index.get(target_village, {}) if target_village else {}
    target_mandal = (override_mandal or extracted.get("mandal") or village_meta.get("mandal") or "Nakkapalle").strip()
    target_district = (override_district or extracted.get("district") or village_meta.get("district") or "Anakapalli").strip()

    discrepancies: List[Dict[str, str]] = []
    audit_result: Optional[DueDiligenceResult] = None

    if not target_village or not target_survey:
        discrepancies.append({
            "severity": "WARNING",
            "field": "Parcel Identifiers",
            "message": "Could not extract both Village Name and Survey Number from the PDF. Enter them manually to run GIS cross-verification.",
        })
        return {
            "filename": filename,
            "page_count": page_count,
            "extraction_method": extraction_method,
            "extracted": extracted,
            "text_preview": text[:400],
            "cross_check_status": "EXTRACTION_INCOMPLETE",
            "discrepancies": discrepancies,
            "audit_result": None,
        }, None

    query = DueDiligenceQuery(
        village_name=target_village,
        survey_number=target_survey,
        mandal=target_mandal,
        district=target_district,
    )
    audit_result = engine.run_due_diligence(query)

    # 1. Section 22A conflict
    if audit_result.title_legal.section_22a_prohibited:
        discrepancies.append({
            "severity": "CRITICAL",
            "field": "Section 22A Prohibition",
            "message": "Document references a parcel listed under Section 22A AP Registration Prohibited Property. Transfer/registration is barred.",
        })

    # 2. Extent comparison
    doc_extent = extracted.get("extent_acres")
    gis_extent = audit_result.title_legal.extent_acres
    if doc_extent and gis_extent and gis_extent > 0:
        pct_diff = abs(doc_extent - gis_extent) / gis_extent
        if pct_diff > 0.10:
            discrepancies.append({
                "severity": "WARNING",
                "field": "Land Extent",
                "message": f"Document extent ({doc_extent:.2f} ac) differs from GIS/registry extent ({gis_extent:.2f} ac) by {pct_diff * 100:.0f}%.",
            })

    # 3. Layout LP comparison
    doc_lp = extracted.get("lp_number")
    gis_lp = audit_result.layout.lp_number
    if audit_result.layout.is_unauthorized_list:
        discrepancies.append({
            "severity": "CRITICAL",
            "field": "Layout Sanction",
            "message": "Parcel falls inside an unauthorized layout notification; verify VMRDA LRS regularisation.",
        })
    elif doc_lp and gis_lp and doc_lp != gis_lp:
        discrepancies.append({
            "severity": "WARNING",
            "field": "LP Number",
            "message": f"Document cites LP {doc_lp}, which does not match indexed LP {gis_lp}.",
        })

    # 4. Environmental / Road widening flags
    if audit_result.terrain_flood.in_30m_buffer:
        discrepancies.append({
            "severity": "WARNING",
            "field": "30m Waterbody Buffer",
            "message": "Parcel intersects a 30m waterbody/canal buffer zone.",
        })
    if audit_result.zoning.road_widening_m and audit_result.zoning.road_widening_m > 0:
        discrepancies.append({
            "severity": "WARNING",
            "field": "Road Widening",
            "message": f"Parcel is affected by a {audit_result.zoning.road_widening_m}m proposed road widening corridor.",
        })

    has_critical = any(d["severity"] == "CRITICAL" for d in discrepancies)
    has_warning = any(d["severity"] == "WARNING" for d in discrepancies)
    status = "CRITICAL_CONFLICT" if has_critical else "DISCREPANCY_FOUND" if has_warning else "MATCHED_CLEAR"

    return {
        "filename": filename,
        "page_count": page_count,
        "extraction_method": extraction_method,
        "extracted": extracted,
        "text_preview": text[:400],
        "cross_check_status": status,
        "discrepancies": discrepancies,
        "audit_result": audit_result.model_dump(),
    }, audit_result
