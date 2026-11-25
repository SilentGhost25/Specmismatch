import React, { useRef } from 'react';
import { FileText, FolderPlus, Layers, FileCode, CheckCircle2, AlertTriangle, UploadCloud } from 'lucide-react';
import { useProjectStore } from '../../store/useProjectStore';
import { useAuditStore } from '../../store/useAuditStore';

export const SidebarNav: React.FC = () => {
  const documents = useProjectStore((s) => s.documents);
  const activeDocId = useProjectStore((s) => s.activeDocId);
  const setActiveDocId = useProjectStore((s) => s.setActiveDocId);
  const uploadFiles = useProjectStore((s) => s.uploadFiles);
  const runId = useProjectStore((s) => s.runId);
  const runAudit = useAuditStore((s) => s.runAudit);
  const isAuditing = useAuditStore((s) => s.isAuditing);

  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      uploadFiles(Array.from(e.target.files));
    }
  };

  return (
    <aside className="w-64 bg-[#070A14] border-r border-slate-800/80 flex flex-col shrink-0 select-none">
      {/* Section Header */}
      <div className="p-3 border-b border-slate-800 flex items-center justify-between">
        <div className="flex items-center space-x-2 text-xs font-semibold text-slate-300 uppercase tracking-wider">
          <Layers className="w-3.5 h-3.5 text-cyan-400" />
          <span>Package Sheets</span>
        </div>
        <span className="text-[10px] font-mono text-slate-500 bg-slate-900 px-1.5 py-0.5 rounded border border-slate-800">
          {documents.length} Files
        </span>
      </div>

      {/* Document Tree */}
      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {documents.length === 0 ? (
          <div className="p-6 text-center text-slate-500 text-xs border border-dashed border-slate-800 rounded m-2">
            <UploadCloud className="w-8 h-8 mx-auto text-slate-600 mb-2" />
            <p className="font-medium text-slate-400">No documents ingested</p>
            <p className="text-[11px] mt-1 text-slate-500">Drag blueprints or schedules to begin audit</p>
          </div>
        ) : (
          documents.map((doc) => {
            const isActive = activeDocId === doc.doc_id;
            const isCAD = doc.filename.endsWith('.dxf');
            const isSchedule = doc.filename.toLowerCase().includes('schedule');
            const isRegister = doc.filename.toLowerCase().includes('register');

            return (
              <button
                key={doc.doc_id}
                onClick={() => setActiveDocId(doc.doc_id)}
                className={`w-full text-left p-2 rounded text-xs flex items-center justify-between group transition-all font-mono ${
                  isActive
                    ? 'bg-cyan-950/40 border border-cyan-500/40 text-cyan-200'
                    : 'hover:bg-slate-900/80 border border-transparent text-slate-400 hover:text-slate-200'
                }`}
              >
                <div className="flex items-center space-x-2 truncate">
                  {isCAD ? (
                    <FileCode className={`w-3.5 h-3.5 ${isActive ? 'text-cyan-400' : 'text-slate-500'}`} />
                  ) : (
                    <FileText className={`w-3.5 h-3.5 ${isActive ? 'text-cyan-400' : 'text-slate-500'}`} />
                  )}
                  <span className="truncate">{doc.filename}</span>
                </div>
                <span className="text-[9px] px-1 py-0.5 rounded bg-slate-900 border border-slate-800 text-slate-500 uppercase">
                  {isSchedule ? 'SCHED' : isRegister ? 'REG' : isCAD ? 'CAD' : 'DWG'}
                </span>
              </button>
            );
          })
        )}
      </div>

      {/* Drag & Drop Upload Zone & Audit Trigger */}
      <div className="p-3 border-t border-slate-800 bg-[#0A0E1A] space-y-2">
        <input
          type="file"
          ref={fileInputRef}
          onChange={handleFileChange}
          multiple
          accept=".pdf,.dxf,.csv"
          className="hidden"
        />
        <button
          onClick={() => fileInputRef.current?.click()}
          className="w-full bg-[#131B2E] hover:bg-slate-800 border border-slate-700/80 text-slate-200 text-xs py-2 rounded flex items-center justify-center space-x-1.5 transition-colors font-mono"
        >
          <FolderPlus className="w-3.5 h-3.5 text-slate-400" />
          <span>Upload Sheets (.pdf, .dxf)</span>
        </button>

        {runId && (
          <button
            onClick={() => runAudit(runId)}
            disabled={isAuditing}
            className="w-full bg-cyan-600 hover:bg-cyan-500 text-white text-xs py-2 rounded flex items-center justify-center space-x-1.5 font-bold tracking-wide transition-all shadow-lg shadow-cyan-950/50 disabled:opacity-50"
          >
            {isAuditing ? (
              <span className="animate-pulse">Auditing Constraints...</span>
            ) : (
              <span>⚡ Execute Verification</span>
            )}
          </button>
        )}
      </div>
    </aside>
  );
};
