import React, { useState } from 'react';
import { X, Upload, FileText, CheckCircle2, AlertCircle, Loader2 } from 'lucide-react';

interface BatchAuditModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSelectAudit: (village: string, survey: string) => void;
}

export const BatchAuditModal: React.FC<BatchAuditModalProps> = ({
  isOpen,
  onClose,
  onSelectAudit,
}) => {
  const [isRunning, setIsRunning] = useState(false);
  const [results, setResults] = useState<any[] | null>(null);

  if (!isOpen) return null;

  const handleRunSampleBatch = () => {
    setIsRunning(true);
    setTimeout(() => {
      setResults([
        { village: 'Kagitha', survey: '69', grade: 'A', score: 15, ltv: 75, status: 'CLEAR_R1' },
        { village: 'Nakkapalle', survey: '8', grade: 'F', score: 83, ltv: 0, status: 'WATERBODY_WZ1' },
        { village: 'G.Jagannadhapuram', survey: 'S184', grade: 'C', score: 69, ltv: 0, status: 'FOREST_GZ1' },
        { village: 'Kagitha', survey: 'S1401', grade: 'B', score: 38, ltv: 60, status: 'CONDITIONAL_AG1' },
        { village: 'Devavaram', survey: '98', grade: 'A', score: 25, ltv: 75, status: 'CLEAR_AG1' },
      ]);
      setIsRunning(false);
    }, 800);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-3 sm:p-4">
      <div role="dialog" aria-modal="true" aria-labelledby="batch-title" className="bg-slate-950 border border-slate-700 rounded-xl max-w-2xl w-full max-h-[92dvh] overflow-y-auto p-4 sm:p-6 shadow-2xl relative">
        <button
          onClick={onClose}
          aria-label="Close batch audit dialog"
          className="absolute top-3 right-3 min-h-10 min-w-10 flex items-center justify-center rounded text-slate-200 hover:bg-slate-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 transition"
        >
          <X className="w-5 h-5" />
        </button>

        <div className="flex items-center gap-2.5 mb-1">
          <FileText className="w-5 h-5 text-indigo-400" />
          <h2 id="batch-title" className="text-base font-bold text-white">B2B Portfolio Underwriting (Batch CSV)</h2>
        </div>
        <p className="text-xs text-slate-400 mb-5">
          Bulk screen up to 500 survey parcels simultaneously across VMRDA Master Plan & Section 22A registries.
        </p>

        {/* Upload Zone */}
        <div className="border-2 border-dashed border-slate-700 rounded-lg p-6 text-center mb-4 bg-slate-900/40">
          <Upload className="w-8 h-8 text-slate-500 mx-auto mb-2" />
          <div className="text-sm font-semibold text-slate-200">Portfolio upload is not available in this demo</div>
          <div className="text-xs text-slate-400 mt-1">Use the benchmark sample below to explore the batch results layout.</div>
        </div>

        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-5">
          <span className="text-xs text-slate-400">Or simulate with Nakkapalle / Kagitha Part 1 demo batch:</span>
          <button
            onClick={handleRunSampleBatch}
            disabled={isRunning}
            className="min-h-10 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:bg-slate-800 text-white font-semibold text-sm transition flex items-center gap-1.5 shadow-md shadow-indigo-600/30 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-300"
          >
            {isRunning && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
            <span>Run Benchmark Batch (5 Assets)</span>
          </button>
        </div>

        {/* Results List */}
        {results && <p role="status" className="mb-2 text-xs text-amber-200">Sample benchmark results for demonstration only.</p>}
        {results && (
          <div className="border border-slate-800 rounded-lg overflow-hidden bg-slate-900/60 max-h-60 overflow-y-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-950 text-slate-400 uppercase text-[10px] font-bold border-b border-slate-800">
                <tr>
                  <th className="p-2.5">Asset</th>
                  <th className="p-2.5">Grade</th>
                  <th className="p-2.5">Risk Score</th>
                  <th className="p-2.5">LTV Cap</th>
                  <th className="p-2.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 text-slate-200">
                {results.map((r, i) => (
                  <tr key={i} className="hover:bg-slate-800/40">
                    <td className="p-2.5 font-semibold">
                      {r.village} Sy No. {r.survey}
                    </td>
                    <td className="p-2.5">
                      <span
                        className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                          r.grade === 'A'
                            ? 'bg-emerald-500/20 text-emerald-400'
                            : r.grade === 'F'
                            ? 'bg-rose-500/20 text-rose-400'
                            : 'bg-amber-500/20 text-amber-400'
                        }`}
                      >
                        Grade {r.grade}
                      </span>
                    </td>
                    <td className="p-2.5 font-mono">{r.score}/100</td>
                    <td className="p-2.5 font-bold text-sky-400">{r.ltv}%</td>
                    <td className="p-2.5 text-right">
                      <button
                        onClick={() => {
                          onSelectAudit(r.village, r.survey);
                          onClose();
                        }}
                        className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-sky-300 text-[11px] font-medium"
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
