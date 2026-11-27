import React, { useEffect, useState } from 'react';
import { X, AlertOctagon, Activity, Check, HelpCircle, FileWarning } from 'lucide-react';
import { toast } from 'sonner';
import { Finding } from '../../types/blueprint';
import { useProjectStore } from '../../store/useProjectStore';
import { apiClient } from '../../services/apiClient';
import { projectApi } from '../../services/projectApi';
import { ImageQualityReport } from '../../types/api';
import { ReviewState } from '../../types/project';

interface FindingDetailCardProps {
  finding: Finding | null;
  onClose: () => void;
  projectId?: string | null;
  onReviewSubmitted?: () => void;
}

export const FindingDetailCard: React.FC<FindingDetailCardProps> = ({
  finding,
  onClose,
  projectId = null,
  onReviewSubmitted,
}) => {
  const runId = useProjectStore((s) => s.runId);
  const [diqaMap, setDiqaMap] = useState<Record<number, ImageQualityReport>>({});

  useEffect(() => {
    setDiqaMap({});
    if (!finding || !runId) return;
    finding.evidence.forEach((fact, idx) => {
      if (!fact.provenance.bbox) return;
      apiClient
        .getPatchDiqa(runId, fact.provenance.doc_id, fact.provenance.bbox)
        .then((rep) => setDiqaMap((prev) => ({ ...prev, [idx]: rep })))
        .catch(() => {});
    });
  }, [finding, runId]);

  if (!finding) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-md p-4 animate-in fade-in duration-150">
      <div className="liquid-glass-elevated max-w-2xl w-full p-6 rounded-2xl relative select-text shadow-2xl animate-in zoom-in-95 duration-150">
        <button
          onClick={onClose}
          className="absolute top-4 right-4 text-slate-400 hover:text-white p-2 rounded-xl hover:bg-white/[0.08] transition-all"
        >
          <X className="w-5 h-5" />
        </button>

        <div className="flex items-center space-x-3.5 mb-4">
          <div className="w-11 h-11 rounded-xl bg-rose-500/20 border border-rose-500/40 flex items-center justify-center text-rose-400 font-bold shadow-[0_0_15px_rgba(244,63,94,0.25)]">
            <AlertOctagon className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base font-bold text-white font-mono tracking-tight">{finding.subject}</h2>
            <p className="text-xs text-rose-400 font-mono uppercase tracking-wider font-semibold">{finding.type.replace(/_/g, ' ')}</p>
          </div>
        </div>

        <div className="liquid-glass-subtle rounded-xl p-3.5 mb-4 text-xs text-slate-200 font-sans leading-relaxed">
          {finding.message}
        </div>

        <div className="flex items-center justify-between mb-2">
          <h3 className="text-xs font-mono font-semibold text-slate-300 uppercase tracking-wider">
            Cross-Document Evidence Crops & Live OpenCV DIQA
          </h3>
          <span className="glass-badge bg-cyan-500/15 border-cyan-400/30 text-cyan-300">
            Extractor: {finding.evidence[0]?.provenance?.extractor || 'unknown'}
          </span>
        </div>

        <div className="grid grid-cols-2 gap-3 mb-4 max-h-80 overflow-y-auto pr-1">
          {finding.evidence.map((fact, idx) => {
            const bbox = fact.provenance.bbox;
            const diqa = diqaMap[idx];
            const cropUrl =
              runId && bbox
                ? apiClient.getCropImageUrl(
                    runId,
                    fact.provenance.doc_id,
                    bbox.x1,
                    bbox.y1,
                    bbox.x2,
                    bbox.y2
                  )
                : null;

            return (
              <div key={idx} className="liquid-glass-subtle rounded-xl p-3 text-xs space-y-1.5">
                <div className="flex items-center justify-between mb-1 font-mono text-[10px]">
                  <span className="text-cyan-400 font-bold truncate">{fact.provenance.doc_id}</span>
                  <span className="text-slate-400">Page {fact.provenance.page} · {fact.provenance.extractor}</span>
                </div>
                {cropUrl ? (
                  <div className="bg-white rounded-lg p-1.5 mb-2 flex items-center justify-center min-h-[75px] border border-slate-300 shadow-sm">
                    <img
                      src={cropUrl}
                      alt={`Evidence ${fact.provenance.doc_id}`}
                      className="max-h-24 object-contain"
                      loading="eager"
                    />
                  </div>
                ) : (
                  <div className="bg-black/30 rounded-lg p-3 mb-2 text-center text-slate-500 text-[10px] font-mono">
                    No visual crop coordinates
                  </div>
                )}
                <div className="text-[11px] font-mono space-y-1 text-slate-300">
                  <p>Read as: <span className="text-white font-bold">{fact.value ?? fact.raw_text} {fact.unit ?? ''}</span></p>
                  <p className="text-slate-400 text-[10px]">Confidence: {fact.provenance.ocr_confidence ?? 1.0}</p>
                  {diqa && (
                    <div className="flex items-center justify-between pt-1.5 border-t border-white/[0.06] text-[10px]">
                      <span className="flex items-center space-x-1 text-slate-400">
                        <Activity className="w-3 h-3 text-cyan-400" />
                        <span>VoL: {diqa.vol_score}</span>
                      </span>
                      <span className={diqa.quality_status === 'sharp' ? 'text-emerald-400 font-bold' : 'text-amber-400 font-bold'}>
                        {diqa.quality_status.toUpperCase()} (Contrast {diqa.contrast_range})
                      </span>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-white/[0.08]">
          {projectId && runId ? (
            <div className="flex flex-wrap items-center gap-2">
              {(
                [
                  { state: 'confirmed' as ReviewState, label: 'Mark Reviewed', icon: <Check className="w-3.5 h-3.5" />, cls: 'bg-emerald-500/20 text-emerald-200 border-emerald-500/40 hover:bg-emerald-500/30' },
                  { state: 'needs_clarification' as ReviewState, label: 'Clarify', icon: <HelpCircle className="w-3.5 h-3.5" />, cls: 'bg-purple-500/20 text-purple-200 border-purple-500/40 hover:bg-purple-500/30' },
                  { state: 'dismissed' as ReviewState, label: 'Dismiss', icon: <X className="w-3.5 h-3.5" />, cls: 'glass-btn hover:text-white' },
                ] as const
              ).map((btn) => (
                <button
                  key={btn.state}
                  onClick={() => {
                    void projectApi
                      .submitReview(projectId, runId, finding.finding_id, {
                        new_state: btn.state,
                        reviewer: 'engineer',
                        note: btn.state === 'dismissed' ? 'Dismissed from inspector' : '',
                      })
                      .then(() => {
                        toast.success(`Finding marked ${btn.state.replace(/_/g, ' ')}`);
                        onReviewSubmitted?.();
                      })
                      .catch((err) => toast.error(err instanceof Error ? err.message : 'Review failed'));
                  }}
                  className={`${btn.cls} border text-xs px-3 py-1.5 rounded-xl font-mono flex items-center space-x-1.5 transition-all`}
                >
                  {btn.icon}
                  <span>{btn.label}</span>
                </button>
              ))}
              <button
                onClick={() => {
                  void projectApi
                    .createRfi(projectId, runId, finding.finding_id, {
                      subject: `${finding.subject}: ${finding.type.replace(/_/g, ' ')}`,
                      description: finding.message,
                      priority: 'medium',
                      raised_by: 'engineer',
                    })
                    .then((r) => toast.success(`Raised RFI ${r.rfi_id}`))
                    .catch((err) => toast.error(err instanceof Error ? err.message : 'RFI failed'));
                }}
                className="bg-amber-500/20 border border-amber-500/40 text-amber-200 hover:bg-amber-500/30 text-xs px-3 py-1.5 rounded-xl font-mono flex items-center space-x-1.5 transition-all"
              >
                <FileWarning className="w-3.5 h-3.5" />
                <span>Raise RFI</span>
              </button>
            </div>
          ) : (
            <span className="text-[10px] font-mono text-slate-400">
              Open a named Project workspace to persist review &amp; RFI actions
            </span>
          )}

          <button
            onClick={onClose}
            className="glass-btn text-white text-xs px-4 py-2 rounded-xl font-mono font-semibold transition-all ml-auto hover:border-white/20"
          >
            Close Evidence Inspector
          </button>
        </div>
      </div>
    </div>
  );
};
