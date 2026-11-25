import React, { useEffect, useState } from 'react';
import { X, AlertOctagon, Activity } from 'lucide-react';
import { Finding } from '../../types/blueprint';
import { useProjectStore } from '../../store/useProjectStore';
import { apiClient } from '../../services/apiClient';
import { ImageQualityReport } from '../../types/api';

interface FindingDetailCardProps {
  finding: Finding | null;
  onClose: () => void;
}

export const FindingDetailCard: React.FC<FindingDetailCardProps> = ({ finding, onClose }) => {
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
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4">
      <div className="bg-[#0D1322] border border-slate-700 rounded-lg max-w-2xl w-full p-6 shadow-2xl relative select-text">
        <button
          onClick={onClose}
          className="absolute top-4 right-4 text-slate-400 hover:text-white p-1 rounded hover:bg-slate-800"
        >
          <X className="w-5 h-5" />
        </button>

        <div className="flex items-center space-x-3 mb-4">
          <div className="w-10 h-10 rounded bg-red-950/60 border border-red-500/40 flex items-center justify-center text-red-400 font-bold">
            <AlertOctagon className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base font-bold text-white font-mono">{finding.subject}</h2>
            <p className="text-xs text-red-400 font-mono uppercase">{finding.type.replace(/_/g, ' ')}</p>
          </div>
        </div>

        <div className="bg-[#070A14] border border-slate-800 rounded p-3 mb-4 text-xs text-slate-200 font-sans leading-relaxed">
          {finding.message}
        </div>

        <div className="flex items-center justify-between mb-2">
          <h3 className="text-xs font-mono font-semibold text-slate-400 uppercase tracking-wider">
            Cross-Document Evidence Crops & Live OpenCV DIQA
          </h3>
          <span className="text-[10px] font-mono text-cyan-300 bg-cyan-950/40 px-2 py-0.5 rounded border border-cyan-800/40">
            Extractor: {finding.evidence[0]?.provenance?.extractor || 'unknown'}
          </span>
        </div>

        <div className="grid grid-cols-2 gap-3 mb-4 max-h-80 overflow-y-auto">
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
              <div key={idx} className="bg-[#070A14] border border-slate-800 rounded p-2.5 text-xs">
                <div className="flex items-center justify-between mb-1.5 font-mono text-[10px]">
                  <span className="text-cyan-400 font-bold truncate">{fact.provenance.doc_id}</span>
                  <span className="text-slate-500">Page {fact.provenance.page} · {fact.provenance.extractor}</span>
                </div>
                {cropUrl ? (
                  <div className="bg-white rounded p-1 mb-2 flex items-center justify-center min-h-[75px] border border-slate-300">
                    <img
                      src={cropUrl}
                      alt={`Evidence ${fact.provenance.doc_id}`}
                      className="max-h-24 object-contain"
                      loading="eager"
                    />
                  </div>
                ) : (
                  <div className="bg-slate-900 rounded p-2 mb-2 text-center text-slate-600 text-[10px] font-mono">
                    No visual crop coordinates
                  </div>
                )}
                <div className="text-[11px] font-mono space-y-1 text-slate-300">
                  <p>Read as: <span className="text-white font-bold">{fact.value ?? fact.raw_text} {fact.unit ?? ''}</span></p>
                  <p className="text-slate-500 text-[10px]">Confidence: {fact.provenance.ocr_confidence ?? 1.0}</p>
                  {diqa && (
                    <div className="flex items-center justify-between pt-1 border-t border-slate-800 text-[10px]">
                      <span className="flex items-center space-x-1 text-slate-400">
                        <Activity className="w-3 h-3 text-cyan-400" />
                        <span>VoL: {diqa.vol_score}</span>
                      </span>
                      <span className={diqa.quality_status === 'sharp' ? 'text-emerald-400' : 'text-amber-400'}>
                        {diqa.quality_status.toUpperCase()} (Contrast {diqa.contrast_range})
                      </span>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        <button
          onClick={onClose}
          className="w-full bg-slate-800 hover:bg-slate-700 text-white text-xs py-2 rounded font-mono font-semibold transition-colors"
        >
          Close Evidence Inspector
        </button>
      </div>
    </div>
  );
};
