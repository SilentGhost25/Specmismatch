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
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
      <div className="bg-[#0D1322] border border-slate-700 rounded-lg max-w-3xl w-full h-[80vh] flex flex-col p-6 shadow-2xl relative select-text">
        <button
          onClick={onClose}
          className="absolute top-4 right-4 text-slate-400 hover:text-white p-1 rounded hover:bg-slate-800"
        >
          <X className="w-5 h-5" />
        </button>

        {/* Modal Header */}
        <div className="flex items-center space-x-3 mb-4">
          <div className="w-10 h-10 rounded bg-cyan-950/60 border border-cyan-500/40 flex items-center justify-center text-cyan-400 font-bold">
            <FileText className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base font-bold text-white font-mono">
              Official AIA Document G716 — RFI Studio
            </h2>
            <p className="text-xs text-slate-400 font-mono">
              Automated Legal Contractual Engineering Inquiry
            </p>
          </div>
        </div>

        {/* Markdown Document Content */}
        <div className="flex-1 overflow-y-auto bg-[#070A14] border border-slate-800 rounded p-4 font-mono text-xs text-slate-200 whitespace-pre-wrap leading-relaxed shadow-inner">
          {isDrafting ? (
            <div className="flex items-center justify-center h-full text-cyan-400 animate-pulse font-mono">
              Synthesizing cross-document evidence into AIA G716 narrative...
            </div>
          ) : rfiMarkdown ? (
            rfiMarkdown
          ) : (
            <div className="text-center text-slate-500 py-12">
              <p>No RFI narrative generated yet.</p>
              <button
                onClick={() => runId && generateRFI(runId)}
                className="mt-3 bg-cyan-600 hover:bg-cyan-500 text-white px-4 py-2 rounded text-xs font-mono font-bold"
              >
                Generate Draft Now
              </button>
            </div>
          )}
        </div>

        {/* Modal Actions */}
        <div className="flex items-center justify-between pt-4 border-t border-slate-800 mt-4">
          <span className="text-[11px] font-mono text-slate-500">
            AIA G716 Template · Ready for Professional Engineer (PE) Sign-Off
          </span>
          <div className="flex items-center space-x-2">
            <button
              onClick={handleDownloadMarkdown}
              disabled={!rfiMarkdown}
              className="bg-cyan-600 hover:bg-cyan-500 text-white text-xs px-4 py-2 rounded font-mono font-bold flex items-center space-x-1.5 transition-colors disabled:opacity-40"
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
