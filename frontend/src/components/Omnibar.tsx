import React, { useMemo, useState } from 'react';
import {
  Search,
  Loader2,
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  SlidersHorizontal,
} from 'lucide-react';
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
  const [district, setDistrict] = useState<string>('');
  const [mandal, setMandal] = useState<string>('');
  const [examplesOpen, setExamplesOpen] = useState(false);
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);

  const districts = useMemo(() => {
    const unique = new Set<string>();
    for (const v of villages) {
      if (v.district) unique.add(v.district);
    }
    return Array.from(unique).sort((a, b) => a.localeCompare(b));
  }, [villages]);

  const activeDistrict = useMemo(() => {
    if (district && districts.includes(district)) return district;
    return '';
  }, [district, districts]);

  const mandals = useMemo(() => {
    const unique = new Set<string>();
    for (const v of villages) {
      if ((!activeDistrict || v.district === activeDistrict) && v.mandal) {
        unique.add(v.mandal);
      }
    }
    return Array.from(unique).sort((a, b) => a.localeCompare(b));
  }, [villages, activeDistrict]);

  const activeMandal = useMemo(() => {
    if (mandal && mandals.includes(mandal)) return mandal;
    return '';
  }, [mandal, mandals]);

  const filteredVillages = useMemo(() => {
    return villages.filter((v) => {
      if (activeDistrict && v.district !== activeDistrict) return false;
      if (activeMandal && v.mandal !== activeMandal) return false;
      return true;
    });
  }, [villages, activeDistrict, activeMandal]);

  const handleDistrictChange = (nextDistrict: string) => {
    setDistrict(nextDistrict);
    setMandal('');
    const nextVillages = villages.filter((v) => !nextDistrict || v.district === nextDistrict);
    if (nextVillages.length > 0 && !nextVillages.some((v) => v.name === selectedVillage)) {
      onVillageChange(nextVillages[0].name);
    }
  };

  const handleMandalChange = (nextMandal: string) => {
    setMandal(nextMandal);
    const nextVillages = villages.filter((v) => {
      if (activeDistrict && v.district !== activeDistrict) return false;
      if (nextMandal && v.mandal !== nextMandal) return false;
      return true;
    });
    if (nextVillages.length > 0 && !nextVillages.some((v) => v.name === selectedVillage)) {
      onVillageChange(nextVillages[0].name);
    }
  };

  const handleSubmit = (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!selectedVillage || !surveyNumber.trim()) return;
    onAudit(selectedVillage, surveyNumber.trim());
  };

  const loadScenario = (v: string, s: string) => {
    const matched = villages.find((item) => item.name === v);
    if (matched) {
      setDistrict(matched.district);
      setMandal(matched.mandal);
    }
    setExamplesOpen(false);
    onVillageChange(v);
    onSurveyChange(s);
    onAudit(v, s);
  };

  return (
    <div className="bg-slate-900/95 border-b border-slate-800 px-3 sm:px-5 py-3 backdrop-blur z-30">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-2.5">
        {/* Input Parameters Bar */}
        <form
          onSubmit={handleSubmit}
          className="flex flex-wrap items-end gap-2.5 flex-1"
          aria-label="Find a parcel"
        >
          <div
            className={`${
              mobileFiltersOpen ? 'block' : 'hidden'
            } md:block w-[calc(50%-0.3125rem)] md:w-auto md:min-w-[140px] order-5 md:order-1`}
          >
            <label htmlFor="district" className="mb-1 block text-xs font-medium text-slate-300">
              District
            </label>
            <select
              id="district"
              value={activeDistrict}
              onChange={(e) => handleDistrictChange(e.target.value)}
              className="h-10 w-full rounded-md border border-slate-800 bg-slate-950 px-3 text-sm text-slate-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-400 cursor-pointer"
            >
              <option value="" className="bg-slate-900">
                All Districts
              </option>
              {districts.map((d) => (
                <option key={d} value={d} className="bg-slate-900">
                  {d}
                </option>
              ))}
            </select>
          </div>

          <div
            className={`${
              mobileFiltersOpen ? 'block' : 'hidden'
            } md:block w-[calc(50%-0.3125rem)] md:w-auto md:min-w-[155px] order-6 md:order-2`}
          >
            <label htmlFor="mandal" className="mb-1 block text-xs font-medium text-slate-300">
              Mandal
            </label>
            <select
              id="mandal"
              value={activeMandal}
              onChange={(e) => handleMandalChange(e.target.value)}
              className="h-10 w-full rounded-md border border-slate-800 bg-slate-950 px-3 text-sm text-slate-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-400 cursor-pointer"
            >
              <option value="" className="bg-slate-900">
                All Mandals
              </option>
              {mandals.map((m) => (
                <option key={m} value={m} className="bg-slate-900">
                  {m}
                </option>
              ))}
            </select>
          </div>

          <div className="min-w-[160px] flex-1 md:flex-none md:min-w-[190px] order-1 md:order-3">
            <label htmlFor="village" className="mb-1 block text-xs font-medium text-slate-300">
              Village
            </label>
            <select
              id="village"
              value={selectedVillage}
              onChange={(e) => onVillageChange(e.target.value)}
              className="h-10 w-full rounded-md border border-slate-800 bg-slate-950 px-3 text-sm text-slate-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-400 cursor-pointer"
            >
              {filteredVillages.length === 0 ? (
                <option value="" className="bg-slate-900">
                  {villages.length === 0 ? 'Loading villages...' : 'No villages available'}
                </option>
              ) : (
                filteredVillages.map((v) => (
                  <option key={v.name} value={v.name} className="bg-slate-900">
                    {v.name} ({v.parcel_count} parcels)
                  </option>
                ))
              )}
            </select>
          </div>

          <div className="w-28 sm:w-36 order-2 md:order-4">
            <label htmlFor="survey-number" className="mb-1 block text-xs font-medium text-slate-300">
              Survey number
            </label>
            <input
              id="survey-number"
              type="text"
              inputMode="text"
              placeholder="e.g. 69"
              value={surveyNumber}
              onChange={(e) => onSurveyChange(e.target.value)}
              className="h-10 w-full rounded-md border border-slate-800 bg-slate-950 px-3 text-sm font-medium text-slate-100 placeholder:text-slate-500 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-400"
            />
          </div>

          <button
            type="submit"
            disabled={loading || !surveyNumber.trim() || !selectedVillage}
            className="h-10 px-3 sm:px-4 rounded-md bg-sky-600 hover:bg-sky-500 disabled:bg-slate-800 disabled:text-slate-400 text-white font-medium text-sm border border-sky-500/40 disabled:border-slate-700 transition-colors flex items-center gap-1.5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-400 order-3 md:order-5"
          >
            {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Search className="w-3.5 h-3.5" />}
            <span>{loading ? 'Reviewing...' : 'Review Parcel'}</span>
          </button>

          <button
            type="button"
            aria-expanded={mobileFiltersOpen}
            onClick={() => setMobileFiltersOpen((prev) => !prev)}
            className="md:hidden h-10 px-3 rounded-md border border-slate-800 bg-slate-950 text-xs font-medium text-slate-200 hover:bg-slate-800 transition-colors flex items-center gap-1.5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-400 order-4"
          >
            <SlidersHorizontal className="w-3.5 h-3.5 text-sky-400" />
            <span>Filters</span>
          </button>
        </form>

        <div className={`${mobileFiltersOpen ? 'block' : 'hidden'} md:block relative text-xs`}>
          <button
            type="button"
            aria-expanded={examplesOpen}
            onClick={() => setExamplesOpen(!examplesOpen)}
            className="h-10 rounded-md border border-slate-800 bg-slate-950 px-3 text-sm font-medium text-slate-200 hover:bg-slate-800 transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-400 flex items-center gap-2"
          >
            <span>Sample Parcels</span>
            <ChevronDown className={`h-4 w-4 transition-transform ${examplesOpen ? 'rotate-180' : ''}`} />
          </button>
          {examplesOpen && (
            <div
              className="absolute right-0 top-full mt-2 z-50 flex w-64 flex-col gap-1 rounded-lg border border-slate-800 bg-slate-950 p-2"
              role="group"
              aria-label="Sample parcel scenarios"
            >
              <button
                type="button"
                onClick={() => loadScenario('Kagitha', '69')}
                className="rounded px-3 py-2 text-left text-sm font-medium text-emerald-300 hover:bg-slate-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-400 flex items-center gap-2 transition-colors"
                title="Kagitha Sy 69 — Clean R-1 Residential Zone"
              >
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                <span>Kagitha Sy 69 (R-1)</span>
              </button>

              <button
                type="button"
                onClick={() => loadScenario('Nakkapalle', '8')}
                className="rounded px-3 py-2 text-left text-sm font-medium text-rose-300 hover:bg-slate-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-400 flex items-center gap-2 transition-colors"
                title="Nakkapalle Sy 8 — WZ-1 Waterbody & 18M Widening Prohibition"
              >
                <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                <span>Nakkapalle Sy 8 (WZ-1)</span>
              </button>

              <button
                type="button"
                onClick={() => loadScenario('G.Jagannadhapuram', 'S184')}
                className="rounded px-3 py-2 text-left text-sm font-medium text-amber-300 hover:bg-slate-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-400 flex items-center gap-2 transition-colors"
                title="G.Jagannadhapuram S184 — GZ-1 Forest Conservation Zone"
              >
                <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                <span>Forest S184 (GZ-1)</span>
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
