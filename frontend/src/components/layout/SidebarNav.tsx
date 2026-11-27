import React, { useRef } from 'react';
import { FileText, FolderPlus, Layers, FileCode, UploadCloud, Zap } from 'lucide-react';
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
    <aside className="w-full h-full liquid-glass border-r border-white/[0.08] flex flex-col shrink-0 select-none">
      {/* Section Header */}
      <div className="p-3.5 border-b border-white/[0.08] flex items-center justify-between">
        <div className="flex items-center space-x-2 text-xs font-semibold text-slate-200 tracking-wider">
          <div className="w-5 h-5 rounded-md bg-cyan-500/15 border border-cyan-400/30 flex items-center justify-center">
            <Layers className="w-3 h-3 text-cyan-400" />
          </div>
          <span className="font-mono uppercase text-[11px] tracking-wider text-slate-300">Package Sheets</span>
        </div>
        <span className="glass-badge bg-slate-900/60 border-white/[0.08] text-slate-400">
          {documents.length} Files
        </span>
      </div>

      {/* Document Tree */}
      <div className="flex-1 overflow-y-auto p-2.5 space-y-1.5">
        {documents.length === 0 ? (
          <div className="p-6 text-center text-slate-500 text-xs border border-dashed border-white/10 rounded-xl m-2 bg-white/[0.02]">
            <UploadCloud className="w-8 h-8 mx-auto text-slate-600 mb-2 animate-bounce" />
            <p className="font-medium text-slate-300">No documents ingested</p>
            <p className="text-[11px] mt-1 text-slate-500">Drag blueprints, CAD DXF or schedules</p>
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
                className={`w-full text-left p-2.5 rounded-xl text-xs flex items-center justify-between group transition-all duration-180 font-mono ${
                  isActive
                    ? 'bg-cyan-500/15 border border-cyan-400/40 text-cyan-200 shadow-[0_4px_16px_rgba(0,210,238,0.18),inset_0_1px_0_0_rgba(255,255,255,0.2)] font-semibold'
                    : 'hover:bg-white/[0.05] border border-transparent text-slate-400 hover:text-slate-200 hover:border-white/[0.08]'
                }`}
              >
                <div className="flex items-center space-x-2.5 truncate">
                  <div className={`p-1 rounded-md ${isActive ? 'bg-cyan-500/20 text-cyan-300' : 'bg-slate-800/60 text-slate-400'}`}>
                    {isCAD ? (
                      <FileCode className="w-3.5 h-3.5" />
                    ) : (
                      <FileText className="w-3.5 h-3.5" />
                    )}
                  </div>
                  <span className="truncate">{doc.filename}</span>
                </div>
                <span className={`text-[9px] px-1.5 py-0.5 rounded-full font-mono uppercase font-bold border ${
                  isActive
                    ? 'bg-cyan-950/80 border-cyan-500/50 text-cyan-300'
                    : 'bg-black/40 border-white/[0.06] text-slate-500'
                }`}>
                  {isSchedule ? 'SCHED' : isRegister ? 'REG' : isCAD ? 'CAD' : 'DWG'}
                </span>
              </button>
            );
          })
        )}
      </div>

      {/* Upload Zone & Audit Trigger */}
      <div className="p-3 border-t border-white/[0.08] liquid-glass-subtle space-y-2">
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
          className="w-full glass-btn text-xs py-2 px-3 rounded-xl flex items-center justify-center space-x-2 transition-all font-mono cursor-pointer"
        >
          <FolderPlus className="w-3.5 h-3.5 text-cyan-400" />
          <span>Upload Sheets (.pdf, .dxf)</span>
        </button>

        {runId && (
          <button
            onClick={() => runAudit(runId)}
            disabled={isAuditing}
            className="w-full glass-btn-primary text-xs py-2.5 px-3 rounded-xl flex items-center justify-center space-x-2 font-bold tracking-wide transition-all disabled:opacity-50 cursor-pointer shadow-lg"
          >
            {isAuditing ? (
              <span className="animate-pulse flex items-center space-x-1.5">
                <span className="w-2 h-2 rounded-full bg-cyan-300 animate-ping" />
                <span>Auditing Constraints...</span>
              </span>
            ) : (
              <span className="flex items-center space-x-1.5">
                <Zap className="w-3.5 h-3.5 fill-current" />
                <span>Execute Verification</span>
              </span>
            )}
          </button>
        )}
      </div>
    </aside>
  );
};
