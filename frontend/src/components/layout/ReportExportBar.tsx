import React from 'react';
import { Download, FileSpreadsheet, FileJson, FileText } from 'lucide-react';
import { projectApi } from '../../services/projectApi';

interface ReportExportBarProps {
  projectId: string | null;
  runId: string | null;
}

export const ReportExportBar: React.FC<ReportExportBarProps> = ({ projectId, runId }) => {
  const csvUrl = projectId && runId ? projectApi.getCsvExportUrl(projectId, runId) : null;
  const jsonUrl = projectId ? projectApi.getJsonExportUrl(projectId) : null;
  const htmlUrl = runId ? `/static/runs/${encodeURIComponent(runId)}/report.html` : null;

  return (
    <div className="flex items-center space-x-2 liquid-glass rounded-xl px-3 py-1.5 text-xs font-mono shadow-sm">
      <span className="text-slate-400 uppercase tracking-wider text-[10px] mr-1 flex items-center space-x-1.5 font-bold">
        <Download className="w-3.5 h-3.5 text-cyan-400" />
        <span>Export</span>
      </span>

      <a
        href={htmlUrl ?? '#'}
        target="_blank"
        rel="noreferrer"
        aria-disabled={!htmlUrl}
        onClick={(e) => { if (!htmlUrl) e.preventDefault(); }}
        className={`flex items-center space-x-1.5 px-2.5 py-1 rounded-lg border transition-all ${
          htmlUrl
            ? 'glass-btn hover:border-amber-400/50 text-slate-200 hover:text-white'
            : 'border-white/[0.04] text-slate-600 cursor-not-allowed'
        }`}
      >
        <FileText className="w-3.5 h-3.5 text-amber-400" />
        <span>HTML Report</span>
      </a>

      <a
        href={csvUrl ?? '#'}
        download
        aria-disabled={!csvUrl}
        onClick={(e) => { if (!csvUrl) e.preventDefault(); }}
        className={`flex items-center space-x-1.5 px-2.5 py-1 rounded-lg border transition-all ${
          csvUrl
            ? 'glass-btn hover:border-emerald-400/50 text-slate-200 hover:text-white'
            : 'border-white/[0.04] text-slate-600 cursor-not-allowed'
        }`}
      >
        <FileSpreadsheet className="w-3.5 h-3.5 text-emerald-400" />
        <span>Export CSV</span>
      </a>

      <a
        href={jsonUrl ?? '#'}
        download
        aria-disabled={!jsonUrl}
        onClick={(e) => { if (!jsonUrl) e.preventDefault(); }}
        className={`flex items-center space-x-1.5 px-2.5 py-1 rounded-lg border transition-all ${
          jsonUrl
            ? 'glass-btn hover:border-cyan-400/50 text-slate-200 hover:text-white'
            : 'border-white/[0.04] text-slate-600 cursor-not-allowed'
        }`}
      >
        <FileJson className="w-3.5 h-3.5 text-cyan-400" />
        <span>Export JSON</span>
      </a>
    </div>
  );
};
