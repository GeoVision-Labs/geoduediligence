import React from 'react';
import { ShieldCheck, FileSpreadsheet, FileCode, FileSearch } from 'lucide-react';

interface HeaderProps {
  onOpenBatch: () => void;
  onOpenDocVerify: () => void;
  activeReportId?: string;
}

export const Header: React.FC<HeaderProps> = ({ onOpenBatch, onOpenDocVerify }) => {
  return (
    <header className="min-h-14 border-b border-slate-800 bg-slate-950/95 backdrop-blur-md px-3 sm:px-5 py-2 flex items-center justify-between gap-3 sticky top-0 z-40">
      {/* Brand & Identity */}
      <div className="flex items-center gap-3 min-w-0">
        <div className="w-9 h-9 rounded-lg bg-slate-900 border border-slate-800 flex items-center justify-center shrink-0">
          <ShieldCheck className="w-5 h-5 text-sky-400" />
        </div>
        <div className="min-w-0">
          <span className="block text-sm sm:text-base font-semibold tracking-tight text-slate-100 whitespace-nowrap">
            GeoDueDiligence
          </span>
          <p className="hidden sm:block text-xs text-slate-400 font-medium truncate">
            VMRDA Parcel &amp; Planning Review
          </p>
        </div>
      </div>

      {/* Static Dataset Scope Badge */}
      <div className="hidden md:flex items-center">
        <span className="px-2.5 py-1 rounded-md text-xs font-medium bg-slate-900 text-slate-300 border border-slate-800 whitespace-nowrap">
          VMRDA 2041 Master Plan • P1–P6
        </span>
      </div>

      {/* Action Controls */}
      <div className="flex items-center gap-2.5 shrink-0">
        <button
          type="button"
          onClick={onOpenDocVerify}
          className="min-h-10 px-2.5 sm:px-3 rounded-md bg-slate-900 hover:bg-slate-800 text-slate-100 border border-slate-800 font-medium text-xs transition-colors flex items-center gap-1.5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-400"
        >
          <FileSearch className="w-3.5 h-3.5 text-sky-400" />
          <span className="hidden sm:inline">Verify Deed / EC</span>
          <span className="sm:hidden">Deed/EC</span>
        </button>

        <button
          type="button"
          onClick={onOpenBatch}
          className="min-h-10 px-2.5 sm:px-3 rounded-md bg-slate-900 hover:bg-slate-800 text-slate-100 border border-slate-800 font-medium text-xs transition-colors flex items-center gap-1.5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-400"
        >
          <FileSpreadsheet className="w-3.5 h-3.5 text-sky-400" />
          <span className="hidden sm:inline">Batch Audit</span>
          <span className="sm:hidden">Batch</span>
        </button>

        <a
          href="/docs"
          target="_blank"
          rel="noreferrer"
          className="min-h-10 px-2.5 sm:px-3 rounded-md bg-slate-900 hover:bg-slate-800 text-slate-200 border border-slate-800 font-medium text-xs transition-colors flex items-center gap-1.5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-400"
        >
          <FileCode className="w-3.5 h-3.5 text-slate-400" />
          <span className="hidden sm:inline">API Reference</span>
        </a>
      </div>
    </header>
  );
};
