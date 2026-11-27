import React from 'react';
import { FileText, ChevronLeft, ChevronRight } from 'lucide-react';
import { useProjectStore } from '../../store/useProjectStore';
import { useAuditStore } from '../../store/useAuditStore';
import { apiClient } from '../../services/apiClient';

export const DocumentViewer: React.FC = () => {
  const runId = useProjectStore((s) => s.runId);
  const documents = useProjectStore((s) => s.documents);
  const activeDocId = useProjectStore((s) => s.activeDocId);
  const setActiveDocId = useProjectStore((s) => s.setActiveDocId);
  const activePage = useProjectStore((s) => s.activePage);
  const setActivePage = useProjectStore((s) => s.setActivePage);
  const sheetMeta = useProjectStore((s) => s.sheetMeta);
  const findings = useAuditStore((s) => s.findings);

  const totalPages = sheetMeta?.page_count || 1;
  const pageUrl =
    runId && activeDocId ? apiClient.getSheetImageUrl(runId, activeDocId, 'none', activePage) : '';

  const pageEvidence = findings.flatMap((f) =>
    f.evidence
      .filter((e) => e.provenance.doc_id === activeDocId && e.provenance.page === activePage)
      .map((e) => ({ finding: f, fact: e }))
  );

  return (
    <div className="flex-1 flex flex-col overflow-hidden bg-[#050811] p-4 space-y-3.5 font-sans">
      <div className="flex flex-wrap items-center justify-between gap-2.5 liquid-glass rounded-2xl px-4 py-3 text-xs font-mono shadow-md">
        <div className="flex items-center space-x-2.5">
          <FileText className="w-4 h-4 text-cyan-400" />
          <select
            value={activeDocId ?? ''}
            onChange={(e) => setActiveDocId(e.target.value)}
            className="glass-input rounded-xl px-3 py-1.5 text-slate-200"
          >
            {documents.length === 0 && <option value="">No documents loaded</option>}
            {documents.map((d) => (
              <option key={d.doc_id} value={d.doc_id}>
                {d.filename}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center space-x-2">
          <button
            onClick={() => setActivePage(Math.max(1, activePage - 1))}
            disabled={activePage <= 1}
            className="p-1.5 rounded-xl glass-btn text-slate-300 disabled:opacity-40 transition-all"
          >
            <ChevronLeft className="w-3.5 h-3.5" />
          </button>
          <span className="text-slate-200 font-semibold px-1">
            Page {activePage} / {totalPages}
          </span>
          <button
            onClick={() => setActivePage(Math.min(totalPages, activePage + 1))}
            disabled={activePage >= totalPages}
            className="p-1.5 rounded-xl glass-btn text-slate-300 disabled:opacity-40 transition-all"
          >
            <ChevronRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      <div className="flex-1 grid grid-cols-1 lg:grid-cols-3 gap-4 overflow-hidden">
        <div className="lg:col-span-2 liquid-glass rounded-2xl flex items-center justify-center overflow-auto p-4 shadow-lg">
          {pageUrl ? (
            <img
              src={pageUrl}
              alt={`${activeDocId} page ${activePage}`}
              className="max-h-full max-w-full object-contain rounded-xl border border-white/[0.1] bg-white shadow-2xl"
            />
          ) : (
            <div className="text-xs font-mono text-slate-500">
              Load or upload a document to inspect rendered pages.
            </div>
          )}
        </div>

        <div className="liquid-glass rounded-2xl p-4 overflow-y-auto space-y-2.5 shadow-lg">
          <h3 className="text-xs font-mono font-semibold uppercase tracking-wider text-slate-300 border-b border-white/[0.08] pb-2.5 flex items-center justify-between">
            <span>Page {activePage} Evidence</span>
            <span className="glass-badge bg-cyan-500/15 border-cyan-400/30 text-cyan-300">{pageEvidence.length}</span>
          </h3>
          {pageEvidence.length === 0 ? (
            <p className="text-xs text-slate-500 py-6 text-center font-mono">No flagged evidence on this page.</p>
          ) : (
            pageEvidence.map(({ finding, fact }, idx) => (
              <div key={idx} className="liquid-glass-subtle rounded-xl p-3 text-xs space-y-1.5">
                <div className="font-mono font-bold text-cyan-300">{finding.subject}</div>
                <div className="text-slate-200 font-mono">
                  {String(fact.value ?? fact.raw_text)} {fact.unit ?? ''}
                </div>
                <div className="text-[10px] font-mono text-slate-400 pt-1 border-t border-white/[0.05]">
                  Confidence: {fact.provenance.ocr_confidence ?? 1.0} · {fact.provenance.extractor}
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
};
