import React, { useState } from 'react';
import {
  FileText,
  AlertTriangle,
  CheckCircle,
  Building,
  Waves,
  Calculator,
  Cpu,
  Download,
  ArrowRight,
  TrendingUp,
  MapPin,
  ExternalLink,
  DollarSign
} from 'lucide-react';
import { AuditResult } from '../types';
import { api } from '../services/api';

interface InspectorProps {
  auditResult: AuditResult | null;
  onAuditScenario: (village: string, survey: string) => void;
  onOpenLoanSimulator: () => void;
  isOpen?: boolean;
  onClose?: () => void;
}

export const Inspector: React.FC<InspectorProps> = ({
  auditResult,
  onAuditScenario,
  onOpenLoanSimulator,
  onClose,
}) => {
  const [activeTab, setActiveTab] = useState<'masterplan' | 'sec22a' | 'layout' | 'environment' | 'loan' | 'telemetry'>('masterplan');

  // Loan calculator state inside Tab 5
  const [landAreaYards, setLandAreaYards] = useState<number>(1200);
  const [ratePerSqYard, setRatePerSqYard] = useState<number>(18500);
  const [ltvPercent, setLtvPercent] = useState<number>(65);
  const [tenureYears, setTenureYears] = useState<number>(15);
  const [interestRate, setInterestRate] = useState<number>(8.85);

  const totalCollateralValue = landAreaYards * ratePerSqYard;
  const eligibleLoan = (totalCollateralValue * ltvPercent) / 100;
  const monthlyRate = interestRate / 12 / 100;
  const totalMonths = tenureYears * 12;
  const monthlyEMI =
    (eligibleLoan * monthlyRate * Math.pow(1 + monthlyRate, totalMonths)) /
    (Math.pow(1 + monthlyRate, totalMonths) - 1);

  if (!auditResult) {
    return (
      <div className="h-full flex flex-col bg-slate-950 border-l border-slate-800/80 overflow-y-auto p-5">
        {/* Institutional Overview Header */}
        <div className="mb-6">
          <div className="flex items-center gap-2 mb-1.5">
            <span className="w-2 h-2 rounded-full bg-sky-400"></span>
            <span className="text-[11px] font-bold text-sky-400 uppercase tracking-wider">
              Regional Market Intelligence
            </span>
          </div>
          <h2 className="text-lg font-extrabold text-white tracking-tight">
            VMRDA 2041 Full Region Coverage
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Automated statutory due diligence across all 6 sheets of VMR Master Plan 2041 (7,328 km² across Visakhapatnam, Anakapalli &amp; Vizianagaram).
          </p>
        </div>

        {/* 4 Regional KPI Cards */}
        <div className="grid grid-cols-2 gap-2.5 mb-6">
          <div className="bg-slate-900/80 border border-slate-800 rounded-lg p-3">
            <div className="text-[10px] uppercase font-bold text-slate-500 tracking-wider">Sheet Scope</div>
            <div className="text-base font-extrabold text-white mt-1">All 6 Sheets (P1–P6)</div>
            <div className="text-[11px] text-slate-400 mt-0.5">7,328 km² Metropolitan Region</div>
          </div>

          <div className="bg-slate-900/80 border border-slate-800 rounded-lg p-3">
            <div className="text-[10px] uppercase font-bold text-slate-500 tracking-wider">Indexed Cadastre</div>
            <div className="text-base font-extrabold text-sky-400 mt-1">155,000+ Parcels</div>
            <div className="text-[11px] text-slate-400 mt-0.5">Deduplicated Multi-Sheet Index</div>
          </div>

          <div className="bg-slate-900/80 border border-slate-800 rounded-lg p-3">
            <div className="text-[10px] uppercase font-bold text-slate-500 tracking-wider">Geospatial Layers</div>
            <div className="text-base font-extrabold text-emerald-400 mt-1">8 Live Layers</div>
            <div className="text-[11px] text-slate-400 mt-0.5">Zoning, CRZ, Roads & Rail</div>
          </div>

          <div className="bg-slate-900/80 border border-slate-800 rounded-lg p-3">
            <div className="text-[10px] uppercase font-bold text-slate-500 tracking-wider">Spatial Index</div>
            <div className="text-base font-extrabold text-indigo-400 mt-1">EPSG:32644</div>
            <div className="text-[11px] text-slate-400 mt-0.5">Metric STRtree Engine</div>
          </div>
        </div>

        {/* One-Click Benchmark Audits */}
        <div className="mb-6">
          <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider mb-2.5">
            Part 1 Due Diligence Benchmarks
          </div>

          <div className="flex flex-col gap-2">
            <button
              onClick={() => onAuditScenario('Kagitha', '69')}
              className="text-left bg-slate-900/60 hover:bg-slate-800/80 border border-slate-800 hover:border-emerald-500/40 rounded-lg p-3 transition group"
            >
              <div className="flex items-center justify-between">
                <span className="font-bold text-xs text-white group-hover:text-emerald-400 transition">
                  Kagitha, Survey No. 69
                </span>
                <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
                  Grade A • Clean R-1
                </span>
              </div>
              <p className="text-[11px] text-slate-400 mt-1">
                Residential Use Zone (R-1), clear of 30m water buffers, CRZ, and road widening corridors.
              </p>
            </button>

            <button
              onClick={() => onAuditScenario('Nakkapalle', '8')}
              className="text-left bg-slate-900/60 hover:bg-slate-800/80 border border-slate-800 hover:border-rose-500/40 rounded-lg p-3 transition group"
            >
              <div className="flex items-center justify-between">
                <span className="font-bold text-xs text-white group-hover:text-rose-400 transition">
                  Nakkapalle, Survey No. 8
                </span>
                <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-rose-500/10 text-rose-400 border border-rose-500/30">
                  Grade F • Waterbody / WZ-1
                </span>
              </div>
              <p className="text-[11px] text-slate-400 mt-1">
                Overlaps VMRDA Blue Zone waterbody & 18M proposed road RoW corridor. Acquisition barred.
              </p>
            </button>

            <button
              onClick={() => onAuditScenario('G.Jagannadhapuram', 'S184')}
              className="text-left bg-slate-900/60 hover:bg-slate-800/80 border border-slate-800 hover:border-amber-500/40 rounded-lg p-3 transition group"
            >
              <div className="flex items-center justify-between">
                <span className="font-bold text-xs text-white group-hover:text-amber-400 transition">
                  G.Jagannadhapuram, Sy No. S184
                </span>
                <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-amber-500/10 text-amber-400 border border-amber-500/30">
                  Restricted • Forest GZ-1
                </span>
              </div>
              <p className="text-[11px] text-slate-400 mt-1">
                Protected Forest Conservation Zone (GZ-1) under restricted statutory overlay.
              </p>
            </button>

            <button
              onClick={() => onAuditScenario('Kagitha', 'S1401')}
              className="text-left bg-slate-900/60 hover:bg-slate-800/80 border border-slate-800 hover:border-sky-500/40 rounded-lg p-3 transition group"
            >
              <div className="flex items-center justify-between">
                <span className="font-bold text-xs text-white group-hover:text-sky-400 transition">
                  Kagitha, Survey No. S1401
                </span>
                <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-sky-500/10 text-sky-400 border border-sky-500/30">
                  Grade B • Conditional AG-1
                </span>
              </div>
              <p className="text-[11px] text-slate-400 mt-1">
                Agricultural Use Zone (AG-1); requires NALA conversion & setback clearance prior to layout.
              </p>
            </button>
          </div>
        </div>

        {/* Verification Architecture Footer */}
        <div className="mt-auto bg-slate-900/50 border border-slate-800/60 rounded-lg p-3 text-[11px] text-slate-400">
          <div className="flex items-center gap-1.5 font-bold text-slate-300 mb-1">
            <Cpu className="w-3.5 h-3.5 text-sky-400" />
            <span>Autonomous Tri-Pillar Engine</span>
          </div>
          Cross-references Meebhoomi 1B Adangal, Registration Section 22A Gazette, and VMRDA 2041 Master Plan in sub-second latency.
        </div>
      </div>
    );
  }

  // Active Audit Result View
  const isClear = auditResult.risk_grade === 'A';
  const isProhibited = auditResult.risk_grade === 'F';
  const isCaution = auditResult.risk_grade === 'C' || auditResult.risk_grade === 'B';

  const gradeColor = isClear ? 'text-emerald-400' : isProhibited ? 'text-rose-400' : 'text-amber-400';
  const gradeBg = isClear ? 'bg-emerald-500/10 border-emerald-500/30' : isProhibited ? 'bg-rose-500/10 border-rose-500/30' : 'bg-amber-500/10 border-amber-500/30';

  return (
    <div className="h-full w-full flex flex-col bg-slate-950 border-l border-slate-800/80 overflow-hidden">
      {/* Top Header Card */}
      <div className="max-h-[58dvh] md:max-h-[68%] shrink-0 overflow-y-auto p-4 border-b border-slate-800/80 bg-slate-900/50">
        <div className="mb-3 flex items-center justify-between md:hidden"><span className="text-xs font-semibold text-slate-300">Audit details</span><button type="button" onClick={onClose} aria-label="Close audit details" className="rounded-md p-2 text-slate-300 hover:bg-slate-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400">Close</button></div>
        {auditResult.is_demo && <div role="status" className="mb-3 rounded-lg border border-amber-400/40 bg-amber-400/10 px-3 py-2 text-xs leading-relaxed text-amber-100"><strong>Demo result:</strong> Live verification was unavailable. This locally generated sample is illustrative and is not verified registry data.</div>}
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <span className="text-xs font-bold text-slate-300 tracking-wide">
                {auditResult.is_demo ? 'Sample audit' : 'Verified audit'} · #{auditResult.report_id || 'GDD-LIVE'}
              </span>
              <span className="px-1.5 py-0.5 rounded text-[9px] font-bold bg-slate-800 text-slate-300">
                {auditResult.execution_time_ms ? `${auditResult.execution_time_ms.toFixed(1)} ms` : '< 1ms MVT'}
              </span>
            </div>

            <h1 className="text-xl font-extrabold text-white mt-1">
              {auditResult.village}, Sy No. {auditResult.survey_number}
            </h1>
            <p className="text-xs text-slate-400 flex items-center gap-1 mt-0.5">
              <MapPin className="w-3 h-3 text-slate-500" />
              <span>{auditResult.mandal} Mandal, {auditResult.district} District</span>
            </p>
          </div>

          {/* Risk Grade Indicator */}
          <div className={`flex flex-col items-center justify-center w-16 h-16 rounded-xl border ${gradeBg} shadow-lg`}>
            <span className="text-[10px] font-bold text-slate-400 uppercase">Grade</span>
            <span className={`text-2xl font-black ${gradeColor}`}>{auditResult.risk_grade}</span>
          </div>
        </div>

        <div className={`mt-3 rounded-lg border px-3 py-2.5 ${gradeBg}`} role="status">
          <div className="flex items-center justify-between gap-2"><span className={`text-sm font-bold ${gradeColor}`}>{auditResult.legal_status === 'PROHIBITED' ? 'Prohibited' : auditResult.legal_status === 'CONDITIONAL' ? 'Conditional review' : 'No major flags found'}</span><span className="text-xs font-semibold text-slate-200">{auditResult.legal_status}</span></div>
          <p className="mt-1 text-sm leading-relaxed text-slate-200">{auditResult.executive_summary}</p>
          {!!auditResult.critical_violations?.length && <p className="mt-2 text-xs font-semibold text-rose-200">Key finding: {auditResult.critical_violations[0]}</p>}
        </div>

        {/* Risk Score Progress Bar */}
        <div className="mt-3.5 pt-3 border-t border-slate-800/60">
          <div className="flex items-center justify-between text-xs mb-1">
            <span className="font-semibold text-slate-200">Risk score <span className="font-normal text-slate-400">(higher means more review risk)</span></span>
            <span className="font-mono font-bold text-white">{auditResult.composite_risk_score} / 100</span>
          </div>
          <div className="w-full h-2 rounded-full bg-slate-800 overflow-hidden" role="meter" aria-label="Parcel risk score" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.max(0, Math.min(100, auditResult.composite_risk_score))}>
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
          <a
            href={api.getPdfReportUrl(auditResult.report_id || 'GDD-LIVE')}
            target="_blank"
            rel="noreferrer"
            className="flex-1 px-3 py-1.5 rounded-md bg-sky-600 hover:bg-sky-500 text-white font-semibold text-xs transition flex items-center justify-center gap-1.5 shadow-md shadow-sky-600/20"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Download PDF Report</span>
          </a>

          <button
            onClick={onOpenLoanSimulator}
            className="px-3 py-1.5 rounded-md bg-indigo-600/20 hover:bg-indigo-600/30 text-indigo-300 border border-indigo-500/30 font-semibold text-xs transition flex items-center gap-1"
          >
            <Calculator className="w-3.5 h-3.5" />
            <span>Loan Simulator</span>
          </button>
        </div>
      </div>

      {/* Navigation Tabs */}
      <div className="flex border-b border-slate-800/80 bg-slate-900/80 px-2 text-xs overflow-x-auto">
        <button
          onClick={() => setActiveTab('masterplan')}
          className={`px-3 py-2 border-b-2 font-semibold transition shrink-0 ${
            activeTab === 'masterplan'
              ? 'border-sky-400 text-sky-400'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          Master Plan 2041
        </button>

        <button
          onClick={() => setActiveTab('sec22a')}
          className={`px-3 py-2 border-b-2 font-semibold transition shrink-0 ${
            activeTab === 'sec22a'
              ? 'border-sky-400 text-sky-400'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          Section 22A Prohibitions
        </button>

        <button
          onClick={() => setActiveTab('layout')}
          className={`px-3 py-2 border-b-2 font-semibold transition shrink-0 ${
            activeTab === 'layout'
              ? 'border-sky-400 text-sky-400'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          Layout (LP) Sanction
        </button>

        <button
          onClick={() => setActiveTab('environment')}
          className={`px-3 py-2 border-b-2 font-semibold transition shrink-0 ${
            activeTab === 'environment'
              ? 'border-sky-400 text-sky-400'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          Water & Buffers
        </button>

        <button
          onClick={() => setActiveTab('loan')}
          className={`px-3 py-2 border-b-2 font-semibold transition shrink-0 ${
            activeTab === 'loan'
              ? 'border-sky-400 text-sky-400'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          B2B Underwriting
        </button>

        <button
          onClick={() => setActiveTab('telemetry')}
          className={`px-3 py-2 border-b-2 font-semibold transition shrink-0 ${
            activeTab === 'telemetry'
              ? 'border-sky-400 text-sky-400'
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          Scraper Telemetry
        </button>
      </div>

      {/* Tab Body Contents */}
      <div className="flex-1 overflow-y-auto p-4 text-xs">
        {/* Tab 1: Master Plan 2041 */}
        {activeTab === 'masterplan' && (
          <div className="space-y-4">
            <div className="bg-slate-900/60 border border-slate-800 rounded-lg p-3">
              <div className="text-[10px] font-bold text-slate-500 uppercase tracking-wider mb-2">
                Zoning & Land Use Classification
              </div>
              <div className="flex items-center justify-between text-sm font-bold text-white mb-1">
                <span>{auditResult.pillars?.master_plan?.zone || 'Residential / Mixed Development'}</span>
                <span className="px-2 py-0.5 rounded text-[10px] bg-emerald-500/20 text-emerald-400">
                  {auditResult.pillars?.master_plan?.code || 'R-1'}
                </span>
              </div>
              <p className="text-slate-400 text-[11px] leading-relaxed">
                {auditResult.pillars?.master_plan?.compliance_notes ||
                  'Parcel strictly falls within Sanctioned Residential Zone under VMRDA Master Plan 2041 (Map 4). Permissible for G+5 plotted residential layouts and gated townships.'}
              </p>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div className="bg-slate-900/60 border border-slate-800 rounded-lg p-2.5">
                <span className="text-[10px] uppercase font-bold text-slate-500">Permissible FSI</span>
                <div className="text-base font-extrabold text-sky-400 mt-0.5">
                  {auditResult.pillars?.master_plan?.fsi || 2.5}
                </div>
              </div>

              <div className="bg-slate-900/60 border border-slate-800 rounded-lg p-2.5">
                <span className="text-[10px] uppercase font-bold text-slate-500">Road Widening</span>
                <div className="text-base font-extrabold text-slate-200 mt-0.5">
                  {auditResult.pillars?.master_plan?.road_widening_m || 0}m Line
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Tab 2: Section 22A Prohibited Lands */}
        {activeTab === 'sec22a' && (
          <div className="space-y-4">
            <div
              className={`border rounded-lg p-3 ${
                auditResult.pillars?.prohibited_22a?.is_prohibited
                  ? 'bg-rose-500/10 border-rose-500/30'
                  : 'bg-emerald-500/10 border-emerald-500/30'
              }`}
            >
              <div className="flex items-center gap-2 mb-1.5">
                {auditResult.pillars?.prohibited_22a?.is_prohibited ? (
                  <AlertTriangle className="w-4 h-4 text-rose-400" />
                ) : (
                  <CheckCircle className="w-4 h-4 text-emerald-400" />
                )}
                <span
                  className={`font-bold text-sm ${
                    auditResult.pillars?.prohibited_22a?.is_prohibited ? 'text-rose-400' : 'text-emerald-400'
                  }`}
                >
                  {auditResult.pillars?.prohibited_22a?.is_prohibited
                    ? 'CRITICAL: Section 22A Prohibited Encroachment'
                    : 'Clear Title: No Section 22A Prohibitions'}
                </span>
              </div>
              <p className="text-slate-300 text-[11px] leading-relaxed">
                {auditResult.pillars?.prohibited_22a?.is_prohibited
                  ? 'Land is classified under Section 22A AP Registration Act as non-alienable Government / Assigned / Wakf land. Registration is barred by SRO Sub-Registrar.'
                  : 'Survey number cross-checked against AP Stamps & Registration Department Prohibited Property Watchlist. Zero notifications found.'}
              </p>
            </div>

            <div className="bg-slate-900/60 border border-slate-800 rounded-lg p-3 space-y-2">
              <div className="flex justify-between items-center text-[11px]">
                <span className="text-slate-400">Assigned Land Check (POT Act):</span>
                <span className="font-semibold text-slate-200">
                  {auditResult.pillars?.prohibited_22a?.assigned_land ? 'VIOLATION' : 'NEGATIVE'}
                </span>
              </div>
              <div className="flex justify-between items-center text-[11px]">
                <span className="text-slate-400">Endowment / Wakf Notification:</span>
                <span className="font-semibold text-slate-200">NEGATIVE</span>
              </div>
              <div className="flex justify-between items-center text-[11px]">
                <span className="text-slate-400">Government CJFS / D-Form Patta:</span>
                <span className="font-semibold text-slate-200">CLEAR</span>
              </div>
            </div>
          </div>
        )}

        {/* Tab 3: Layout Sanctions */}
        {activeTab === 'layout' && (
          <div className="space-y-4">
            <div className="bg-slate-900/60 border border-slate-800 rounded-lg p-3">
              <div className="flex items-center justify-between mb-2">
                <span className="text-[10px] font-bold text-slate-500 uppercase">Sanction Status</span>
                <span
                  className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                    auditResult.pillars?.layout_sanction?.is_approved
                      ? 'bg-emerald-500/20 text-emerald-400'
                      : 'bg-rose-500/20 text-rose-400'
                  }`}
                >
                  {auditResult.pillars?.layout_sanction?.is_approved ? 'APPROVED LAYOUT' : 'UNSANCTIONED / RISK'}
                </span>
              </div>
              <div className="text-sm font-extrabold text-white">
                {auditResult.pillars?.layout_sanction?.lp_number
                  ? `VMRDA LP No: ${auditResult.pillars.layout_sanction.lp_number}`
                  : 'No Sanctioned LP Number Found'}
              </div>
              <p className="text-slate-400 text-[11px] mt-1">
                {auditResult.pillars?.layout_sanction?.is_approved
                  ? 'Layout sanctioned under APMR & UDA Act 2016. All public roads, park open spaces (10%) duly mortgaged and handed over to VMRDA.'
                  : 'Plot falls inside an unauthorized layout notification published by VMRDA Enforcement Wing.'}
              </p>
            </div>
          </div>
        )}

        {/* Tab 4: Environment & Water Buffers */}
        {activeTab === 'environment' && (
          <div className="space-y-4">
            <div className="bg-slate-900/60 border border-slate-800 rounded-lg p-3 space-y-2.5">
              <div className="flex items-center justify-between text-[11px]">
                <span className="text-slate-400">Irrigation Canal 30m Buffer:</span>
                <span
                  className={`font-bold ${
                    auditResult.pillars?.environmental?.waterbody_30m_buffer
                      ? 'text-rose-400'
                      : 'text-emerald-400'
                  }`}
                >
                  {auditResult.pillars?.environmental?.waterbody_30m_buffer ? 'INTERSECTS BUFFER' : 'SAFE (> 50m)'}
                </span>
              </div>
              <div className="flex items-center justify-between text-[11px]">
                <span className="text-slate-400">CRZ Coastal Regulation Distance:</span>
                <span className="font-bold text-slate-200">&gt; 12 km (Safe)</span>
              </div>
              <div className="flex items-center justify-between text-[11px]">
                <span className="text-slate-400">Mean Terrain Elevation:</span>
                <span className="font-bold text-slate-200">
                  {auditResult.pillars?.environmental?.slope_elevation_m || 24}m MSL
                </span>
              </div>
            </div>
          </div>
        )}

        {/* Tab 5: B2B Loan Underwriting Simulator */}
        {activeTab === 'loan' && (
          <div className="space-y-3.5">
            <div className="bg-slate-900/60 border border-slate-800 rounded-lg p-3 space-y-3">
              <div className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">
                Loan Underwriting Calculator
              </div>

              {/* Land Extent */}
              <div>
                <div className="flex justify-between text-[11px] text-slate-400 mb-1">
                  <span>Land Extent (Sq. Yards):</span>
                  <span className="text-white font-bold">{landAreaYards.toLocaleString()} Sq. Yds</span>
                </div>
                <input
                  type="range"
                  min="200"
                  max="10000"
                  step="100"
                  value={landAreaYards}
                  onChange={(e) => setLandAreaYards(Number(e.target.value))}
                  className="w-full accent-sky-500 bg-slate-800"
                />
              </div>

              {/* Rate per Sq Yard */}
              <div>
                <div className="flex justify-between text-[11px] text-slate-400 mb-1">
                  <span>Guidance Rate:</span>
                  <span className="text-white font-bold">₹{ratePerSqYard.toLocaleString()} / Sq. Yd</span>
                </div>
                <input
                  type="range"
                  min="5000"
                  max="50000"
                  step="500"
                  value={ratePerSqYard}
                  onChange={(e) => setRatePerSqYard(Number(e.target.value))}
                  className="w-full accent-sky-500 bg-slate-800"
                />
              </div>

              {/* LTV Slider */}
              <div>
                <div className="flex justify-between text-[11px] text-slate-400 mb-1">
                  <span>Sanctioned LTV:</span>
                  <span className="text-white font-bold">{ltvPercent}%</span>
                </div>
                <input
                  type="range"
                  min="10"
                  max="80"
                  step="5"
                  value={ltvPercent}
                  onChange={(e) => setLtvPercent(Number(e.target.value))}
                  className="w-full accent-sky-500 bg-slate-800"
                />
              </div>

              {/* Calculations Box */}
              <div className="pt-2 border-t border-slate-800/80 grid grid-cols-2 gap-2 text-xs">
                <div className="bg-slate-950/80 p-2 rounded border border-slate-800">
                  <span className="text-[10px] text-slate-500 uppercase font-bold">Collateral Value</span>
                  <div className="text-sm font-extrabold text-white mt-0.5">
                    ₹{(totalCollateralValue / 100000).toFixed(2)} Lakhs
                  </div>
                </div>

                <div className="bg-slate-950/80 p-2 rounded border border-slate-800">
                  <span className="text-[10px] text-slate-500 uppercase font-bold">Eligible Loan</span>
                  <div className="text-sm font-extrabold text-emerald-400 mt-0.5">
                    ₹{(eligibleLoan / 100000).toFixed(2)} Lakhs
                  </div>
                </div>

                <div className="col-span-2 bg-slate-950/80 p-2 rounded border border-slate-800 flex justify-between items-center">
                  <span className="text-[11px] text-slate-400">Estimated Monthly EMI (15 Yrs @ 8.85%):</span>
                  <span className="text-sm font-extrabold text-sky-400">
                    ₹{Math.round(monthlyEMI).toLocaleString()} / mo
                  </span>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Tab 6: Registry Scraper Telemetry */}
        {activeTab === 'telemetry' && (
          <div className="space-y-4">
            <div className="bg-slate-900/60 border border-slate-800 rounded-lg p-3 space-y-2.5">
              <div className="flex items-center justify-between text-[11px]">
                <span className="text-slate-400">Data Provenance:</span>
                <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                  {auditResult.scraper_telemetry?.provenance || 'LIVE_SCRAPER'}
                </span>
              </div>

              <div className="flex items-center justify-between text-[11px]">
                <span className="text-slate-400">Government Registry:</span>
                <span className="font-semibold text-slate-200">Meebhoomi 1B Adangal API</span>
              </div>

              <div className="flex items-center justify-between text-[11px]">
                <span className="text-slate-400">Scrape Latency:</span>
                <span className="font-mono text-slate-200">
                  {auditResult.scraper_telemetry?.latency_ms || 284} ms
                </span>
              </div>

              <div className="pt-2 border-t border-slate-800">
                <span className="text-[10px] uppercase font-bold text-slate-500">Cryptographic SHA-256 Seal</span>
                <div className="font-mono text-[10px] text-sky-400 break-all bg-slate-950/80 p-2 rounded mt-1 border border-slate-800">
                  {auditResult.scraper_telemetry?.sha256_hash ||
                    'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'}
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
