import React from 'react';
import { X, Download, FileText, CheckCircle } from 'lucide-react';
import { useAuditStore } from '../../store/useAuditStore';
import { useProjectStore } from '../../store/useProjectStore';

interface RFIStudioModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const RFIStudioModal: React.FC<RFIStudioModalProps> = ({ isOpen, onClose }) => {
  const rfiMarkdown = useAuditStore((s) => s.rfiDraftMarkdown);
  const isDrafting = useAuditStore((s) => s.isDraftingRFI);
  const generateRFI = useAuditStore((s) => s.generateRFI);
  const runId = useProjectStore((s) => s.runId);

  if (!isOpen) return null;

  const handleDownloadMarkdown = () => {
    if (!rfiMarkdown) return;
    const blob = new Blob([rfiMarkdown], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `AIA_G716_RFI_${runId || '001'}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-md p-4 animate-in fade-in duration-150">
      <div className="liquid-glass-elevated max-w-3xl w-full h-[80vh] flex flex-col p-6 rounded-2xl shadow-2xl relative select-text animate-in zoom-in-95 duration-150">
        <button
          onClick={onClose}
          className="absolute top-4 right-4 text-slate-400 hover:text-white p-2 rounded-xl hover:bg-white/[0.08] transition-all"
        >
          <X className="w-5 h-5" />
        </button>

        {/* Modal Header */}
        <div className="flex items-center space-x-3.5 mb-4">
          <div className="w-11 h-11 rounded-xl bg-cyan-500/20 border border-cyan-400/40 flex items-center justify-center text-cyan-300 font-bold shadow-[0_0_15px_rgba(0,210,238,0.25)]">
            <FileText className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base font-bold text-white font-mono tracking-tight">
              Official AIA Document G716 — RFI Studio
            </h2>
            <p className="text-xs text-slate-400 font-mono">
              Automated Legal Contractual Engineering Inquiry
            </p>
          </div>
        </div>

        {/* Markdown Document Content */}
        <div className="flex-1 overflow-y-auto liquid-glass-subtle rounded-xl p-4 font-mono text-xs text-slate-200 whitespace-pre-wrap leading-relaxed shadow-inner border border-white/[0.06]">
          {isDrafting ? (
            <div className="flex items-center justify-center h-full text-cyan-300 animate-pulse font-mono space-x-2">
              <span className="w-2 h-2 rounded-full bg-cyan-400 animate-ping" />
              <span>Synthesizing cross-document evidence into AIA G716 narrative...</span>
            </div>
          ) : rfiMarkdown ? (
            rfiMarkdown
          ) : (
            <div className="text-center text-slate-500 py-12">
              <p>No RFI narrative generated yet.</p>
              <button
                onClick={() => runId && generateRFI(runId)}
                className="mt-3 glass-btn-primary px-4 py-2 rounded-xl text-xs font-mono font-bold"
              >
                Generate Draft Now
              </button>
            </div>
          )}
        </div>

        {/* Modal Actions */}
        <div className="flex items-center justify-between pt-4 border-t border-white/[0.08] mt-4">
          <span className="text-[11px] font-mono text-slate-400">
            AIA G716 Template · Ready for Professional Engineer (PE) Sign-Off
          </span>
          <div className="flex items-center space-x-2">
            <button
              onClick={handleDownloadMarkdown}
              disabled={!rfiMarkdown}
              className="glass-btn-primary text-xs px-4 py-2 rounded-xl font-mono font-bold flex items-center space-x-2 transition-all disabled:opacity-40"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Download (.md)</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
