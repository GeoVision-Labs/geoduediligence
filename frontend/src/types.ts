export interface AuditResult {
  village: string;
  mandal: string;
  district: string;
  survey_number: string;
  extent_acres?: number | null;
  market_value_inr?: number | null;
  report_id: string;
  timestamp: string;
  execution_time_ms?: number | null;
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
      road_widening_m?: number | null;
      fsi?: number | null;
      compliance_notes: string;
      restricted_zones?: string[];
      railway_distance_m?: number | null;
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
      waterbody_distance_m?: number | null;
      slope_elevation_m?: number | null;
      buffer_violation: boolean;
    };
  };
  title_checks?: {
    assigned_land?: boolean | null;
    endowment_wakf?: boolean | null;
    cjfs_patta?: boolean | null;
  };
  critical_violations: string[];
  recommended_conditions: string[];
  recommended_next_step?: string | null;
  area_impact?: {
    gross_area_sqyds: number;
    road_widening_overlap_sqyds: number;
    water_buffer_overlap_sqyds: number;
    restricted_overlap_sqyds: number;
    total_affected_sqyds: number;
    net_buildable_sqyds: number;
    net_buildable_acres: number;
    net_buildable_pct: number;
  } | null;
  b2b_underwriting?: {
    eligible_loan_inr: number;
    max_ltv: number;
    suggested_interest_rate_pct: number;
    title_insurance_required: boolean;
    dscr_hurdle: number;
  };
  scraper_telemetry?: {
    source?: string | null;
    provenance: 'LIVE_SCRAPER' | 'CACHE_HIT' | 'BASELINE_FALLBACK' | 'BASELINE_SNAPSHOT' | 'UNAVAILABLE';
    scraped_at: string;
    meebhoomi_1b_matched?: boolean | null;
    latency_ms?: number | null;
    sha256_hash?: string | null;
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
