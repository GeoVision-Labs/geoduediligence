import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  FileSearch,
  FileUp,
  Loader2,
  MapPin,
  X,
  XCircle,
} from 'lucide-react';
import { api, DocumentVerifyResponse } from '../services/api';
import { AuditResult } from '../types';

interface DocumentVerifyModalProps {
  isOpen: boolean;
  onClose: () => void;
  onApplyAuditResult: (result: AuditResult) => void;
}

const MAX_PDF_BYTES = 15 * 1024 * 1024;

export const DocumentVerifyModal: React.FC<DocumentVerifyModalProps> = ({
  isOpen,
  onClose,
  onApplyAuditResult,
}) => {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [villageOverride, setVillageOverride] = useState('');
  const [surveyOverride, setSurveyOverride] = useState('');
  const [isVerifying, setIsVerifying] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [response, setResponse] = useState<DocumentVerifyResponse | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setErrorMsg(null);
    setResponse(null);
    const file = e.target.files?.[0] || null;
    if (!file) {
      setSelectedFile(null);
      return;
    }
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setErrorMsg('Only .pdf files are supported.');
      setSelectedFile(null);
      return;
    }
    if (file.size === 0) {
      setErrorMsg('Selected PDF file is empty.');
      setSelectedFile(null);
      return;
    }
    if (file.size > MAX_PDF_BYTES) {
      setErrorMsg('PDF file exceeds the 15 MB upload limit.');
      setSelectedFile(null);
      return;
    }
    setSelectedFile(file);
  };

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setErrorMsg('Please select an EC or Sale Deed PDF first.');
      return;
    }
    setIsVerifying(true);
    setErrorMsg(null);
    try {
      const data = await api.verifyDocumentPdf(selectedFile, {
        village_name: villageOverride,
        survey_number: surveyOverride,
      });
      setResponse(data);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Document verification failed.');
    } finally {
      setIsVerifying(false);
    }
  };

  const statusMeta = response
    ? response.cross_check_status === 'MATCHED_CLEAR'
      ? {
          label: 'Matched — No GIS Conflicts Found',
          cls: 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300',
          icon: <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />,
        }
      : response.cross_check_status === 'CRITICAL_CONFLICT'
        ? {
            label: 'Critical Conflict Detected',
            cls: 'bg-rose-500/10 border-rose-500/30 text-rose-300',
            icon: <XCircle className="w-4 h-4 text-rose-400 shrink-0" />,
          }
        : {
            label:
              response.cross_check_status === 'EXTRACTION_INCOMPLETE'
                ? 'Incomplete Extraction — Manual Override Needed'
                : 'Discrepancies Found',
            cls: 'bg-amber-500/10 border-amber-500/30 text-amber-200',
            icon: <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />,
          }
    : null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-3 sm:p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="doc-verify-title"
    >
      <div className="w-full max-w-2xl max-h-[90dvh] flex flex-col rounded-xl border border-slate-800 bg-slate-950 text-slate-100 shadow-2xl overflow-hidden">
        {/* Modal Header */}
        <div className="px-4 sm:px-5 py-3.5 border-b border-slate-800 bg-slate-900 flex items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-2.5 min-w-0">
            <FileSearch className="w-5 h-5 text-sky-400 shrink-0" />
            <div className="min-w-0">
              <h2 id="doc-verify-title" className="text-sm sm:text-base font-semibold text-slate-100 truncate">
                EC &amp; Sale Deed Cross-Verification
              </h2>
              <p className="text-xs text-slate-400 truncate">
                Extract parcel details from a PDF and cross-check against VMRDA GIS &amp; Section 22A
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close document verification modal"
            className="p-2 rounded-md text-slate-400 hover:text-white hover:bg-slate-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Modal Body */}
        <div className="flex-1 overflow-y-auto p-4 sm:p-5 space-y-4 text-xs sm:text-sm">
          <form onSubmit={handleVerify} className="space-y-3">
            <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-3.5 space-y-3">
              <label className="block">
                <span className="block text-xs font-medium text-slate-300 mb-1.5">
                  Upload Encumbrance Certificate (EC) or Sale Deed (.pdf, max 15 MB)
                </span>
                <div className="flex items-center gap-2">
                  <label className="cursor-pointer min-h-10 px-3 py-2 rounded-md bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs font-medium text-slate-200 inline-flex items-center gap-2 focus-within:outline focus-within:outline-2 focus-within:outline-sky-400">
                    <FileUp className="w-4 h-4 text-sky-400" />
                    <span>{selectedFile ? 'Change PDF' : 'Choose PDF File'}</span>
                    <input
                      type="file"
                      accept=".pdf,application/pdf"
                      onChange={handleFileChange}
                      className="sr-only"
                    />
                  </label>
                  <span className="text-xs text-slate-400 truncate">
                    {selectedFile ? `${selectedFile.name} (${(selectedFile.size / 1024).toFixed(0)} KB)` : 'No file selected'}
                  </span>
                </div>
              </label>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                <div>
                  <label htmlFor="doc-village-override" className="block text-xs font-medium text-slate-400 mb-1">
                    Village override (optional)
                  </label>
                  <input
                    id="doc-village-override"
                    type="text"
                    value={villageOverride}
                    onChange={(e) => setVillageOverride(e.target.value)}
                    placeholder="Auto-detected from PDF"
                    className="w-full min-h-9 px-2.5 py-1.5 rounded-md bg-slate-950 border border-slate-800 text-xs text-slate-100 placeholder:text-slate-600 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
                  />
                </div>
                <div>
                  <label htmlFor="doc-survey-override" className="block text-xs font-medium text-slate-400 mb-1">
                    Survey No. override (optional)
                  </label>
                  <input
                    id="doc-survey-override"
                    type="text"
                    value={surveyOverride}
                    onChange={(e) => setSurveyOverride(e.target.value)}
                    placeholder="Auto-detected from PDF"
                    className="w-full min-h-9 px-2.5 py-1.5 rounded-md bg-slate-950 border border-slate-800 text-xs text-slate-100 placeholder:text-slate-600 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
                  />
                </div>
              </div>

              <div className="flex items-center justify-end pt-1">
                <button
                  type="submit"
                  disabled={!selectedFile || isVerifying}
                  className="min-h-10 px-4 py-2 rounded-md bg-sky-600 hover:bg-sky-500 disabled:bg-slate-800 disabled:text-slate-500 text-white text-xs font-semibold inline-flex items-center gap-2 transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
                >
                  {isVerifying ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      <span>Extracting &amp; Cross-Checking...</span>
                    </>
                  ) : (
                    <>
                      <FileSearch className="w-4 h-4" />
                      <span>Extract &amp; Cross-Verify</span>
                    </>
                  )}
                </button>
              </div>
            </div>
          </form>

          {errorMsg && (
            <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200">
              {errorMsg}
            </div>
          )}

          {response && (
            <div className="space-y-3">
              {statusMeta && (
                <div className={`rounded-lg border px-3.5 py-2.5 flex items-center gap-2.5 text-xs font-semibold ${statusMeta.cls}`}>
                  {statusMeta.icon}
                  <span>{statusMeta.label}</span>
                  <span className="ml-auto font-normal text-slate-300">
                    {response.page_count} page{response.page_count === 1 ? '' : 's'} ·{' '}
                    {response.extraction_method === 'ocr_fallback'
                      ? 'OCR fallback'
                      : response.extraction_method === 'pdf_text'
                        ? 'PDF text'
                        : 'No text extracted'}
                  </span>
                </div>
              )}

              {/* Extracted Fields */}
              <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-3.5">
                <h3 className="text-xs font-semibold text-slate-300 mb-2">Extracted Document Metadata</h3>
                <dl className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 text-xs">
                  <div>
                    <dt className="text-slate-400">Document Type</dt>
                    <dd className="font-medium text-slate-100">{response.extracted.document_type}</dd>
                  </div>
                  <div>
                    <dt className="text-slate-400">Village</dt>
                    <dd className="font-medium text-slate-100">{response.extracted.village_name || 'Not detected'}</dd>
                  </div>
                  <div>
                    <dt className="text-slate-400">Survey No.</dt>
                    <dd className="font-medium text-slate-100">{response.extracted.survey_number || 'Not detected'}</dd>
                  </div>
                  <div>
                    <dt className="text-slate-400">Extent (Acres)</dt>
                    <dd className="font-medium text-slate-100">
                      {response.extracted.extent_acres != null ? `${response.extracted.extent_acres} ac` : 'Not detected'}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-400">Document / Reg No.</dt>
                    <dd className="font-medium text-slate-100">{response.extracted.document_number || 'Not detected'}</dd>
                  </div>
                  <div>
                    <dt className="text-slate-400">LP Reference</dt>
                    <dd className="font-medium text-slate-100">{response.extracted.lp_number || 'Not detected'}</dd>
                  </div>
                </dl>
              </div>

              {/* Discrepancies */}
              {response.discrepancies.length > 0 && (
                <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-3.5 space-y-2">
                  <h3 className="text-xs font-semibold text-slate-300">Cross-Verification Findings</h3>
                  {response.discrepancies.map((item, idx) => (
                    <div
                      key={idx}
                      className={`rounded-md border px-3 py-2 text-xs ${
                        item.severity === 'CRITICAL'
                          ? 'border-rose-500/30 bg-rose-500/10 text-rose-200'
                          : 'border-amber-500/30 bg-amber-500/10 text-amber-200'
                      }`}
                    >
                      <span className="font-semibold">{item.field}: </span>
                      <span>{item.message}</span>
                    </div>
                  ))}
                </div>
              )}

              {/* Load in Inspector & Map */}
              {response.audit_result && (
                <div className="flex items-center justify-between gap-3 rounded-lg border border-slate-800 bg-slate-900 px-3.5 py-2.5">
                  <div className="text-xs">
                    <div className="font-semibold text-slate-100">
                      {response.audit_result.village}, Sy No. {response.audit_result.survey_number}
                    </div>
                    <div className="text-slate-400">
                      Grade {response.audit_result.risk_grade} · Risk Score {response.audit_result.composite_risk_score}/100
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      if (response.audit_result) {
                        onApplyAuditResult(response.audit_result);
                        onClose();
                      }
                    }}
                    className="min-h-9 px-3 py-1.5 rounded-md bg-sky-600 hover:bg-sky-500 text-white text-xs font-semibold inline-flex items-center gap-1.5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-400"
                  >
                    <MapPin className="w-3.5 h-3.5" />
                    <span>Open in Inspector &amp; Map</span>
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
