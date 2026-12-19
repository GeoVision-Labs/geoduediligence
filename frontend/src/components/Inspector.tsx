import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  Building,
  Calculator,
  CheckCircle,
  ChevronDown,
  Cpu,
  Download,
  FileText,
  MapPin,
  ShieldAlert,
  Waves,
} from 'lucide-react';
import { AuditResult } from '../types';
import { api } from '../services/api';

export type MapLayerKey =
  | 'cadastral'
  | 'zoning'
  | 'prohibited'
  | 'waterbody'
  | 'roads'
  | 'boundaries';

interface InspectorProps {
  auditResult: AuditResult | null;
  onAuditScenario: (village: string, survey: string) => void;
  onOpenLoanSimulator: () => void;
  isLoading?: boolean;
  auditError?: string | null;
  onRetry?: () => void;
  onFocusMapLayer?: (layer?: MapLayerKey) => void;
  isOpen?: boolean;
  onClose?: () => void;
}

type PillarStatus = 'Pass' | 'Flag' | 'Prohibited' | 'Not Checked';
type PillarKey = 'zoning' | 'sec22a' | 'layout' | 'environment';

const getProvenanceLabel = (auditResult: AuditResult): string => {
  if (auditResult.is_demo) return 'Sample audit';
  const provenance = auditResult.scraper_telemetry?.provenance as string | undefined;
  switch (provenance) {
    case 'LIVE_SCRAPER':
      return 'Live portal query';
    case 'CACHE_HIT':
      return 'Cached snapshot';
    case 'BASELINE_FALLBACK':
    case 'BASELINE_SNAPSHOT':
      return 'Baseline dataset extract';
    case 'UNAVAILABLE':
    default:
      return 'Source unverified';
  }
};

const formatAuditTimestamp = (timestamp?: string): string => {
  if (!timestamp) return 'Timestamp unavailable';
  const parsed = new Date(timestamp);
  if (Number.isNaN(parsed.getTime())) return timestamp;
  return parsed.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
};

const getRecommendedNextStep = (auditResult: AuditResult): string => {
  if (auditResult.recommended_next_step && auditResult.recommended_next_step.trim()) {
    return auditResult.recommended_next_step.trim();
  }
  if (auditResult.pillars?.prohibited_22a?.is_prohibited) {
    return 'Acquisition barred under Section 22A; verify gazette exclusion or reject parcel.';
  }
  if (auditResult.pillars?.layout_sanction?.unauthorized_flag) {
    return 'Verify VMRDA LRS regularisation eligibility before proceeding.';
  }
  if (auditResult.pillars?.environmental?.waterbody_30m_buffer) {
    return 'Verify 30m irrigation buffer setback on site.';
  }
  if (auditResult.legal_status === 'CONDITIONAL') {
    return 'Confirm zoning conversion / setback compliance with VMRDA.';
  }
  return 'Proceed with standard title deed and encumbrance certificate verification.';
};

const SQ_YARDS_PER_ACRE = 4840;

const CORRIDOR_MARKET_RATES_PER_ACRE: Record<string, number> = {
  anandapuram: 16_000_000,
  tarluvada: 16_000_000,
  gambheeram: 19_000_000,
  madhurawada: 32_000_000,
  bhogapuram: 14_000_000,
  atchutapuram: 11_000_000,
  paravada: 12_000_000,
  pendurthi: 17_500_000,
  nakkapalle: 9_500_000,
  kagitha: 9_000_000,
  'g.jagannadhapuram': 8_500_000,
  payakaraopeta: 9_000_000,
  's.rayavaram': 8_500_000,
  darlapudi: 8_500_000,
  default: 8_500_000,
};

const ZONE_MULTIPLIERS: Record<string, number> = {
  'R-1': 1.0,
  MUZ: 1.15,
  'C-1': 1.3,
  'AG-1': 0.65,
  'GZ-1': 0.25,
  'WZ-1': 0.1,
};

const getBenchmarkRatePerSqYard = (
  villageName?: string,
  mandalName?: string,
  zoneCode?: string
): number => {
  const vKey = (villageName || '').trim().toLowerCase();
  const mKey = (mandalName || '').trim().toLowerCase();
  const basePerAcre =
    CORRIDOR_MARKET_RATES_PER_ACRE[vKey] ??
    CORRIDOR_MARKET_RATES_PER_ACRE[mKey] ??
    CORRIDOR_MARKET_RATES_PER_ACRE.default;
  const zKey = (zoneCode || '').trim().toUpperCase();
  const multiplier = ZONE_MULTIPLIERS[zKey] ?? 1.0;
  const perSqYard = (basePerAcre * multiplier) / SQ_YARDS_PER_ACRE;
  return Math.min(50000, Math.max(500, Math.round(perSqYard / 250) * 250));
};

const formatTriStateCheck = (value?: boolean | null): string => {
  if (value === null || value === undefined) return 'Not checked in extract';
  return value ? 'Flagged' : 'Not flagged';
};

const PILLAR_STATUS_STYLES: Record<PillarStatus, string> = {
  Pass: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30',
  Flag: 'bg-amber-500/10 text-amber-300 border-amber-500/30',
  Prohibited: 'bg-rose-500/10 text-rose-300 border-rose-500/30',
  'Not Checked': 'bg-slate-800 text-slate-300 border-slate-700',
};

export const Inspector: React.FC<InspectorProps> = ({
  auditResult,
  onAuditScenario,
  onOpenLoanSimulator,
  isLoading = false,
  auditError = null,
  onRetry,
  onFocusMapLayer,
  onClose,
}) => {
  const [activeTab, setActiveTab] = useState<'summary' | 'loan' | 'details'>('summary');
  const [expandedRules, setExpandedRules] = useState<Partial<Record<PillarKey, boolean>>>({});
  const [isDownloadingPdf, setIsDownloadingPdf] = useState(false);
  const [pdfError, setPdfError] = useState<string | null>(null);

  // Loan calculator state inside Underwriting tab
  const [landAreaYards, setLandAreaYards] = useState<number>(1200);
  const [ratePerSqYard, setRatePerSqYard] = useState<number>(18500);
  const [ltvPercent, setLtvPercent] = useState<number>(65);
  const [tenureYears] = useState<number>(15);
  const [interestRate] = useState<number>(8.85);

  useEffect(() => {
    if (!auditResult) return;
    const rawYards =
      auditResult.area_impact?.net_buildable_sqyds != null &&
      auditResult.area_impact.net_buildable_sqyds > 0
        ? auditResult.area_impact.net_buildable_sqyds
        : auditResult.extent_acres != null && auditResult.extent_acres > 0
          ? auditResult.extent_acres * SQ_YARDS_PER_ACRE
          : null;
    if (rawYards != null) {
      setLandAreaYards(Math.min(10000, Math.max(200, Math.round(rawYards))));
    }
    setRatePerSqYard(
      getBenchmarkRatePerSqYard(
        auditResult.village,
        auditResult.mandal,
        auditResult.pillars?.master_plan?.code
      )
    );
    if (typeof auditResult.ltv_cap_pct === 'number' && !Number.isNaN(auditResult.ltv_cap_pct)) {
      setLtvPercent(Math.min(80, Math.max(10, Math.round(auditResult.ltv_cap_pct))));
    }
    setExpandedRules({});
    setPdfError(null);
  }, [auditResult]);

  const handleDownloadPdf = async () => {
    if (!auditResult?.report_id || auditResult.is_demo || isDownloadingPdf) return;
    setIsDownloadingPdf(true);
    setPdfError(null);
    try {
      const blob = await api.downloadPdfReport(auditResult.report_id);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `Due_Diligence_Report_${auditResult.report_id}.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Unable to download PDF report.';
      setPdfError(message);
    } finally {
      setIsDownloadingPdf(false);
    }
  };

  const toggleRule = (key: PillarKey) => {
    setExpandedRules((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const totalCollateralValue = landAreaYards * ratePerSqYard;
  const eligibleLoan = (totalCollateralValue * ltvPercent) / 100;
  const monthlyRate = interestRate / 12 / 100;
  const totalMonths = tenureYears * 12;
  const monthlyEMI =
    (eligibleLoan * monthlyRate * Math.pow(1 + monthlyRate, totalMonths)) /
    (Math.pow(1 + monthlyRate, totalMonths) - 1);

  const errorCard =
    auditError && !isLoading ? (
      <div
        role="alert"
        className="mb-4 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3.5 text-xs text-rose-100"
      >
        <div className="flex items-start gap-2.5">
          <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
          <div className="flex-1 min-w-0">
            <div className="font-semibold text-sm text-rose-200">
              Parcel review request failed
            </div>
            <p className="mt-1 text-xs text-rose-200/90 leading-relaxed break-words">
              {auditError}
            </p>
            {onRetry && (
              <button
                type="button"
                onClick={onRetry}
                className="mt-2.5 inline-flex items-center px-3 py-1.5 rounded-md border border-rose-400/40 bg-rose-500/20 hover:bg-rose-500/30 text-xs font-semibold text-rose-100 transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
              >
                Retry
              </button>
            )}
          </div>
        </div>
      </div>
    ) : null;

  if (!auditResult) {
    return (
      <div className="h-full flex flex-col bg-slate-950 border-l border-slate-800/80 overflow-y-auto p-5">
        {errorCard}

        {/* Institutional Overview Header */}
        <div className="mb-6">
          <div className="flex items-center gap-2 mb-1.5">
            <span className="w-2 h-2 rounded-full bg-sky-400"></span>
            <span className="text-xs font-semibold text-sky-400">
              Regional Market Intelligence
            </span>
          </div>
          <h2 className="text-lg font-bold text-white tracking-tight">
            VMRDA 2041 Full Region Coverage
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Automated statutory due diligence across all 6 sheets of VMR Master Plan 2041 (7,328 km² across Visakhapatnam, Anakapalli &amp; Vizianagaram).
          </p>
        </div>

        {/* 4 Regional KPI Cards */}
        <div className="grid grid-cols-2 gap-2.5 mb-6">
          <div className="bg-slate-900/80 border border-slate-800 rounded-lg p-3">
            <div className="text-xs font-semibold text-slate-400">Sheet Scope</div>
            <div className="text-base font-bold text-white mt-1">All 6 Sheets (P1–P6)</div>
            <div className="text-xs text-slate-400 mt-0.5">7,328 km² Metropolitan Region</div>
          </div>

          <div className="bg-slate-900/80 border border-slate-800 rounded-lg p-3">
            <div className="text-xs font-semibold text-slate-400">Indexed Cadastre</div>
            <div className="text-base font-bold text-sky-400 mt-1">155,000+ Parcels</div>
            <div className="text-xs text-slate-400 mt-0.5">Deduplicated Multi-Sheet Index</div>
          </div>

          <div className="bg-slate-900/80 border border-slate-800 rounded-lg p-3">
            <div className="text-xs font-semibold text-slate-400">Geospatial Layers</div>
            <div className="text-base font-bold text-emerald-400 mt-1">6 Planning Layers</div>
            <div className="text-xs text-slate-400 mt-0.5">Zoning, CRZ, Roads &amp; Rail</div>
          </div>

          <div className="bg-slate-900/80 border border-slate-800 rounded-lg p-3">
            <div className="text-xs font-semibold text-slate-400">Spatial Index</div>
            <div className="text-base font-bold text-indigo-400 mt-1">EPSG:32644</div>
            <div className="text-xs text-slate-400 mt-0.5">Metric STRtree Engine</div>
          </div>
        </div>

        {/* Sample Parcels */}
        <div className="mb-6">
          <div className="text-xs font-semibold text-slate-300 mb-2.5">
            Sample Parcels (VMRDA 2041)
          </div>

          <div className="flex flex-col gap-2">
            <button
              type="button"
              onClick={() => onAuditScenario('Kagitha', '69')}
              className="text-left bg-slate-900/60 hover:bg-slate-800/80 border border-slate-800 hover:border-emerald-500/40 rounded-lg p-3 transition group focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-sm text-white group-hover:text-emerald-400 transition">
                  Kagitha, Survey No. 69
                </span>
                <span className="px-2 py-0.5 rounded text-xs font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 shrink-0">
                  Grade A • Clean R-1
                </span>
              </div>
              <p className="text-xs text-slate-400 mt-1">
                Residential Use Zone (R-1), clear of 30m water buffers, CRZ, and road widening corridors.
              </p>
            </button>

            <button
              type="button"
              onClick={() => onAuditScenario('Nakkapalle', '8')}
              className="text-left bg-slate-900/60 hover:bg-slate-800/80 border border-slate-800 hover:border-rose-500/40 rounded-lg p-3 transition group focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-sm text-white group-hover:text-rose-400 transition">
                  Nakkapalle, Survey No. 8
                </span>
                <span className="px-2 py-0.5 rounded text-xs font-semibold bg-rose-500/10 text-rose-400 border border-rose-500/30 shrink-0">
                  Grade F • Waterbody / WZ-1
                </span>
              </div>
              <p className="text-xs text-slate-400 mt-1">
                Overlaps VMRDA Blue Zone waterbody &amp; 18M proposed road RoW corridor. Acquisition barred.
              </p>
            </button>

            <button
              type="button"
              onClick={() => onAuditScenario('G.Jagannadhapuram', 'S184')}
              className="text-left bg-slate-900/60 hover:bg-slate-800/80 border border-slate-800 hover:border-amber-500/40 rounded-lg p-3 transition group focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-sm text-white group-hover:text-amber-400 transition">
                  G.Jagannadhapuram, Sy No. S184
                </span>
                <span className="px-2 py-0.5 rounded text-xs font-semibold bg-amber-500/10 text-amber-400 border border-amber-500/30 shrink-0">
                  Restricted • Forest GZ-1
                </span>
              </div>
              <p className="text-xs text-slate-400 mt-1">
                Protected Forest Conservation Zone (GZ-1) under restricted statutory overlay.
              </p>
            </button>

            <button
              type="button"
              onClick={() => onAuditScenario('Kagitha', 'S1401')}
              className="text-left bg-slate-900/60 hover:bg-slate-800/80 border border-slate-800 hover:border-sky-500/40 rounded-lg p-3 transition group focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold text-sm text-white group-hover:text-sky-400 transition">
                  Kagitha, Survey No. S1401
                </span>
                <span className="px-2 py-0.5 rounded text-xs font-semibold bg-sky-500/10 text-sky-400 border border-sky-500/30 shrink-0">
                  Grade B • Conditional AG-1
                </span>
              </div>
              <p className="text-xs text-slate-400 mt-1">
                Agricultural Use Zone (AG-1); requires NALA conversion &amp; setback clearance prior to layout.
              </p>
            </button>
          </div>
        </div>

        {/* Verification Architecture Footer */}
        <div className="mt-auto bg-slate-900/50 border border-slate-800/60 rounded-lg p-3 text-xs text-slate-400">
          <div className="flex items-center gap-1.5 font-semibold text-slate-300 mb-1">
            <Cpu className="w-3.5 h-3.5 text-sky-400" />
            <span>VMRDA Spatial &amp; Registry Review</span>
          </div>
          Cross-references Meebhoomi 1B Adangal, Registration Section 22A Gazette, and VMRDA 2041 Master Plan in sub-second latency.
        </div>
      </div>
    );
  }

  // Active Audit Result View
  const isClear = auditResult.risk_grade === 'A';
  const isProhibited = auditResult.risk_grade === 'F' || auditResult.legal_status === 'PROHIBITED';

  const gradeColor = isClear ? 'text-emerald-400' : isProhibited ? 'text-rose-400' : 'text-amber-400';
  const gradeBg = isClear
    ? 'bg-emerald-500/10 border-emerald-500/30'
    : isProhibited
    ? 'bg-rose-500/10 border-rose-500/30'
    : 'bg-amber-500/10 border-amber-500/30';

  const nextStep = getRecommendedNextStep(auditResult);

  const masterPlan = auditResult.pillars?.master_plan;
  const zoningStatus: PillarStatus =
    !masterPlan?.zone && !masterPlan?.code
      ? 'Not Checked'
      : masterPlan.permissible === false
      ? 'Prohibited'
      : (masterPlan.road_widening_m ?? 0) > 0
      ? 'Flag'
      : 'Pass';

  const sec22a = auditResult.pillars?.prohibited_22a;
  const assignedCheck = auditResult.title_checks?.assigned_land ?? sec22a?.assigned_land;
  const sec22aStatus: PillarStatus = !sec22a
    ? 'Not Checked'
    : sec22a.is_prohibited
    ? 'Prohibited'
    : assignedCheck
    ? 'Flag'
    : 'Pass';

  const layout = auditResult.pillars?.layout_sanction;
  const layoutStatus: PillarStatus = !layout
    ? 'Not Checked'
    : layout.is_approved && !layout.unauthorized_flag
    ? 'Pass'
    : 'Flag';

  const env = auditResult.pillars?.environmental;
  const envStatus: PillarStatus = !env
    ? 'Not Checked'
    : env.waterbody_30m_buffer || env.buffer_violation || env.crz_applicable
    ? 'Flag'
    : 'Pass';

  const pillarCards: Array<{
    key: PillarKey;
    title: string;
    icon: React.ReactNode;
    status: PillarStatus;
    sourceLine: string;
    mapLayer: MapLayerKey;
    ruleText: string;
    body: React.ReactNode;
  }> = [
    {
      key: 'zoning',
      title: 'Planning & Zoning',
      icon: <Building className="w-4 h-4 text-sky-400 shrink-0" />,
      status: zoningStatus,
      sourceLine: 'Source: VMRDA Master Plan 2041',
      mapLayer: 'zoning',
      ruleText:
        'APMR & UDA Act 2016 — VMRDA Master Plan 2041 land-use zoning, permissible FSI, and proposed road right-of-way (RoW) widening setbacks.',
      body: (
        <div className="space-y-2">
          <div className="flex items-center justify-between gap-2">
            <span className="text-sm font-semibold text-white">
              {masterPlan?.zone || 'Not recorded'}
            </span>
            <span className="px-2 py-0.5 rounded text-xs font-semibold bg-slate-800 text-slate-200 border border-slate-700 shrink-0">
              {masterPlan?.code || 'Not recorded'}
            </span>
          </div>
          <p className="text-xs text-slate-400 leading-relaxed">
            {masterPlan?.compliance_notes || 'No compliance notes recorded.'}
          </p>
          <div className="grid grid-cols-2 gap-2 pt-1">
            <div className="bg-slate-950/70 border border-slate-800 rounded p-2">
              <span className="text-xs text-slate-400">Permissible FSI</span>
              <div className="text-sm font-semibold text-sky-300 mt-0.5">
                {masterPlan?.fsi != null ? masterPlan.fsi : 'Unavailable'}
              </div>
            </div>
            <div className="bg-slate-950/70 border border-slate-800 rounded p-2">
              <span className="text-xs text-slate-400">Road Widening</span>
              <div className="text-sm font-semibold text-slate-200 mt-0.5">
                {masterPlan?.road_widening_m != null
                  ? `${masterPlan.road_widening_m} m`
                  : 'Not recorded'}
              </div>
            </div>
          </div>
        </div>
      ),
    },
    {
      key: 'sec22a',
      title: 'Section 22A & Title',
      icon: <ShieldAlert className="w-4 h-4 text-rose-400 shrink-0" />,
      status: sec22aStatus,
      sourceLine: 'Source: AP Registration Sec 22A',
      mapLayer: 'prohibited',
      ruleText:
        'Section 22A, AP Registration Act (1908) & AP Assigned Lands (Prohibition of Transfers) Act 1977 — bars registration of notified government, assigned, endowment, and wakf lands.',
      body: (
        <div className="space-y-2">
          <p className="text-xs text-slate-300 leading-relaxed">
            {sec22a?.is_prohibited
              ? 'Classified under Section 22A AP Registration Act as non-alienable prohibited land. Registration is barred by SRO Sub-Registrar.'
              : 'No Section 22A prohibited watchlist notification matched in current extract.'}
          </p>
          <div className="space-y-1.5 pt-1 border-t border-slate-800/80">
            <div className="flex justify-between items-center text-xs">
              <span className="text-slate-400">Assigned Land (POT Act):</span>
              <span className="font-semibold text-slate-200">
                {formatTriStateCheck(assignedCheck)}
              </span>
            </div>
            <div className="flex justify-between items-center text-xs">
              <span className="text-slate-400">Endowment / Wakf:</span>
              <span className="font-semibold text-slate-200">
                {formatTriStateCheck(auditResult.title_checks?.endowment_wakf)}
              </span>
            </div>
            <div className="flex justify-between items-center text-xs">
              <span className="text-slate-400">CJFS / D-Form Patta:</span>
              <span className="font-semibold text-slate-200">
                {formatTriStateCheck(auditResult.title_checks?.cjfs_patta)}
              </span>
            </div>
          </div>
        </div>
      ),
    },
    {
      key: 'layout',
      title: 'Layout Sanction',
      icon: <FileText className="w-4 h-4 text-indigo-400 shrink-0" />,
      status: layoutStatus,
      sourceLine: 'Source: VMRDA Layout Records',
      mapLayer: 'cadastral',
      ruleText:
        'APMR & UDA Act 2016 & AP LRS Rules — verifies sanctioned Layout Permit (LP) status, 10% open-space mortgage, and unauthorized layout notifications.',
      body: (
        <div className="space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-sm font-semibold text-white">
              {layout?.lp_number ? `VMRDA LP No: ${layout.lp_number}` : 'No sanctioned LP number'}
            </span>
          </div>
          <p className="text-xs text-slate-400 leading-relaxed">
            {layout?.is_approved
              ? 'Layout sanctioned under APMR & UDA Act 2016. Public roads and 10% open spaces verified against VMRDA records.'
              : 'No approved LP record matched; verify VMRDA LRS regularisation or layout sanction status.'}
          </p>
        </div>
      ),
    },
    {
      key: 'environment',
      title: 'Water & Environment',
      icon: <Waves className="w-4 h-4 text-cyan-400 shrink-0" />,
      status: envStatus,
      sourceLine: 'Source: Hydro & Terrain Layer',
      mapLayer: 'waterbody',
      ruleText:
        'WALTA (AP Water, Land and Trees Act 2002) & CRZ Notification — enforces 30m irrigation canal/waterbody buffer and coastal regulation zone setbacks.',
      body: (
        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-xs">
            <span className="text-slate-400">Irrigation Canal 30m Buffer:</span>
            <span
              className={`font-semibold ${
                env?.waterbody_30m_buffer ? 'text-rose-400' : 'text-emerald-400'
              }`}
            >
              {env?.waterbody_30m_buffer
                ? 'Intersects buffer'
                : env?.waterbody_distance_m != null
                ? `Clear (${env.waterbody_distance_m} m)`
                : 'Not recorded'}
            </span>
          </div>
          <div className="flex items-center justify-between text-xs">
            <span className="text-slate-400">CRZ Coastal Regulation:</span>
            <span className="font-semibold text-slate-200">
              {env?.crz_zone
                ? env.crz_zone
                : env?.crz_applicable
                ? 'Applicable (distance not recorded)'
                : 'Not recorded'}
            </span>
          </div>
          <div className="flex items-center justify-between text-xs">
            <span className="text-slate-400">Mean Terrain Elevation:</span>
            <span className="font-semibold text-slate-200">
              {env?.slope_elevation_m != null ? `${env.slope_elevation_m} m MSL` : 'Unavailable'}
            </span>
          </div>
        </div>
      ),
    },
  ];

  return (
    <div className="h-full w-full flex flex-col bg-slate-950 border-l border-slate-800/80 overflow-hidden">
      {/* Top Verdict Header Card */}
      <div className="max-h-[58dvh] md:max-h-[68%] shrink-0 overflow-y-auto p-4 border-b border-slate-800/80 bg-slate-900/50">
        <div className="mb-3 flex items-center justify-between md:hidden">
          <span className="text-xs font-semibold text-slate-300">Audit details</span>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close audit details"
            className="rounded-md p-2 text-slate-300 hover:bg-slate-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
          >
            Close
          </button>
        </div>

        {errorCard}

        {auditResult.is_demo && (
          <div
            role="status"
            className="mb-3 rounded-lg border border-amber-400/40 bg-amber-400/10 px-3 py-2 text-xs leading-relaxed text-amber-100"
          >
            <strong>Demo result:</strong> Live verification was unavailable. This locally generated sample is illustrative and is not verified registry data.
          </div>
        )}

        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold text-slate-300">
                {getProvenanceLabel(auditResult)} · #{auditResult.report_id || 'GDD-LIVE'}
              </span>
              <span className="px-2 py-0.5 rounded text-xs font-semibold bg-slate-800 text-slate-300">
                {auditResult.execution_time_ms != null
                  ? `${auditResult.execution_time_ms.toFixed(1)} ms`
                  : 'Latency unavailable'}
              </span>
            </div>

            <h1 className="text-xl font-bold text-white mt-1">
              {auditResult.village}, Sy No. {auditResult.survey_number}
            </h1>
            <p className="text-xs text-slate-400 flex items-center gap-1 mt-0.5">
              <MapPin className="w-3 h-3 text-slate-500" />
              <span>
                {auditResult.mandal} Mandal, {auditResult.district} District
              </span>
            </p>
            <p className="text-xs text-slate-400 mt-1">
              Reviewed: {formatAuditTimestamp(auditResult.timestamp)}
            </p>
          </div>

          {/* Risk Grade Indicator */}
          <div
            className={`flex flex-col items-center justify-center w-16 h-16 rounded-xl border ${gradeBg} shrink-0`}
          >
            <span className="text-xs font-semibold text-slate-400">Grade</span>
            <span className={`text-2xl font-bold ${gradeColor}`}>{auditResult.risk_grade}</span>
          </div>
        </div>

        <div className={`mt-3 rounded-lg border px-3 py-2.5 ${gradeBg}`} role="status">
          <div className="flex items-center justify-between gap-2">
            <span className={`text-sm font-bold ${gradeColor}`}>
              {auditResult.legal_status === 'PROHIBITED'
                ? 'Prohibited'
                : auditResult.legal_status === 'CONDITIONAL'
                ? 'Conditional review'
                : 'No major flags found'}
            </span>
            <span className="text-xs font-semibold text-slate-200">{auditResult.legal_status}</span>
          </div>
          <p className="mt-1 text-sm leading-relaxed text-slate-200">
            {auditResult.executive_summary}
          </p>
          <div className="mt-2 pt-2 border-t border-slate-700/60">
            <span className="text-xs font-semibold text-slate-300">Recommended Next Step: </span>
            <span className="text-xs text-slate-100">{nextStep}</span>
          </div>
        </div>

        {/* Risk Score Progress Bar */}
        <div className="mt-3.5 pt-3 border-t border-slate-800/60">
          <div className="flex items-center justify-between text-xs mb-1">
            <span className="font-semibold text-slate-200">
              Risk score <span className="font-normal text-slate-400">(higher means more review risk)</span>
            </span>
            <span className="font-mono font-bold text-white">
              {auditResult.composite_risk_score} / 100
            </span>
          </div>
          <div
            className="w-full h-2 rounded-full bg-slate-800 overflow-hidden"
            role="meter"
            aria-label="Parcel risk score"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={Math.max(0, Math.min(100, auditResult.composite_risk_score))}
          >
            <div
              className={`h-full transition-all duration-500 ${
                isClear ? 'bg-emerald-500' : isProhibited ? 'bg-rose-500' : 'bg-amber-500'
              }`}
              style={{ width: `${Math.min(100, auditResult.composite_risk_score)}%` }}
            />
          </div>
        </div>

        {/* Executive Action Bar */}
        <div className="mt-3 flex items-center gap-2">
          <button
            type="button"
            onClick={handleDownloadPdf}
            disabled={!auditResult.report_id || Boolean(auditResult.is_demo) || isDownloadingPdf}
            className="flex-1 px-3 py-1.5 rounded-md bg-sky-600 hover:bg-sky-500 disabled:bg-slate-800 disabled:text-slate-500 disabled:cursor-not-allowed text-white font-semibold text-xs transition flex items-center justify-center gap-1.5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
          >
            <Download className="w-3.5 h-3.5" />
            <span>{isDownloadingPdf ? 'Downloading PDF...' : 'Download PDF Report'}</span>
          </button>

          <button
            type="button"
            onClick={onOpenLoanSimulator}
            className="px-3 py-1.5 rounded-md bg-slate-800 hover:bg-slate-700 text-slate-100 border border-slate-700 font-semibold text-xs transition flex items-center gap-1.5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
          >
            <Calculator className="w-3.5 h-3.5 text-sky-400" />
            <span>Loan Simulator</span>
          </button>
        </div>
        {pdfError && (
          <p role="alert" className="mt-2 text-xs text-rose-300">
            {pdfError}
          </p>
        )}
      </div>

      {/* Consolidated 3-Tab Navigation */}
      <div className="flex border-b border-slate-800/80 bg-slate-900/80 px-2 text-xs overflow-x-auto">
        <button
          type="button"
          onClick={() => setActiveTab('summary')}
          className={`px-3 py-2.5 border-b-2 font-semibold transition shrink-0 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 ${
            activeTab === 'summary'
              ? 'border-sky-400 text-sky-400'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          Summary &amp; Findings
        </button>

        <button
          type="button"
          onClick={() => setActiveTab('loan')}
          className={`px-3 py-2.5 border-b-2 font-semibold transition shrink-0 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 ${
            activeTab === 'loan'
              ? 'border-sky-400 text-sky-400'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          Underwriting
        </button>

        <button
          type="button"
          onClick={() => setActiveTab('details')}
          className={`px-3 py-2.5 border-b-2 font-semibold transition shrink-0 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 ${
            activeTab === 'details'
              ? 'border-sky-400 text-sky-400'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          Source &amp; Details
        </button>
      </div>

      {/* Tab Body Contents */}
      <div className="flex-1 overflow-y-auto p-4 text-xs">
        {/* Tab 1: Summary & Findings */}
        {activeTab === 'summary' && (
          <div className="space-y-3">
            {!!auditResult.critical_violations?.length && (
              <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 space-y-1.5">
                <div className="text-xs font-semibold text-rose-300">Critical Findings</div>
                <ul className="list-disc pl-4 space-y-1 text-xs text-rose-100">
                  {auditResult.critical_violations.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>
            )}

            {!!auditResult.recommended_conditions?.length && (
              <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 space-y-1.5">
                <div className="text-xs font-semibold text-amber-300">Recommended Conditions</div>
                <ul className="list-disc pl-4 space-y-1 text-xs text-amber-100">
                  {auditResult.recommended_conditions.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>
            )}

            {auditResult.area_impact && (
              <div className="bg-slate-900/60 border border-slate-800 rounded-lg p-3 space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-white">Net Buildable Area</span>
                  <span className="px-2 py-0.5 rounded border text-xs font-semibold bg-sky-500/10 text-sky-300 border-sky-500/30">
                    {auditResult.area_impact.net_buildable_pct.toFixed(1)}% Buildable
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-2">
                  <div className="bg-slate-950/70 border border-slate-800 rounded p-2">
                    <span className="text-[11px] text-slate-400">Gross Sq. Yds</span>
                    <div className="text-sm font-semibold text-slate-100 mt-0.5">
                      {Math.round(auditResult.area_impact.gross_area_sqyds).toLocaleString()}
                    </div>
                  </div>
                  <div className="bg-slate-950/70 border border-slate-800 rounded p-2">
                    <span className="text-[11px] text-slate-400">Constraint Overlap</span>
                    <div className="text-sm font-semibold text-amber-300 mt-0.5">
                      {Math.round(auditResult.area_impact.total_affected_sqyds).toLocaleString()}
                    </div>
                  </div>
                  <div className="bg-slate-950/70 border border-slate-800 rounded p-2">
                    <span className="text-[11px] text-slate-400">Net Buildable</span>
                    <div className="text-sm font-semibold text-emerald-400 mt-0.5">
                      {Math.round(auditResult.area_impact.net_buildable_sqyds).toLocaleString()}
                    </div>
                  </div>
                </div>
                {auditResult.area_impact.total_affected_sqyds > 0 && (
                  <div className="flex flex-wrap gap-x-3 gap-y-1 pt-1 border-t border-slate-800/80 text-[11px] text-slate-400">
                    {auditResult.area_impact.road_widening_overlap_sqyds > 0 && (
                      <span>
                        Road Widening:{' '}
                        <strong className="text-slate-200">
                          {Math.round(
                            auditResult.area_impact.road_widening_overlap_sqyds
                          ).toLocaleString()}{' '}
                          sq. yds
                        </strong>
                      </span>
                    )}
                    {auditResult.area_impact.water_buffer_overlap_sqyds > 0 && (
                      <span>
                        Water Buffer:{' '}
                        <strong className="text-slate-200">
                          {Math.round(
                            auditResult.area_impact.water_buffer_overlap_sqyds
                          ).toLocaleString()}{' '}
                          sq. yds
                        </strong>
                      </span>
                    )}
                    {auditResult.area_impact.restricted_overlap_sqyds > 0 && (
                      <span>
                        Restricted Zone:{' '}
                        <strong className="text-slate-200">
                          {Math.round(
                            auditResult.area_impact.restricted_overlap_sqyds
                          ).toLocaleString()}{' '}
                          sq. yds
                        </strong>
                      </span>
                    )}
                  </div>
                )}
              </div>
            )}

            {pillarCards.map((card) => {
              const isRuleOpen = !!expandedRules[card.key];
              return (
                <div
                  key={card.key}
                  className="bg-slate-900/60 border border-slate-800 rounded-lg p-3 space-y-2.5"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2 min-w-0">
                      {card.icon}
                      <div className="min-w-0">
                        <h3 className="text-sm font-semibold text-white truncate">{card.title}</h3>
                        <p className="text-xs text-slate-400">{card.sourceLine}</p>
                      </div>
                    </div>
                    <span
                      className={`px-2 py-0.5 rounded border text-xs font-semibold shrink-0 ${
                        PILLAR_STATUS_STYLES[card.status]
                      }`}
                    >
                      {card.status}
                    </span>
                  </div>

                  {card.body}

                  <div className="pt-2 border-t border-slate-800/80 flex items-center justify-between gap-2">
                    <button
                      type="button"
                      onClick={() => onFocusMapLayer?.(card.mapLayer)}
                      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded border border-slate-700 bg-slate-950/70 hover:bg-slate-800 text-xs font-semibold text-sky-300 transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
                    >
                      <MapPin className="w-3.5 h-3.5" />
                      <span>View on map</span>
                    </button>

                    <button
                      type="button"
                      aria-expanded={isRuleOpen}
                      onClick={() => toggleRule(card.key)}
                      className="inline-flex items-center gap-1 px-2 py-1 rounded text-xs font-medium text-slate-300 hover:text-white hover:bg-slate-800 transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
                    >
                      <span>Source / Rule</span>
                      <ChevronDown
                        className={`w-3.5 h-3.5 transition-transform ${
                          isRuleOpen ? 'rotate-180' : ''
                        }`}
                      />
                    </button>
                  </div>

                  {isRuleOpen && (
                    <div className="rounded border border-slate-800 bg-slate-950/80 p-2.5 text-xs text-slate-300 leading-relaxed">
                      {card.ruleText}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}

        {/* Tab 2: Underwriting */}
        {activeTab === 'loan' && (
          <div className="space-y-3.5">
            {isProhibited && (
              <div
                role="alert"
                className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-100 flex items-start gap-2"
              >
                <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                <div>
                  <div className="font-semibold text-rose-200">Collateral ineligible for lending</div>
                  <p className="mt-0.5 text-rose-200/90 leading-relaxed">
                    Parcel carries Grade F / Prohibited status. Standard institutional mortgage underwriting is barred unless statutory clearance is obtained.
                  </p>
                </div>
              </div>
            )}

            <div className="bg-slate-900/60 border border-slate-800 rounded-lg p-3 space-y-3">
              <div className="flex items-center justify-between text-xs font-semibold text-slate-300">
                <span>Loan Underwriting Calculator</span>
                {auditResult.extent_acres != null && auditResult.extent_acres > 0 && (
                  <span className="text-slate-400 font-normal">
                    Parcel: {auditResult.extent_acres.toFixed(2)} ac
                  </span>
                )}
              </div>

              {/* Land Extent */}
              <div>
                <div className="flex justify-between text-xs text-slate-400 mb-1">
                  <span>Land Extent (Sq. Yards):</span>
                  <span className="text-white font-semibold">
                    {landAreaYards.toLocaleString()} Sq. Yds
                  </span>
                </div>
                <input
                  type="range"
                  min="200"
                  max="10000"
                  step="100"
                  value={landAreaYards}
                  onChange={(e) => setLandAreaYards(Number(e.target.value))}
                  className="w-full accent-sky-500 bg-slate-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
                />
              </div>

              {/* Rate per Sq Yard */}
              <div>
                <div className="flex justify-between items-baseline text-xs text-slate-400 mb-1">
                  <div>
                    <span>Guidance Rate:</span>
                    <span className="block text-[11px] text-sky-300/90">
                      Indicative village &amp; zone benchmark
                    </span>
                  </div>
                  <span className="text-white font-semibold">
                    ₹{ratePerSqYard.toLocaleString()} / Sq. Yd
                  </span>
                </div>
                <input
                  type="range"
                  min="500"
                  max="50000"
                  step="250"
                  value={ratePerSqYard}
                  onChange={(e) => setRatePerSqYard(Number(e.target.value))}
                  className="w-full accent-sky-500 bg-slate-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
                />
              </div>

              {/* LTV Slider */}
              <div>
                <div className="flex justify-between text-xs text-slate-400 mb-1">
                  <span>Sanctioned LTV:</span>
                  <span className="text-white font-semibold">{ltvPercent}%</span>
                </div>
                <input
                  type="range"
                  min="10"
                  max="80"
                  step="5"
                  value={ltvPercent}
                  onChange={(e) => setLtvPercent(Number(e.target.value))}
                  className="w-full accent-sky-500 bg-slate-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
                />
              </div>

              {/* Calculations Box */}
              <div className="pt-2 border-t border-slate-800/80 grid grid-cols-2 gap-2 text-xs">
                <div className="bg-slate-950/80 p-2 rounded border border-slate-800">
                  <span className="text-xs text-slate-400 font-semibold">Collateral Value</span>
                  <div className="text-sm font-bold text-white mt-0.5">
                    ₹{(totalCollateralValue / 100000).toFixed(2)} Lakhs
                  </div>
                </div>

                <div className="bg-slate-950/80 p-2 rounded border border-slate-800">
                  <span className="text-xs text-slate-400 font-semibold">Eligible Loan</span>
                  <div className="text-sm font-bold text-emerald-400 mt-0.5">
                    ₹{(eligibleLoan / 100000).toFixed(2)} Lakhs
                  </div>
                </div>

                <div className="col-span-2 bg-slate-950/80 p-2 rounded border border-slate-800 flex justify-between items-center">
                  <span className="text-xs text-slate-400">
                    Estimated Monthly EMI ({tenureYears} Yrs @ {interestRate}%):
                  </span>
                  <span className="text-sm font-bold text-sky-400">
                    ₹{Math.round(monthlyEMI).toLocaleString()} / mo
                  </span>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Tab 3: Source & Details */}
        {activeTab === 'details' && (
          <div className="space-y-4">
            <div className="bg-slate-900/60 border border-slate-800 rounded-lg p-3 space-y-2.5">
              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-400">Data Provenance:</span>
                <span className="px-2 py-0.5 rounded text-xs font-semibold bg-slate-800 text-slate-200 border border-slate-700">
                  {getProvenanceLabel(auditResult)}
                </span>
              </div>

              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-400">Government Registry:</span>
                <span className="font-semibold text-slate-200">
                  {auditResult.scraper_telemetry?.source || 'Not recorded'}
                </span>
              </div>

              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-400">Reviewed Timestamp:</span>
                <span className="font-semibold text-slate-200">
                  {formatAuditTimestamp(auditResult.timestamp)}
                </span>
              </div>

              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-400">Execution Time:</span>
                <span className="font-mono text-slate-200">
                  {auditResult.execution_time_ms != null
                    ? `${auditResult.execution_time_ms.toFixed(1)} ms`
                    : 'Unavailable'}
                </span>
              </div>

              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-400">Scrape Latency:</span>
                <span className="font-mono text-slate-200">
                  {auditResult.scraper_telemetry?.latency_ms != null
                    ? `${auditResult.scraper_telemetry.latency_ms} ms`
                    : 'Unavailable'}
                </span>
              </div>

              <div className="flex items-center justify-between text-xs">
                <span className="text-slate-400">Coordinates (Lat / Lng):</span>
                <span className="font-mono text-slate-200">
                  {auditResult.coordinates
                    ? `${auditResult.coordinates.latitude.toFixed(5)}, ${auditResult.coordinates.longitude.toFixed(5)}`
                    : 'Unavailable'}
                </span>
              </div>

              <div className="pt-2 border-t border-slate-800">
                <span className="text-xs font-semibold text-slate-400">Cryptographic SHA-256 Seal</span>
                <div className="font-mono text-xs text-sky-400 break-all bg-slate-950/80 p-2 rounded mt-1 border border-slate-800">
                  {auditResult.scraper_telemetry?.sha256_hash
                    ? auditResult.scraper_telemetry.sha256_hash
                    : 'Not recorded'}
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
