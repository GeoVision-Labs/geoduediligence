import React, { useState } from 'react';
import { Search, Loader2, Navigation2, AlertCircle, CheckCircle2 } from 'lucide-react';
import { VillageSummary } from '../types';

interface OmnibarProps {
  villages: VillageSummary[];
  selectedVillage: string;
  surveyNumber: string;
  onVillageChange: (village: string) => void;
  onSurveyChange: (survey: string) => void;
  onAudit: (village: string, survey: string) => void;
  loading: boolean;
}

export const Omnibar: React.FC<OmnibarProps> = ({
  villages,
  selectedVillage,
  surveyNumber,
  onVillageChange,
  onSurveyChange,
  onAudit,
  loading,
}) => {
  const [district] = useState('Anakapalli');
  const [mandal, setMandal] = useState('Nakkapalle');

  const handleSubmit = (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!selectedVillage || !surveyNumber.trim()) return;
    onAudit(selectedVillage, surveyNumber.trim());
  };

  const loadScenario = (v: string, s: string, m?: string) => {
    if (m) setMandal(m);
    onVillageChange(v);
    onSurveyChange(s);
    onAudit(v, s);
  };

  return (
    <div className="bg-slate-900/90 border-b border-slate-800/80 px-5 py-2.5 backdrop-blur z-30">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        {/* Input Parameters Bar */}
        <form onSubmit={handleSubmit} className="flex flex-wrap items-center gap-2.5 flex-1">
          <div className="flex items-center bg-slate-950/80 border border-slate-800 rounded-md px-2.5 py-1 text-xs">
            <span className="text-[10px] font-semibold tracking-wider text-slate-500 uppercase mr-2">District:</span>
            <span className="text-slate-200 font-medium">{district}</span>
          </div>

          <div className="flex items-center bg-slate-950/80 border border-slate-800 rounded-md px-2.5 py-1 text-xs">
            <span className="text-[10px] font-semibold tracking-wider text-slate-500 uppercase mr-2">Mandal:</span>
            <select
              value={mandal}
              onChange={(e) => setMandal(e.target.value)}
              className="bg-transparent text-slate-200 font-medium focus:outline-none cursor-pointer"
            >
              <option value="Nakkapalle" className="bg-slate-900">Nakkapalle</option>
              <option value="Payakaraopeta" className="bg-slate-900">Payakaraopeta</option>
              <option value="S.Rayavaram (Sarvasiddhi Rayavaram)" className="bg-slate-900">S.Rayavaram</option>
            </select>
          </div>

          <div className="flex items-center bg-slate-950/80 border border-slate-800 rounded-md px-2.5 py-1 text-xs min-w-[200px]">
            <Navigation2 className="w-3.5 h-3.5 text-sky-400 mr-2 shrink-0" />
            <select
              value={selectedVillage}
              onChange={(e) => onVillageChange(e.target.value)}
              className="bg-transparent text-slate-200 font-medium focus:outline-none w-full cursor-pointer"
            >
              {villages.map((v) => (
                <option key={v.name} value={v.name} className="bg-slate-900">
                  {v.name} ({v.parcel_count} parcels)
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-center bg-slate-950/80 border border-slate-800 rounded-md px-3 py-1 text-xs w-36 focus-within:border-sky-500/80 transition-colors">
            <span className="text-[10px] font-semibold tracking-wider text-slate-500 uppercase mr-2 shrink-0">Sy No:</span>
            <input
              type="text"
              placeholder="e.g. 69"
              value={surveyNumber}
              onChange={(e) => onSurveyChange(e.target.value)}
              className="bg-transparent text-slate-100 font-semibold focus:outline-none w-full placeholder:text-slate-600"
            />
          </div>

          <button
            type="submit"
            disabled={loading || !surveyNumber}
            className="px-4 py-1.5 rounded-md bg-sky-600 hover:bg-sky-500 disabled:bg-slate-800 disabled:text-slate-600 text-white font-semibold text-xs transition-all flex items-center gap-1.5 shadow-md shadow-sky-600/20 active:scale-95"
          >
            {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Search className="w-3.5 h-3.5" />}
            <span>Verify Parcel</span>
          </button>
        </form>

        {/* Part 1 Benchmarks */}
        <div className="flex items-center gap-1.5 text-xs">
          <span className="text-[10px] font-semibold text-slate-500 uppercase tracking-wider mr-1 hidden xl:inline">
            Part 1 Benchmarks:
          </span>

          <button
            onClick={() => loadScenario('Kagitha', '69', 'Nakkapalle')}
            className="px-2.5 py-1 rounded bg-slate-950 hover:bg-slate-800 text-emerald-400 border border-emerald-500/30 text-[11px] font-medium flex items-center gap-1 transition"
            title="Kagitha Sy 69 — Clean R-1 Residential Zone"
          >
            <CheckCircle2 className="w-3 h-3" />
            <span>Kagitha Sy 69 (R-1)</span>
          </button>

          <button
            onClick={() => loadScenario('Nakkapalle', '8', 'Nakkapalle')}
            className="px-2.5 py-1 rounded bg-slate-950 hover:bg-slate-800 text-rose-400 border border-rose-500/30 text-[11px] font-medium flex items-center gap-1 transition"
            title="Nakkapalle Sy 8 — WZ-1 Waterbody & 18M Widening Prohibition"
          >
            <AlertCircle className="w-3 h-3" />
            <span>Nakkapalle Sy 8 (WZ-1)</span>
          </button>

          <button
            onClick={() => loadScenario('G.Jagannadhapuram', 'S184', 'Nakkapalle')}
            className="px-2.5 py-1 rounded bg-slate-950 hover:bg-slate-800 text-amber-400 border border-amber-500/30 text-[11px] font-medium flex items-center gap-1 transition"
            title="G.Jagannadhapuram S184 — GZ-1 Forest Conservation Zone"
          >
            <AlertCircle className="w-3 h-3" />
            <span>Forest S184 (GZ-1)</span>
          </button>
        </div>
      </div>
    </div>
  );
};
