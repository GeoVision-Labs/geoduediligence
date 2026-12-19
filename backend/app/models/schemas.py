from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any


class DueDiligenceQuery(BaseModel):
    district: str = Field(default="Anakapalli", description="District name (Part 1: Anakapalli)")
    mandal: Optional[str] = Field(default="Nakkapalle", description="Mandal name (e.g. Nakkapalle, Payakaraopeta, S.Rayavaram)")
    village_name: str = Field(..., description="Target Part 1 village name (e.g. Nakkapalle, Kagitha, G.Jagannadhapuram)")
    survey_number: str = Field(..., description="Survey / Parcel Number (e.g. S244, 85, 184)")
    purpose: Optional[str] = Field(default="Commercial / Residential Development", description="Buyer's intended land use")


class ZoningDetails(BaseModel):
    zone_code: str
    zone_name: str
    permitted_uses: List[str]
    restricted_uses: List[str]
    road_widening_reservation: str
    road_widening_m: Optional[int] = 0
    master_plan_reference: str = "VMRDA Master Plan 2041 (Part 1)"
    zoning_risk_score: float  # 0 - 100
    risk_level: str  # Low, Moderate, High, Critical
    zoning_breakdown: Optional[List[Dict[str, Any]]] = None
    restricted_zones: Optional[List[str]] = None
    railway_distance_m: Optional[float] = None


class LegalTitleDetails(BaseModel):
    pattadar_name: str
    anubhavadar_name: str
    khata_number: str
    extent_acres: float
    land_nature: str  # Patta, Government Assigned, D-Form, Poramboke, Waqf, Inam
    section_22a_prohibited: bool
    title_dispute_flag: bool
    source_portal: str = "AP MeeBhoomi / Webland Revenue Record"
    title_risk_score: float
    risk_level: str
    provenance: Optional[str] = Field(default="VERIFIED_RECORD", description="Data provenance: LIVE_SCRAPER, CACHE_HIT, or BASELINE_FALLBACK")
    latency_ms: Optional[float] = Field(default=0.0, description="Query retrieval latency in milliseconds")


class LayoutLegitimacyDetails(BaseModel):
    lp_number: Optional[str]
    approval_year: Optional[int]
    layout_status: str
    is_unauthorized_list: bool
    lrs_eligible: bool
    civic_utility_clearance: str
    layout_risk_score: float
    risk_level: str


class FloodTerrainDetails(BaseModel):
    elevation_meters: float
    slope_percentage: float
    catchment_drainage_type: str
    topographic_wetness_index: float
    distance_to_waterbody_meters: float
    flood_hazard_category: str
    climate_risk_score: float
    risk_level: str
    crz_applicable: Optional[bool] = False
    crz_zone: Optional[str] = "Outside CRZ"
    distance_to_coast_meters: Optional[float] = None
    in_9m_buffer: Optional[bool] = False
    in_30m_buffer: Optional[bool] = False


class DueDiligenceResult(BaseModel):
    report_id: str
    generated_at: str
    target_parcel: Dict[str, Any]
    overall_risk_score: float  # 0 - 100
    overall_risk_grade: str  # A+, A, B, C, D, F
    risk_status: str
    red_flag_alerts: List[str]
    positive_indicators: List[str]
    zoning: ZoningDetails
    title_legal: LegalTitleDetails
    layout: LayoutLegitimacyDetails
    terrain_flood: FloodTerrainDetails
    coordinates: Dict[str, float]
    parcel_geometry: Optional[Dict[str, Any]] = None
    area_impact: Optional[Dict[str, Any]] = None
    recommended_next_step: Optional[str] = None
    summary_verdict: str
    report_hash: str = Field(..., description="Cryptographic SHA-256 digest of the audit payload")
    verification_url: str = Field(..., description="Public digital certificate verification URL")
