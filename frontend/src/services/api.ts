import { AuditResult, VillageSummary } from '../types';

const API_BASE = '/api/v1';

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

    const rawGrade = String(data.overall_risk_grade || 'A').replace('+', '');
    const grade = (['A', 'B', 'C', 'F'].includes(rawGrade) ? rawGrade : rawGrade === 'D' ? 'C' : 'A') as 'A' | 'B' | 'C' | 'F';
    const ltv = grade === 'A' ? 75 : grade === 'B' ? 60 : grade === 'C' ? 40 : 0;

    return {
      village: data.target_parcel?.village_name || data.target_parcel?.village || village,
      mandal: data.target_parcel?.mandal || mandal || 'Nakkapalle',
      district: data.target_parcel?.district || district || 'Anakapalli',
      survey_number: data.target_parcel?.survey_number || surveyNumber,
      extent_acres: data.title_legal?.extent_acres ?? null,
      report_id: data.report_id,
      timestamp: data.generated_at,
      execution_time_ms: data.title_legal?.latency_ms ?? null,
      risk_grade: grade,
      composite_risk_score: Math.round(data.overall_risk_score || 0),
      executive_summary: data.summary_verdict,
      ltv_cap_pct: ltv,
      legal_status: data.title_legal?.section_22a_prohibited ? 'PROHIBITED' : grade === 'C' || grade === 'B' ? 'CONDITIONAL' : 'CLEAR',
      pillars: {
        master_plan: {
          zone: data.zoning?.zone_name || 'Agricultural Use Zone',
          code: data.zoning?.zone_code || 'AG-1',
          permissible: (data.zoning?.zoning_risk_score || 0) <= 60,
          road_widening_m: data.zoning?.road_widening_m ?? null,
          fsi: data.zoning?.fsi ?? null,
          compliance_notes: data.zoning?.road_widening_reservation || data.zoning?.master_plan_reference || 'VMRDA Master Plan 2041 (Part 1)',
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
            (data.terrain_flood?.distance_to_waterbody_meters != null && data.terrain_flood.distance_to_waterbody_meters < 30),
          waterbody_distance_m: data.terrain_flood?.distance_to_waterbody_meters ?? null,
          slope_elevation_m: data.terrain_flood?.elevation_meters ?? null,
          buffer_violation:
            Boolean(data.terrain_flood?.in_30m_buffer) ||
            (data.terrain_flood?.distance_to_waterbody_meters != null && data.terrain_flood.distance_to_waterbody_meters < 30),
        },
      },
      critical_violations: data.red_flag_alerts || [],
      recommended_conditions: data.positive_indicators || [],
      coordinates: data.coordinates,
      geometry: data.parcel_geometry,
      scraper_telemetry: {
        source: data.title_legal?.source_portal ?? null,
        provenance: (data.title_legal?.provenance ?? 'UNAVAILABLE') as NonNullable<AuditResult['scraper_telemetry']>['provenance'],
        scraped_at: data.generated_at,
        meebhoomi_1b_matched: data.title_legal?.meebhoomi_1b_matched ?? null,
        latency_ms: data.title_legal?.latency_ms ?? null,
        sha256_hash: data.report_hash ?? null,
      },
    };
  },

  getPdfReportUrl(reportId: string): string {
    return `${API_BASE}/report/download/${encodeURIComponent(reportId)}`;
  },
};
