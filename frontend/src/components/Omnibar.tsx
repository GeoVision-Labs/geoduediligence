import React, { useState } from 'react';
import { Search, Loader2, AlertCircle, CheckCircle2, ChevronDown } from 'lucide-react';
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
  const [examplesOpen, setExamplesOpen] = useState(false);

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
    <div className="bg-slate-900/95 border-b border-slate-800 px-3 sm:px-5 py-3 backdrop-blur z-30">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        {/* Input Parameters Bar */}
        <form onSubmit={handleSubmit} className="flex flex-wrap items-end gap-2.5 flex-1" aria-label="Find a parcel">
          <div className="min-w-[130px]">
            <label htmlFor="district" className="mb-1 block text-xs font-medium text-slate-300">District</label>
            <div id="district" className="flex h-10 items-center bg-slate-950 border border-slate-700 rounded-md px-3 text-sm text-slate-100">{district}</div>
          </div>

          <div className="min-w-[150px]">
            <label htmlFor="mandal" className="mb-1 block text-xs font-medium text-slate-300">Mandal</label>
            <select
              id="mandal"
              value={mandal}
              onChange={(e) => setMandal(e.target.value)}
              className="h-10 w-full rounded-md border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 cursor-pointer"
            >
              <option value="Nakkapalle" className="bg-slate-900">Nakkapalle</option>
              <option value="Payakaraopeta" className="bg-slate-900">Payakaraopeta</option>
              <option value="S.Rayavaram (Sarvasiddhi Rayavaram)" className="bg-slate-900">S.Rayavaram</option>
            </select>
          </div>

          <div className="min-w-[190px] flex-1 sm:flex-none">
            <label htmlFor="village" className="mb-1 block text-xs font-medium text-slate-300">Village</label>
            <select
              id="village"
              value={selectedVillage}
              onChange={(e) => onVillageChange(e.target.value)}
              className="h-10 w-full rounded-md border border-slate-700 bg-slate-950 px-3 text-sm text-slate-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 cursor-pointer"
            >
              {villages.map((v) => (
                <option key={v.name} value={v.name} className="bg-slate-900">
                  {v.name} ({v.parcel_count} parcels)
                </option>
              ))}
            </select>
          </div>

          <div className="w-36">
            <label htmlFor="survey-number" className="mb-1 block text-xs font-medium text-slate-300">Survey number</label>
            <input
              id="survey-number"
              type="text"
              inputMode="text"
              placeholder="e.g. 69"
              value={surveyNumber}
              onChange={(e) => onSurveyChange(e.target.value)}
              className="h-10 w-full rounded-md border border-slate-700 bg-slate-950 px-3 text-sm font-semibold text-slate-100 placeholder:text-slate-400 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
            />
          </div>

          <button
            type="submit"
            disabled={loading || !surveyNumber}
            className="h-10 px-4 rounded-md bg-sky-600 hover:bg-sky-500 disabled:bg-slate-800 disabled:text-slate-400 text-white font-semibold text-sm transition-all flex items-center gap-1.5 shadow-md shadow-sky-600/20 active:scale-95 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-300"
          >
            {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Search className="w-3.5 h-3.5" />}
            <span>Verify Parcel</span>
          </button>
        </form>

        <div className="relative text-xs">
          <button type="button" aria-expanded={examplesOpen} onClick={() => setExamplesOpen(!examplesOpen)} className="h-10 rounded-md border border-slate-700 bg-slate-950 px-3 text-sm font-medium text-slate-200 hover:bg-slate-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 flex items-center gap-2"><span>Examples</span><ChevronDown className={`h-4 w-4 transition-transform ${examplesOpen ? 'rotate-180' : ''}`} /></button>
          {examplesOpen && <div className="absolute right-0 top-full mt-2 z-50 flex w-64 flex-col gap-1 rounded-lg border border-slate-700 bg-slate-950 p-2 shadow-2xl" role="group" aria-label="Sample parcel scenarios">

          <button
            onClick={() => loadScenario('Kagitha', '69', 'Nakkapalle')}
            className="rounded px-3 py-2 text-left text-sm font-medium text-emerald-300 hover:bg-slate-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 flex items-center gap-2 transition"
            title="Kagitha Sy 69 — Clean R-1 Residential Zone"
          >
            <CheckCircle2 className="w-3 h-3" />
            <span>Kagitha Sy 69 (R-1)</span>
          </button>

          <button
            onClick={() => loadScenario('Nakkapalle', '8', 'Nakkapalle')}
            className="rounded px-3 py-2 text-left text-sm font-medium text-rose-300 hover:bg-slate-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 flex items-center gap-2 transition"
            title="Nakkapalle Sy 8 — WZ-1 Waterbody & 18M Widening Prohibition"
          >
            <AlertCircle className="w-3 h-3" />
            <span>Nakkapalle Sy 8 (WZ-1)</span>
          </button>

          <button
            onClick={() => loadScenario('G.Jagannadhapuram', 'S184', 'Nakkapalle')}
            className="rounded px-3 py-2 text-left text-sm font-medium text-amber-300 hover:bg-slate-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 flex items-center gap-2 transition"
            title="G.Jagannadhapuram S184 — GZ-1 Forest Conservation Zone"
          >
            <AlertCircle className="w-3 h-3" />
            <span>Forest S184 (GZ-1)</span>
          </button>
          </div>}
        </div>
      </div>
    </div>
  );
};
