import React from 'react';
import { Wrench, FileSearch, ArrowRight, ShieldAlert, DollarSign } from 'lucide-react';
import { Finding } from '../../types/blueprint';
import { useAuditStore } from '../../store/useAuditStore';
import { useCanvasStore } from '../../store/useCanvasStore';
import { useProjectStore } from '../../store/useProjectStore';
import { useSimulationStore } from '../../store/useSimulationStore';

interface FindingCardProps {
  finding: Finding;
  onOpenDetail: (finding: Finding) => void;
  onOpenRFI: () => void;
}

export const FindingCard: React.FC<FindingCardProps> = ({ finding, onOpenDetail, onOpenRFI }) => {
  const selectedFindingId = useAuditStore((s) => s.selectedFindingId);
  const selectFinding = useAuditStore((s) => s.selectFinding);
  const openRemediation = useAuditStore((s) => s.openRemediation);
  const setQualityAdvisoryOpen = useAuditStore((s) => s.setQualityAdvisoryOpen);
  const focusBBox = useCanvasStore((s) => s.focusBBox);
  const riskArbitrage = useProjectStore((s) => s.riskArbitrage);
  const setViewMode = useSimulationStore((s) => s.setViewMode);

  const isSelected = selectedFindingId === finding.finding_id;
  const isConflict = ['dimension_conflict', 'boq_scope_gap', 'ibc_egress_violation'].includes(finding.type);
  const isUnreadable = finding.type === 'unreadable_callout' || finding.low_confidence;
  const risk = riskArbitrage.find((r) => r.finding_id === finding.finding_id);

  const handleClick = () => {
    selectFinding(finding.finding_id);
    setViewMode('blueprint');
    const store = useProjectStore.getState();
    const activeDocId = store.activeDocId;
    let targetEv = finding.evidence.find(
      (ev) => ev.provenance?.doc_id === activeDocId && ev.provenance?.bbox
    );
    if (!targetEv) {
      targetEv = finding.evidence.find((ev) => ev.provenance?.bbox);
      if (targetEv?.provenance?.doc_id) {
        store.setActiveDocId(targetEv.provenance.doc_id);
      }
    }
    if (targetEv?.provenance?.page) {
      store.setActivePage(targetEv.provenance.page);
    }
    if (targetEv?.provenance?.bbox) {
      const pageNum = targetEv.provenance.page ?? store.activePage ?? 1;
      const pMeta = store.sheetMeta?.pages?.find((p) => p.page_num === pageNum) || store.sheetMeta?.pages?.[0];
      focusBBox(targetEv.provenance.bbox, undefined, undefined, pMeta?.width_pt, pMeta?.height_pt);
    }
  };

  return (
    <div
      onClick={handleClick}
      className={`p-3 rounded border text-xs cursor-pointer transition-all ${
        isSelected
          ? 'bg-slate-900 border-red-500 shadow-md shadow-red-950/40 ring-1 ring-red-500/50'
          : isUnreadable
          ? 'bg-amber-950/10 border-amber-800/60 hover:border-amber-700'
          : 'bg-[#0D1322] border-slate-800 hover:border-slate-700 hover:bg-slate-900/60'
      }`}
    >
      <div className="flex items-center justify-between mb-1.5">
        <span className="font-mono font-bold text-white text-xs tracking-wide">
          {finding.subject}
        </span>
        <span
          className={`text-[9px] font-mono font-semibold px-1.5 py-0.5 rounded border uppercase ${
            isConflict
              ? 'bg-red-950/60 text-red-300 border-red-800/80'
              : isUnreadable
              ? 'bg-amber-950/80 text-amber-300 border-amber-600/80'
              : 'bg-cyan-950/60 text-cyan-300 border-cyan-800/80'
          }`}
        >
          {isUnreadable ? '⚠️ Unsure / Blurry' : finding.type.replace(/_/g, ' ')}
        </span>
      </div>

      <p className="text-[11px] text-slate-300 leading-relaxed font-sans mb-2">
        {finding.message}
      </p>

      {risk && (
        <div className="flex items-center justify-between text-[10px] font-mono bg-[#070A14] border border-slate-800/80 rounded px-2 py-1 mb-2 text-slate-400">
          <span className="truncate">{risk.risk_owner}</span>
          <span className="text-emerald-300 flex items-center shrink-0 font-semibold">
            <DollarSign className="w-2.5 h-2.5" />
            {risk.financial_impact_usd.toLocaleString()}
          </span>
        </div>
      )}

      <div className="flex items-center justify-between pt-2 border-t border-slate-800/80 text-[10px] font-mono">
        <div className="flex items-center space-x-2">
          <button
            onClick={(e) => {
              e.stopPropagation();
              onOpenDetail(finding);
            }}
            className="text-cyan-400 hover:text-cyan-300 flex items-center space-x-1"
          >
            <FileSearch className="w-3 h-3" />
            <span>DIQA Evidence</span>
          </button>

          {isUnreadable ? (
            <button
              onClick={(e) => {
                e.stopPropagation();
                setQualityAdvisoryOpen(true);
              }}
              className="text-amber-400 hover:text-amber-300 flex items-center space-x-1"
            >
              <ShieldAlert className="w-3 h-3" />
              <span>Re-Scan</span>
            </button>
          ) : (
            <button
              onClick={(e) => {
                e.stopPropagation();
                openRemediation(finding.finding_id);
              }}
              className="text-emerald-400 hover:text-emerald-300 flex items-center space-x-1"
            >
              <Wrench className="w-3 h-3" />
              <span>Auto-Fix</span>
            </button>
          )}
        </div>

        <button
          onClick={(e) => {
            e.stopPropagation();
            onOpenRFI();
          }}
          className="text-slate-400 hover:text-white flex items-center space-x-0.5"
        >
          <span>Draft RFI</span>
          <ArrowRight className="w-2.5 h-2.5" />
        </button>
      </div>
    </div>
  );
};
