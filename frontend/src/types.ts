export interface AuditResult {
  village: string;
  mandal: string;
  district: string;
  survey_number: string;
  extent_acres?: number;
  market_value_inr?: number;
  report_id: string;
  timestamp: string;
  execution_time_ms: number;
  risk_grade: 'A' | 'B' | 'C' | 'F';
  composite_risk_score: number;
  executive_summary: string;
  ltv_cap_pct: number;
  legal_status: 'CLEAR' | 'PROHIBITED' | 'CONDITIONAL';
  /** True when the interface is showing locally generated sample data. */
  is_demo?: boolean;
  pillars: {
    master_plan: {
      zone: string;
      code: string;
      permissible: boolean;
      road_widening_m?: number;
      fsi: number;
      compliance_notes: string;
      restricted_zones?: string[];
      railway_distance_m?: number;
    };
    prohibited_22a: {
      is_prohibited: boolean;
      sub_category?: string;
      notification_ref?: string;
      assigned_land: boolean;
      risk_score: number;
    };
    layout_sanction: {
      is_approved: boolean;
      lp_number?: string;
      unauthorized_flag: boolean;
      open_space_mortgaged: boolean;
      approval_year?: number;
    };
    environmental: {
      crz_applicable: boolean;
      crz_zone?: string;
      waterbody_30m_buffer: boolean;
      waterbody_distance_m: number;
      slope_elevation_m: number;
      buffer_violation: boolean;
    };
  };
  critical_violations: string[];
  recommended_conditions: string[];
  b2b_underwriting?: {
    eligible_loan_inr: number;
    max_ltv: number;
    suggested_interest_rate_pct: number;
    title_insurance_required: boolean;
    dscr_hurdle: number;
  };
  scraper_telemetry?: {
    source: string;
    provenance: 'LIVE_SCRAPER' | 'CACHE_HIT' | 'REGISTRY_SYNC';
    scraped_at: string;
    meebhoomi_1b_matched: boolean;
    latency_ms: number;
    sha256_hash: string;
  };
  coordinates?: {
    latitude: number;
    longitude: number;
  };
  geometry?: any;
}

export interface VillageSummary {
  name: string;
  mandal: string;
  district: string;
  parcel_count: number;
  lat: number;
  lng: number;
}

export type BasemapMode = 'satellite' | 'street' | 'osm' | 'topo' | 'canvas';
