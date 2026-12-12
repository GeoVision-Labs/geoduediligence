import React from 'react';
import { ShieldCheck, FileSpreadsheet, FileCode, CheckCircle2 } from 'lucide-react';

interface HeaderProps {
  onOpenBatch: () => void;
  activeReportId?: string;
}

export const Header: React.FC<HeaderProps> = ({ onOpenBatch }) => {
  return (
    <header className="h-14 border-b border-slate-800/80 bg-slate-950/95 backdrop-blur-md px-5 flex items-center justify-between sticky top-0 z-40 select-none">
      {/* Brand & Identity */}
      <div className="flex items-center gap-3">
        <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-sky-600 via-blue-600 to-indigo-700 p-0.5 flex items-center justify-center shadow-lg shadow-sky-500/10 border border-sky-400/30">
          <ShieldCheck className="w-5 h-5 text-white" />
        </div>
        <div>
          <div className="flex items-center gap-2">
            <span className="text-base font-extrabold tracking-tight text-white font-sans">
              GeoDueDiligence<span className="text-sky-400">.ai</span>
            </span>
            <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-sky-500/10 text-sky-400 border border-sky-500/20 tracking-wider uppercase">
              VMRDA 2041 • Part 1
            </span>
          </div>
          <p className="text-[11px] text-slate-400 flex items-center gap-1.5 font-medium">
            <span>Autonomous Land Intelligence & Title Verification</span>
            <span className="text-slate-600">•</span>
            <span className="text-slate-300">Part 1 Sheet (Anakapalli Corridor)</span>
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
          <span>Cadastral Index: <strong className="text-slate-200">14,367 Part 1 Parcels</strong></span>
        </div>

        <div className="border-l border-slate-800 pl-4 text-[11px] text-slate-400">
          <span>Tenant: <strong className="text-slate-200">HDFC Capital Underwriting</strong></span>
        </div>
      </div>

      {/* Action Controls */}
      <div className="flex items-center gap-2.5">
        <button
          onClick={onOpenBatch}
          className="px-3 py-1.5 rounded-md bg-indigo-500/10 hover:bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 font-medium text-xs transition-all flex items-center gap-1.5 shadow-sm active:scale-95"
        >
          <FileSpreadsheet className="w-3.5 h-3.5 text-indigo-400" />
          <span>Batch Portfolio Audit</span>
        </button>

        <a
          href="/docs"
          target="_blank"
          rel="noreferrer"
          className="px-3 py-1.5 rounded-md bg-slate-900 hover:bg-slate-800 text-slate-300 border border-slate-800 font-medium text-xs transition-all flex items-center gap-1.5"
        >
          <FileCode className="w-3.5 h-3.5 text-slate-400" />
          <span className="hidden sm:inline">API Reference</span>
        </a>
      </div>
    </header>
  );
};
