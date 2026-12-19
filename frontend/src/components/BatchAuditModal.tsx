import React, { useEffect, useState } from 'react';
import {
  X,
  Upload,
  FileText,
  AlertCircle,
  Loader2,
  Download,
  KeyRound,
  Play,
} from 'lucide-react';
import { api, BatchJobStatus } from '../services/api';

interface BatchAuditModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSelectAudit: (village: string, survey: string) => void;
}

const MAX_CSV_BYTES = 5 * 1024 * 1024; // 5 MB

const CSV_TEMPLATE_CONTENT = [
  'case_ref,applicant_name,loan_amount_inr,district,mandal,village_name,survey_number,extent_acres',
  'CASE-001,Ramesh Kumar,2500000,Anakapalli,Nakkapalle,Kagitha,69,1.25',
  'CASE-002,Sita Devi,1800000,Anakapalli,Nakkapalle,Nakkapalle,8,0.75',
].join('\n');

export const BatchAuditModal: React.FC<BatchAuditModalProps> = ({
  isOpen,
  onClose,
}) => {
  const [apiKey, setApiKey] = useState('');
  const [batchTitle, setBatchTitle] = useState('VMRDA Portfolio Screen');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [serverError, setServerError] = useState<string | null>(null);
  const [isRunning, setIsRunning] = useState(false);
  const [isExporting, setIsExporting] = useState(false);
  const [job, setJob] = useState<BatchJobStatus | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  const trimmedKey = apiKey.trim();
  const isPolling = Boolean(
    job && (job.status === 'PENDING' || job.status === 'PROCESSING')
  );

  useEffect(() => {
    if (!isOpen || !job?.batch_id || !trimmedKey) return;
    if (job.status !== 'PENDING' && job.status !== 'PROCESSING') return;

    let cancelled = false;
    const poll = async () => {
      try {
        const updated = await api.getBatchStatus(job.batch_id, trimmedKey);
        if (!cancelled) {
          setJob(updated);
        }
      } catch (err) {
        if (!cancelled) {
          setServerError(
            err instanceof Error ? err.message : 'Failed to poll batch status.'
          );
        }
      }
    };

    const timerId = window.setInterval(poll, 750);
    return () => {
      cancelled = true;
      window.clearInterval(timerId);
    };
  }, [isOpen, job?.batch_id, job?.status, trimmedKey]);

  if (!isOpen) return null;

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setFileError(null);
    setServerError(null);
    const file = e.target.files?.[0] || null;
    if (!file) {
      setSelectedFile(null);
      return;
    }
    if (!file.name.toLowerCase().endsWith('.csv')) {
      setSelectedFile(null);
      setFileError('Please select a valid .csv file.');
      return;
    }
    if (file.size === 0) {
      setSelectedFile(null);
      setFileError('The selected CSV file is empty.');
      return;
    }
    if (file.size > MAX_CSV_BYTES) {
      setSelectedFile(null);
      setFileError('CSV file exceeds the 5 MB size limit.');
      return;
    }
    setSelectedFile(file);
  };

  const handleDownloadTemplate = () => {
    const blob = new Blob([CSV_TEMPLATE_CONTENT], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'vmrda_batch_template.csv';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const handleUploadCsv = async () => {
    if (!trimmedKey || !selectedFile || isRunning) return;
    setIsRunning(true);
    setServerError(null);
    try {
      const result = await api.batchUploadCsv(
        selectedFile,
        batchTitle.trim() || 'VMRDA Portfolio Screen',
        trimmedKey
      );
      setJob(result);
    } catch (err) {
      setServerError(err instanceof Error ? err.message : 'Batch CSV upload failed.');
    } finally {
      setIsRunning(false);
    }
  };

  const handleRunSampleBatch = async () => {
    if (!trimmedKey || isRunning) return;
    setIsRunning(true);
    setServerError(null);
    try {
      const result = await api.batchUnderwriteSample(trimmedKey);
      setJob(result);
    } catch (err) {
      setServerError(err instanceof Error ? err.message : 'Sample batch underwriting failed.');
    } finally {
      setIsRunning(false);
    }
  };

  const handleExportCsv = async () => {
    if (!job?.batch_id || !trimmedKey || isExporting) return;
    setIsExporting(true);
    setServerError(null);
    try {
      const blob = await api.exportBatchCsv(job.batch_id, trimmedKey);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${job.batch_id}_audited.csv`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (err) {
      setServerError(err instanceof Error ? err.message : 'Failed to export audited CSV.');
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-3 sm:p-4"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="batch-title"
        className="bg-slate-950 border border-slate-800 rounded-xl max-w-3xl w-full max-h-[90dvh] flex flex-col overflow-hidden"
      >
        {/* Modal Header */}
        <div className="flex items-start justify-between gap-3 px-4 sm:px-6 py-4 border-b border-slate-800 bg-slate-900/60 shrink-0">
          <div>
            <div className="flex items-center gap-2">
              <FileText className="w-5 h-5 text-sky-400 shrink-0" />
              <h2 id="batch-title" className="text-base font-semibold text-white">
                B2B Portfolio Underwriting (Batch CSV)
              </h2>
            </div>
            <p className="text-xs text-slate-400 mt-1">
              Screen multiple survey parcels across VMRDA Master Plan 2041 and Section 22A registries.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close batch audit dialog"
            className="min-h-9 min-w-9 flex items-center justify-center rounded-md text-slate-300 hover:bg-slate-800 hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Scrollable Body */}
        <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5">
          {/* API Key & Batch Title */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 bg-slate-900/50 border border-slate-800 rounded-lg p-3.5">
            <div>
              <label
                htmlFor="batch-api-key"
                className="flex items-center gap-1.5 text-xs font-medium text-slate-200 mb-1"
              >
                <KeyRound className="w-3.5 h-3.5 text-sky-400" />
                <span>Institutional API Key (X-API-Key)</span>
              </label>
              <input
                id="batch-api-key"
                type="password"
                autoComplete="off"
                placeholder="Enter your X-API-Key"
                value={apiKey}
                onChange={(e) => {
                  setApiKey(e.target.value);
                  setServerError(null);
                }}
                className="h-10 w-full rounded-md border border-slate-800 bg-slate-950 px-3 text-sm text-slate-100 placeholder:text-slate-500 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
              />
              {!trimmedKey && (
                <p className="text-xs text-slate-400 mt-1">
                  Enter an authorized API key to run batch underwriting.
                </p>
              )}
            </div>

            <div>
              <label
                htmlFor="batch-title-input"
                className="block text-xs font-medium text-slate-200 mb-1"
              >
                Batch Title
              </label>
              <input
                id="batch-title-input"
                type="text"
                value={batchTitle}
                onChange={(e) => setBatchTitle(e.target.value)}
                placeholder="e.g. VMRDA Q1 Portfolio"
                className="h-10 w-full rounded-md border border-slate-800 bg-slate-950 px-3 text-sm text-slate-100 placeholder:text-slate-500 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
              />
            </div>
          </div>

          {/* CSV Upload Zone */}
          <div className="border border-slate-800 rounded-lg p-4 bg-slate-900/40 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-sm font-semibold text-slate-100">Upload Portfolio CSV</h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Accepts .csv files up to 5 MB. Required columns: case_ref, applicant_name, loan_amount_inr, district, mandal, village_name, survey_number, extent_acres.
                </p>
              </div>
              <button
                type="button"
                onClick={handleDownloadTemplate}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md border border-slate-700 bg-slate-900 hover:bg-slate-800 text-xs font-medium text-slate-200 transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
              >
                <Download className="w-3.5 h-3.5 text-sky-400" />
                <span>Download CSV Template</span>
              </button>
            </div>

            <div className="flex flex-col sm:flex-row sm:items-center gap-3">
              <label className="flex-1 flex items-center gap-2.5 rounded-md border border-dashed border-slate-700 bg-slate-950/70 px-3 py-2.5 cursor-pointer hover:border-slate-600 transition-colors focus-within:outline focus-within:outline-2 focus-within:outline-sky-400">
                <Upload className="w-4 h-4 text-slate-400 shrink-0" />
                <span className="text-xs text-slate-300 truncate">
                  {selectedFile
                    ? `${selectedFile.name} (${(selectedFile.size / 1024).toFixed(1)} KB)`
                    : 'Choose a .csv file...'}
                </span>
                <input
                  type="file"
                  accept=".csv,text/csv"
                  onChange={handleFileChange}
                  className="sr-only"
                />
              </label>

              <button
                type="button"
                onClick={handleUploadCsv}
                disabled={!trimmedKey || !selectedFile || isRunning || isPolling}
                className="h-10 px-4 rounded-md bg-sky-600 hover:bg-sky-500 disabled:bg-slate-800 disabled:text-slate-400 text-white font-medium text-xs transition-colors flex items-center justify-center gap-1.5 border border-sky-500/40 disabled:border-slate-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 shrink-0"
              >
                {isRunning ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <Upload className="w-3.5 h-3.5" />
                )}
                <span>{isRunning ? 'Running Batch...' : 'Upload & Run CSV Batch'}</span>
              </button>
            </div>

            {fileError && (
              <div role="alert" className="text-xs text-rose-300 flex items-center gap-1.5">
                <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                <span>{fileError}</span>
              </div>
            )}
          </div>

          {/* Sample Batch Action */}
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 bg-slate-900/40 border border-slate-800 rounded-lg p-3.5">
            <div>
              <div className="text-xs font-medium text-slate-200">
                Or run the 5-parcel VMRDA sample batch against the backend API
              </div>
              <div className="text-xs text-slate-400 mt-0.5">
                Submits a 5-parcel BatchUnderwriteRequest using your API key.
              </div>
            </div>
            <button
              type="button"
              onClick={handleRunSampleBatch}
              disabled={!trimmedKey || isRunning || isPolling}
              className="h-10 px-4 rounded-md bg-slate-900 hover:bg-slate-800 disabled:bg-slate-900/50 disabled:text-slate-500 text-slate-100 border border-slate-700 font-medium text-xs transition-colors flex items-center justify-center gap-1.5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400 shrink-0"
            >
              {isRunning ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Play className="w-3.5 h-3.5 text-sky-400" />
              )}
              <span>Run Sample Batch (5 Parcels)</span>
            </button>
          </div>

          {/* Server Error Alert */}
          {serverError && (
            <div
              role="alert"
              className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-100 flex items-start gap-2"
            >
              <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
              <div className="min-w-0">
                <div className="font-semibold text-rose-200">Batch request failed</div>
                <p className="mt-0.5 text-rose-200/90 break-words">{serverError}</p>
              </div>
            </div>
          )}

          {/* Batch Job Results */}
          {job && (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold text-white">
                    {job.batch_title || 'Batch Results'} ·{' '}
                    <span className="font-mono text-xs text-slate-400">{job.batch_id}</span>
                  </h3>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Status: <span className="text-slate-200 font-medium">{job.status}</span> ·{' '}
                    Processed {job.processed_records} of {job.total_records} records
                  </p>
                </div>

                <button
                  type="button"
                  onClick={handleExportCsv}
                  disabled={isExporting || isPolling}
                  className="h-9 px-3 rounded-md bg-slate-900 hover:bg-slate-800 disabled:opacity-50 text-sky-300 border border-slate-700 font-medium text-xs transition-colors flex items-center gap-1.5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
                >
                  {isExporting ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <Download className="w-3.5 h-3.5" />
                  )}
                  <span>{isExporting ? 'Exporting...' : 'Export Audited CSV'}</span>
                </button>
              </div>

              {/* Live Progress Bar for Async Batch Polling */}
              {isPolling && (
                <div className="bg-slate-900/60 border border-slate-800 rounded-lg p-3 space-y-1.5">
                  <div className="flex items-center justify-between text-xs">
                    <span className="flex items-center gap-1.5 font-medium text-sky-300">
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      <span>Processing batch parcels...</span>
                    </span>
                    <span className="font-mono text-slate-300">
                      {job.processed_records} / {job.total_records}
                    </span>
                  </div>
                  <div
                    role="progressbar"
                    aria-label="Batch processing progress"
                    aria-valuemin={0}
                    aria-valuemax={Math.max(1, job.total_records)}
                    aria-valuenow={job.processed_records}
                    className="w-full h-2 rounded-full bg-slate-800 overflow-hidden"
                  >
                    <div
                      className="h-full bg-sky-500 transition-all duration-300"
                      style={{
                        width: `${
                          job.total_records > 0
                            ? Math.min(
                                100,
                                Math.round((job.processed_records / job.total_records) * 100)
                              )
                            : 0
                        }%`,
                      }}
                    />
                  </div>
                </div>
              )}

              {/* Summary Counts */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                <div className="bg-slate-900/60 border border-slate-800 rounded-lg p-2.5">
                  <div className="text-xs text-slate-400">Approved</div>
                  <div className="text-base font-semibold text-emerald-400 mt-0.5">
                    {job.approved_count}
                  </div>
                </div>
                <div className="bg-slate-900/60 border border-slate-800 rounded-lg p-2.5">
                  <div className="text-xs text-slate-400">Conditional</div>
                  <div className="text-base font-semibold text-amber-400 mt-0.5">
                    {job.conditional_count}
                  </div>
                </div>
                <div className="bg-slate-900/60 border border-slate-800 rounded-lg p-2.5">
                  <div className="text-xs text-slate-400">Rejected</div>
                  <div className="text-base font-semibold text-rose-400 mt-0.5">
                    {job.rejected_count}
                  </div>
                </div>
                <div className="bg-slate-900/60 border border-slate-800 rounded-lg p-2.5">
                  <div className="text-xs text-slate-400">Recommended Sanction</div>
                  <div className="text-base font-semibold text-sky-400 mt-0.5">
                    ₹{(job.total_recommended_sanction_inr / 100000).toFixed(2)} L
                  </div>
                </div>
              </div>

              {/* Results Table */}
              {job.results && job.results.length > 0 && (
                <div className="border border-slate-800 rounded-lg overflow-hidden bg-slate-900/60 max-h-64 overflow-y-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-950 text-slate-300 font-semibold border-b border-slate-800 sticky top-0">
                      <tr>
                        <th className="p-2.5">Case / Borrower</th>
                        <th className="p-2.5">Decision</th>
                        <th className="p-2.5">Grade</th>
                        <th className="p-2.5">Risk Score</th>
                        <th className="p-2.5 text-right">Max LTV / Sanction</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/60 text-slate-200">
                      {job.results.map((r, i) => (
                        <tr key={r.case_ref || i} className="hover:bg-slate-800/40">
                          <td className="p-2.5">
                            <div className="font-semibold text-white">{r.case_ref}</div>
                            <div className="text-slate-400">{r.borrower_name}</div>
                          </td>
                          <td className="p-2.5 font-medium">{r.decision}</td>
                          <td className="p-2.5">
                            <span
                              className={`px-2 py-0.5 rounded text-xs font-semibold ${
                                r.risk_grade === 'A'
                                  ? 'bg-emerald-500/20 text-emerald-300'
                                  : r.risk_grade === 'F'
                                  ? 'bg-rose-500/20 text-rose-300'
                                  : 'bg-amber-500/20 text-amber-300'
                              }`}
                            >
                              Grade {r.risk_grade}
                            </span>
                          </td>
                          <td className="p-2.5 font-mono">{Math.round(r.composite_risk_score)}/100</td>
                          <td className="p-2.5 text-right">
                            <div className="font-semibold text-sky-300">
                              {r.collateral_valuation?.max_recommended_ltv_pct != null
                                ? `${r.collateral_valuation.max_recommended_ltv_pct}%`
                                : '—'}
                            </div>
                            {r.collateral_valuation?.max_sanctionable_loan_amount_inr != null && (
                              <div className="text-slate-400">
                                ₹{(r.collateral_valuation.max_sanctionable_loan_amount_inr / 100000).toFixed(2)} L
                              </div>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
