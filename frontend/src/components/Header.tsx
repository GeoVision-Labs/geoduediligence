import React from 'react';
import { ShieldCheck, FileSpreadsheet, FileCode, CheckCircle2 } from 'lucide-react';

interface HeaderProps {
  onOpenBatch: () => void;
  activeReportId?: string;
}

export const Header: React.FC<HeaderProps> = ({ onOpenBatch }) => {
  return (
    <header className="min-h-14 border-b border-slate-800/80 bg-slate-950/95 backdrop-blur-md px-3 sm:px-5 py-2 flex items-center justify-between gap-3 sticky top-0 z-40">
      {/* Brand & Identity */}
      <div className="flex items-center gap-3">
        <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-sky-600 via-blue-600 to-indigo-700 p-0.5 flex items-center justify-center shadow-lg shadow-sky-500/10 border border-sky-400/30">
          <ShieldCheck className="w-5 h-5 text-white" />
        </div>
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className="text-sm sm:text-base font-extrabold tracking-tight text-white font-sans whitespace-nowrap">
              GeoDueDiligence<span className="text-sky-400">.ai</span>
            </span>
            <span className="hidden sm:inline px-2 py-0.5 rounded text-[10px] font-semibold bg-sky-500/10 text-sky-300 border border-sky-500/20 tracking-wider uppercase">
              VMRDA 2041 • Full Region
            </span>
          </div>
          <p className="hidden sm:flex text-xs text-slate-300 items-center gap-1.5 font-medium">
            <span>Land intelligence & title verification</span>
          </p>
        </div>
      </div>

      {/* Real-time Status & Enterprise Tenant */}
      <div className="hidden lg:flex items-center gap-5 text-xs text-slate-400">
        <div className="flex items-center gap-2 px-2.5 py-1 rounded-md bg-slate-900 border border-slate-800 text-slate-300">
          <div className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse"></div>
          <span className="text-[11px] font-medium">
            Registry Sync: <b className="text-slate-200">Meebhoomi 1B Live</b>
          </span>
        </div>

        <div className="flex items-center gap-1.5 text-[11px] text-slate-400 border-l border-slate-800 pl-4">
          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
          <span>Cadastral Index: <strong className="text-slate-200">VMRDA 2041 (P1–P6)</strong></span>
        </div>

        <div className="border-l border-slate-800 pl-4 text-[11px] text-slate-400">
          <span>Tenant: <strong className="text-slate-200">HDFC Capital Underwriting</strong></span>
        </div>
      </div>

      {/* Action Controls */}
      <div className="flex items-center gap-2.5">
        <button
          onClick={onOpenBatch}
          className="min-h-10 px-2.5 sm:px-3 rounded-md bg-indigo-500/10 hover:bg-indigo-500/20 text-indigo-200 border border-indigo-500/40 font-medium text-xs transition-all flex items-center gap-1.5 shadow-sm active:scale-95 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-300"
        >
          <FileSpreadsheet className="w-3.5 h-3.5 text-indigo-400" />
          <span className="hidden sm:inline">Batch Audit</span><span className="sm:hidden">Batch</span>
        </button>

        <a
          href="/docs"
          target="_blank"
          rel="noreferrer"
          className="min-h-10 px-2.5 sm:px-3 rounded-md bg-slate-900 hover:bg-slate-800 text-slate-200 border border-slate-700 font-medium text-xs transition-all flex items-center gap-1.5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-300"
        >
          <FileCode className="w-3.5 h-3.5 text-slate-400" />
          <span className="hidden sm:inline">API Reference</span>
        </a>
      </div>
    </header>
  );
};
