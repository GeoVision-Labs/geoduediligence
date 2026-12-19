import { AuditResult, VillageSummary } from '../types';

const API_BASE = '/api/v1';

export interface BatchJobResult {
  case_ref: string;
  borrower_name: string;
  decision: string;
  risk_grade: string;
  composite_risk_score: number;
  collateral_valuation?: {
    max_sanctionable_loan_amount_inr: number;
    max_recommended_ltv_pct: number;
  };
}

export interface BatchJobStatus {
  batch_id: string;
  org_id?: string;
  batch_title: string;
  status: string;
  total_records: number;
  processed_records: number;
  approved_count: number;
  conditional_count: number;
  rejected_count: number;
  total_requested_amount_inr: number;
  total_recommended_sanction_inr: number;
  created_at: string;
  completed_at?: string | null;
  results?: BatchJobResult[] | null;
  export_csv_url?: string | null;
}

async function parseApiError(res: Response, fallback: string): Promise<Error> {
  try {
    const body = await res.json();
    const detail = body?.detail || body?.message;
    if (typeof detail === 'string' && detail.trim()) {
      return new Error(detail);
    }
  } catch {
    // Ignore non-JSON error responses and fall back to status text.
  }
  return new Error(`${fallback}: ${res.status} ${res.statusText}`.trim());
}

export interface DocumentDiscrepancy {
  severity: 'CRITICAL' | 'WARNING';
  field: string;
  message: string;
}

export interface DocumentVerifyResponse {
  filename: string;
  page_count: number;
  extraction_method: 'pdf_text' | 'ocr_fallback' | 'none';
  extracted: {
    document_type: string;
    village_name?: string | null;
    survey_number?: string | null;
    mandal?: string | null;
    district?: string | null;
    extent_acres?: number | null;
    lp_number?: string | null;
    document_number?: string | null;
  };
  text_preview: string;
  cross_check_status:
    | 'MATCHED_CLEAR'
    | 'DISCREPANCY_FOUND'
    | 'CRITICAL_CONFLICT'
    | 'EXTRACTION_INCOMPLETE';
  discrepancies: DocumentDiscrepancy[];
  audit_result: AuditResult | null;
}

function mapBackendResultToAuditResult(
  data: any,
  fallbackVillage = '',
  fallbackSurvey = '',
  fallbackMandal = 'Nakkapalle',
  fallbackDistrict = 'Anakapalli'
): AuditResult {
  const rawGrade = String(data.overall_risk_grade || 'A').replace('+', '');
  const grade = (['A', 'B', 'C', 'F'].includes(rawGrade) ? rawGrade : rawGrade === 'D' ? 'C' : 'A') as
    | 'A'
    | 'B'
    | 'C'
    | 'F';
  const ltv = grade === 'A' ? 75 : grade === 'B' ? 60 : grade === 'C' ? 40 : 0;

  return {
    village: data.target_parcel?.village_name || data.target_parcel?.village || fallbackVillage,
    mandal: data.target_parcel?.mandal || fallbackMandal,
    district: data.target_parcel?.district || fallbackDistrict,
    survey_number: data.target_parcel?.survey_number || fallbackSurvey,
    extent_acres: data.title_legal?.extent_acres ?? null,
    report_id: data.report_id,
    timestamp: data.generated_at,
    execution_time_ms: data.title_legal?.latency_ms ?? null,
    risk_grade: grade,
    composite_risk_score: Math.round(data.overall_risk_score || 0),
    executive_summary: data.summary_verdict,
    ltv_cap_pct: ltv,
    legal_status: data.title_legal?.section_22a_prohibited
      ? 'PROHIBITED'
      : grade === 'C' || grade === 'B'
        ? 'CONDITIONAL'
        : 'CLEAR',
    pillars: {
      master_plan: {
        zone: data.zoning?.zone_name || 'Agricultural Use Zone',
        code: data.zoning?.zone_code || 'AG-1',
        permissible: (data.zoning?.zoning_risk_score || 0) <= 60,
        road_widening_m: data.zoning?.road_widening_m ?? null,
        fsi: data.zoning?.fsi ?? null,
        compliance_notes:
          data.zoning?.road_widening_reservation ||
          data.zoning?.master_plan_reference ||
          'VMRDA Master Plan 2041 (Part 1)',
        restricted_zones: data.zoning?.restricted_zones || [],
        railway_distance_m: data.zoning?.railway_distance_m ?? null,
      },
      prohibited_22a: {
        is_prohibited: data.title_legal?.section_22a_prohibited || false,
        assigned_land: data.title_legal?.land_nature?.toLowerCase().includes('assigned') || false,
        risk_score: data.title_legal?.title_risk_score || 0,
      },
      layout_sanction: {
        is_approved: !data.layout?.is_unauthorized_list,
        lp_number: data.layout?.lp_number,
        unauthorized_flag: data.layout?.is_unauthorized_list || false,
        open_space_mortgaged: !!data.layout?.lp_number,
      },
      environmental: {
        crz_applicable: Boolean(data.terrain_flood?.crz_applicable),
        crz_zone: data.terrain_flood?.crz_zone ?? undefined,
        waterbody_30m_buffer:
          Boolean(data.terrain_flood?.in_30m_buffer) ||
          (data.terrain_flood?.distance_to_waterbody_meters != null &&
            data.terrain_flood.distance_to_waterbody_meters < 30),
        waterbody_distance_m: data.terrain_flood?.distance_to_waterbody_meters ?? null,
        slope_elevation_m: data.terrain_flood?.elevation_meters ?? null,
        buffer_violation:
          Boolean(data.terrain_flood?.in_30m_buffer) ||
          (data.terrain_flood?.distance_to_waterbody_meters != null &&
            data.terrain_flood.distance_to_waterbody_meters < 30),
      },
    },
    critical_violations: data.red_flag_alerts || [],
    recommended_conditions: data.positive_indicators || [],
    recommended_next_step: data.recommended_next_step ?? null,
    area_impact: data.area_impact ?? null,
    coordinates: data.coordinates,
    geometry: data.parcel_geometry,
    scraper_telemetry: {
      source: data.title_legal?.source_portal ?? null,
      provenance: (data.title_legal?.provenance ?? 'UNAVAILABLE') as NonNullable<
        AuditResult['scraper_telemetry']
      >['provenance'],
      scraped_at: data.generated_at,
      meebhoomi_1b_matched: data.title_legal?.meebhoomi_1b_matched ?? null,
      latency_ms: data.title_legal?.latency_ms ?? null,
      sha256_hash: data.report_hash ?? null,
    },
  };
}

export const api = {
  async getVillages(): Promise<VillageSummary[]> {
    const res = await fetch(`${API_BASE}/villages`);
    if (!res.ok) throw new Error(`Failed to fetch villages: ${res.statusText}`);
    const data = await res.json();
    return data.map((v: any) => ({
      name: v.village_name || v.name,
      mandal: v.mandal || 'Nakkapalle',
      district: v.district || 'Anakapalli',
      parcel_count: v.parcel_count || v.total_surveys || 100,
      lat: v.lat || 17.435,
      lng: v.lng || 82.685,
    }));
  },

  async auditParcel(village: string, surveyNumber: string, mandal?: string, district?: string): Promise<AuditResult> {
    const res = await fetch(`${API_BASE}/verify`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        village_name: village,
        survey_number: surveyNumber,
        mandal: mandal || 'Nakkapalle',
        district: district || 'Anakapalli',
      }),
    });
    if (!res.ok) {
      throw new Error(`Audit request failed: ${res.statusText}`);
    }
    const data = await res.json();
    return mapBackendResultToAuditResult(data, village, surveyNumber, mandal, district);
  },

  async verifyDocumentPdf(
    file: File,
    overrides?: { village_name?: string; survey_number?: string; mandal?: string; district?: string }
  ): Promise<DocumentVerifyResponse> {
    const formData = new FormData();
    formData.append('file', file);
    if (overrides?.village_name?.trim()) formData.append('village_name', overrides.village_name.trim());
    if (overrides?.survey_number?.trim()) formData.append('survey_number', overrides.survey_number.trim());
    if (overrides?.mandal?.trim()) formData.append('mandal', overrides.mandal.trim());
    if (overrides?.district?.trim()) formData.append('district', overrides.district.trim());

    const res = await fetch(`${API_BASE}/document/verify-pdf`, {
      method: 'POST',
      body: formData,
    });
    if (!res.ok) {
      throw await parseApiError(res, 'Document verification failed');
    }
    const raw = await res.json();
    return {
      ...raw,
      audit_result: raw.audit_result
        ? mapBackendResultToAuditResult(
            raw.audit_result,
            overrides?.village_name || raw.extracted?.village_name || '',
            overrides?.survey_number || raw.extracted?.survey_number || ''
          )
        : null,
    };
  },

  getPdfReportUrl(reportId: string): string {
    return `${API_BASE}/report/download/${encodeURIComponent(reportId)}`;
  },

  async downloadPdfReport(reportId: string): Promise<Blob> {
    const res = await fetch(`${API_BASE}/report/download/${encodeURIComponent(reportId)}`);
    if (!res.ok) {
      throw await parseApiError(res, 'PDF report download failed');
    }
    return res.blob();
  },

  async batchUploadCsv(file: File, batchTitle: string, apiKey: string): Promise<BatchJobStatus> {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('batch_title', batchTitle);

    const res = await fetch(`${API_BASE}/b2b/batch-upload-csv`, {
      method: 'POST',
      headers: { 'X-API-Key': apiKey },
      body: formData,
    });
    if (!res.ok) {
      throw await parseApiError(res, 'Batch CSV upload failed');
    }
    return res.json();
  },

  async batchUnderwriteSample(apiKey: string): Promise<BatchJobStatus> {
    const payload = {
      batch_title: 'VMRDA Part-1 Benchmark Sample (5 Parcels)',
      items: [
        {
          case_ref: 'GDD-SMP-001',
          applicant_name: 'Benchmark Parcel 1',
          loan_amount_inr: 25000000,
          district: 'Anakapalli',
          mandal: 'Nakkapalle',
          village_name: 'Kagitha',
          survey_number: '69',
          extent_acres: 1.5,
        },
        {
          case_ref: 'GDD-SMP-002',
          applicant_name: 'Benchmark Parcel 2',
          loan_amount_inr: 18000000,
          district: 'Anakapalli',
          mandal: 'Nakkapalle',
          village_name: 'Nakkapalle',
          survey_number: '8',
          extent_acres: 2.0,
        },
        {
          case_ref: 'GDD-SMP-003',
          applicant_name: 'Benchmark Parcel 3',
          loan_amount_inr: 32000000,
          district: 'Anakapalli',
          mandal: 'Nakkapalle',
          village_name: 'G.Jagannadhapuram',
          survey_number: 'S184',
          extent_acres: 3.1,
        },
        {
          case_ref: 'GDD-SMP-004',
          applicant_name: 'Benchmark Parcel 4',
          loan_amount_inr: 15000000,
          district: 'Anakapalli',
          mandal: 'Nakkapalle',
          village_name: 'Kagitha',
          survey_number: 'S1401',
          extent_acres: 1.25,
        },
        {
          case_ref: 'GDD-SMP-005',
          applicant_name: 'Benchmark Parcel 5',
          loan_amount_inr: 22000000,
          district: 'Anakapalli',
          mandal: 'Nakkapalle',
          village_name: 'Devavaram',
          survey_number: '98',
          extent_acres: 1.8,
        },
      ],
    };

    const res = await fetch(`${API_BASE}/b2b/batch-underwrite`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-API-Key': apiKey,
      },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      throw await parseApiError(res, 'Batch sample underwriting failed');
    }
    return res.json();
  },

  async getBatchStatus(batchId: string, apiKey: string): Promise<BatchJobStatus> {
    const res = await fetch(`${API_BASE}/b2b/batch-status/${encodeURIComponent(batchId)}`, {
      headers: { 'X-API-Key': apiKey },
    });
    if (!res.ok) {
      throw await parseApiError(res, 'Failed to fetch batch status');
    }
    return res.json();
  },

  async exportBatchCsv(batchId: string, apiKey: string): Promise<Blob> {
    const res = await fetch(`${API_BASE}/b2b/batch-export/${encodeURIComponent(batchId)}`, {
      headers: { 'X-API-Key': apiKey },
    });
    if (!res.ok) {
      throw await parseApiError(res, 'Batch CSV export failed');
    }
    return res.blob();
  },
};
