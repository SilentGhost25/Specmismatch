import React from 'react';
import { ShieldAlert } from 'lucide-react';
import { FindingFilter, useAuditStore } from '../../store/useAuditStore';
import { FindingCard } from './FindingCard';
import { Finding } from '../../types/blueprint';

interface DiscrepancyListProps {
  onOpenDetail: (finding: Finding) => void;
  onOpenRFI: () => void;
}

const FILTER_MATCHERS: Record<FindingFilter, (f: Finding) => boolean> = {
  all: () => true,
  dimension: (f) => f.type === 'dimension_conflict' || f.type === 'unit_ambiguity',
  code: (f) => f.type === 'ibc_egress_violation',
  boq: (f) => f.type === 'boq_scope_gap',
  revision: (f) => f.type.includes('revision'),
  unresolved: (f) =>
    f.type === 'unresolved_reference' ||
    f.type === 'unresolved_match' ||
    f.type === 'unreadable_callout' ||
    f.low_confidence,
};

export const DiscrepancyList: React.FC<DiscrepancyListProps> = ({ onOpenDetail, onOpenRFI }) => {
  const findings = useAuditStore((s) => s.findings);
  const filter = useAuditStore((s) => s.filter);
  const setFilter = useAuditStore((s) => s.setFilter);

  const filteredFindings = findings.filter(FILTER_MATCHERS[filter]);

  const tabs: Array<{ id: FindingFilter; label: string }> = [
    { id: 'all', label: 'All' },
    { id: 'dimension', label: 'Dims' },
    { id: 'boq', label: 'BOQ' },
    { id: 'code', label: 'IBC' },
    { id: 'revision', label: 'Rev' },
    { id: 'unresolved', label: 'Unsure' },
  ];

  return (
    <aside className="w-80 bg-[#070A14] border-l border-slate-800/80 flex flex-col shrink-0 select-none">
      {/* Header & Multi-Category Filter Tabs */}
      <div className="p-3 border-b border-slate-800">
        <div className="flex items-center justify-between mb-2">
          <div className="flex items-center space-x-2 text-xs font-semibold text-slate-300 uppercase tracking-wider">
            <ShieldAlert className="w-3.5 h-3.5 text-red-400" />
            <span>Discrepancy Matrix</span>
          </div>
          <span className="text-[10px] font-mono text-red-400 bg-red-950/40 px-1.5 py-0.5 rounded border border-red-900/60 font-bold">
            {findings.length} Items
          </span>
        </div>

        {/* Dynamic Live-Counted Filter Pills */}
        <div className="flex flex-wrap gap-1 text-[10px] font-mono">
          {tabs.map((tab) => {
            const count = findings.filter(FILTER_MATCHERS[tab.id]).length;
            return (
              <button
                key={tab.id}
                onClick={() => setFilter(tab.id)}
                className={`px-1.5 py-0.5 rounded transition-all flex items-center space-x-1 ${
                  filter === tab.id
                    ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40 font-bold'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800 border border-transparent'
                }`}
              >
                <span>{tab.label}</span>
                {count > 0 && tab.id !== 'all' && (
                  <span className="text-[9px] px-1 rounded bg-slate-800 text-slate-200">{count}</span>
                )}
              </button>
            );
          })}
        </div>
      </div>

      {/* Cards List */}
      <div className="flex-1 overflow-y-auto p-2 space-y-2">
        {filteredFindings.length === 0 ? (
          <div className="p-8 text-center text-slate-500 text-xs border border-dashed border-slate-800 rounded m-2">
            <p className="font-medium text-slate-400">Zero Mismatches Flagged</p>
            <p className="text-[11px] mt-1 text-slate-500">
              {findings.length > 0
                ? 'No findings match active category filter'
                : 'Load a scenario or upload sheets to inspect constraints'}
            </p>
          </div>
        ) : (
          filteredFindings.map((f) => (
            <FindingCard
              key={f.finding_id}
              finding={f}
              onOpenDetail={onOpenDetail}
              onOpenRFI={onOpenRFI}
            />
          ))
        )}
      </div>

      {/* RFI Studio Action Bar */}
      <div className="p-3 border-t border-slate-800 bg-[#0A0E1A]">
        <button
          onClick={onOpenRFI}
          disabled={findings.length === 0}
          className="w-full bg-[#131B2E] hover:bg-slate-800 border border-cyan-500/40 text-cyan-300 text-xs py-2 rounded flex items-center justify-center space-x-1.5 transition-colors font-mono font-bold disabled:opacity-40"
        >
          <span>📝 Draft Official AIA G716 RFI</span>
        </button>
      </div>
    </aside>
  );
};
