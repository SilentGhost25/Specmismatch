import React, { useMemo, useState, useEffect } from 'react';
import {
  useReactTable,
  getCoreRowModel,
  getSortedRowModel,
  getFilteredRowModel,
  flexRender,
  createColumnHelper,
  SortingState,
} from '@tanstack/react-table';
import {
  Wrench, FileText, Search, Layers, CheckCircle2, RotateCcw,
  Sparkles, X, ArrowUpDown, AlertTriangle, ShieldCheck, FlaskConical,
} from 'lucide-react';
import { toast } from 'sonner';
import { Finding } from '../../types/blueprint';
import { useAuditStore } from '../../store/useAuditStore';
import { useProjectStore } from '../../store/useProjectStore';
import { useCanvasStore } from '../../store/useCanvasStore';
import { useSimulationStore } from '../../store/useSimulationStore';
import { useProviderStore } from '../../store/useProviderStore';
import { apiClient } from '../../services/apiClient';
import { StructuralCrossSectionSvg } from '../canvas/StructuralCrossSectionSvg';

interface InspectorPanelProps {
  onOpenDetail: (finding: Finding) => void;
  onOpenRFI: () => void;
}

const columnHelper = createColumnHelper<Finding>();

export const InspectorPanel: React.FC<InspectorPanelProps> = ({ onOpenDetail, onOpenRFI }) => {
  const findings = useAuditStore((s) => s.findings);
  const selectedFindingId = useAuditStore((s) => s.selectedFindingId);
  const selectFinding = useAuditStore((s) => s.selectFinding);
  const openRemediation = useAuditStore((s) => s.openRemediation);

  const runId = useProjectStore((s) => s.runId);
  const activeDocId = useProjectStore((s) => s.activeDocId);
  const setActiveDocId = useProjectStore((s) => s.setActiveDocId);
  const setActivePage = useProjectStore((s) => s.setActivePage);
  const sheetMeta = useProjectStore((s) => s.sheetMeta);
  const takeoffSummary = useProjectStore((s) => s.takeoffSummary);
  const polygonLoops = useProjectStore((s) => s.polygonLoops);
  const regionDecisions = useProjectStore((s) => s.regionDecisions);
  const lastFixResult = useProjectStore((s) => s.lastFixResult);
  const setLastFixResult = useProjectStore((s) => s.setLastFixResult);

  const focusBBox = useCanvasStore((s) => s.focusBBox);
  const setViewMode = useSimulationStore((s) => s.setViewMode);
  const splitMode = useSimulationStore((s) => s.splitMode);
  const setSplitMode = useSimulationStore((s) => s.setSplitMode);
  const provider = useProviderStore((s) => s.provider);
  const airGapped = useProviderStore((s) => s.airGapped);
  const setLiveTelemetry = useProviderStore((s) => s.setLiveTelemetry);

  const [activeTab, setActiveTab] = useState<'findings' | 'evidence' | 'loops'>('findings');
  const [globalFilter, setGlobalFilter] = useState('');
  const [sorting, setSorting] = useState<SortingState>([]);
  const [selectedOpt, setSelectedOpt] = useState<'opt_schedule_governs' | 'opt_drawing_governs'>('opt_schedule_governs');
  const [customW, setCustomW] = useState('');
  const [customD, setCustomD] = useState('');
  const [customNote, setCustomNote] = useState('');
  const [remediationNote, setRemediationNote] = useState<string | null>(null);
  const [applyingFix, setApplyingFix] = useState(false);

  const selectedFinding = useMemo(
    () => findings.find((f) => f.finding_id === selectedFindingId) || findings[0] || null,
    [findings, selectedFindingId]
  );

  useEffect(() => {
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && (splitMode === 'before_after' || lastFixResult)) {
        setSplitMode('none');
        setLastFixResult(null);
        toast.info('Exited Auto-Fix preview and reverted to live audit sheet.');
      }
    };
    window.addEventListener('keydown', handleEsc);
    return () => window.removeEventListener('keydown', handleEsc);
  }, [splitMode, lastFixResult, setSplitMode, setLastFixResult]);

  const focusOnFinding = (f: Finding) => {
    selectFinding(f.finding_id);
    setViewMode('blueprint');
    const targetEv =
      f.evidence.find((ev) => ev.provenance?.doc_id === activeDocId && ev.provenance?.bbox) ||
      f.evidence.find((ev) => ev.provenance?.bbox);
    if (targetEv?.provenance?.doc_id && targetEv.provenance.doc_id !== activeDocId) {
      setActiveDocId(targetEv.provenance.doc_id);
    }
    if (targetEv?.provenance?.page) {
      setActivePage(targetEv.provenance.page);
    }
    if (targetEv?.provenance?.bbox) {
      const pNum = targetEv.provenance.page ?? 1;
      const pMeta = sheetMeta?.pages?.find((p) => p.page_num === pNum) || sheetMeta?.pages?.[0];
      focusBBox(targetEv.provenance.bbox, undefined, undefined, pMeta?.width_pt, pMeta?.height_pt);
    }
  };

  const columns = useMemo(
    () => [
      columnHelper.accessor('subject', {
        header: 'Mark / Scope',
        cell: (info) => (
          <span className="font-mono font-bold text-white text-[11px]">{info.getValue()}</span>
        ),
      }),
      columnHelper.accessor('type', {
        header: 'Type',
        cell: (info) => {
          const val = info.getValue();
          const isConf = ['dimension_conflict', 'boq_scope_gap', 'ibc_egress_violation'].includes(val);
          return (
            <span
              className={`text-[9px] px-1.5 py-0.5 rounded font-mono uppercase ${
                isConf
                  ? 'bg-rose-950 text-rose-300 border border-rose-800/70'
                  : 'bg-amber-950 text-amber-300 border border-amber-800/70'
              }`}
            >
              {val.replace(/_/g, ' ').slice(0, 14)}
            </span>
          );
        },
      }),
    ],
    []
  );

  const table = useReactTable({
    data: findings,
    columns,
    state: { globalFilter, sorting },
    onGlobalFilterChange: setGlobalFilter,
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
  });

  const handleApplyOrRefineFix = async (isRefine: boolean) => {
    if (!runId || !selectedFinding) return;
    setApplyingFix(true);
    try {
      const effProv = airGapped ? 'local' : provider;
      const rem = await apiClient.getRemediation(
        runId,
        selectedFinding.finding_id,
        effProv,
        selectedOpt,
        undefined,
        customNote || undefined
      );
      if (rem.llm_telemetry) {
        setLiveTelemetry(rem.llm_telemetry.provider_used, rem.llm_telemetry.fallback_reason, rem.llm_telemetry.latency_ms);
        if (rem.llm_telemetry.live_llm) {
          toast.success(`Live ${rem.llm_telemetry.provider_used} (${rem.llm_telemetry.model_used}) generated narrative in ${rem.llm_telemetry.latency_ms}ms`);
        } else if (rem.llm_telemetry.fallback_reason) {
          toast.warning(`Cloud fallback to local: ${rem.llm_telemetry.fallback_reason}`);
        }
      }
      setRemediationNote(rem.fixed_formats?.addendum_bulletin_text || null);

      const cw = parseFloat(customW);
      const cd = parseFloat(customD);
      const fixRes = await apiClient.applyVisualFix(
        runId,
        selectedFinding.finding_id,
        selectedOpt,
        isRefine && !Number.isNaN(cw) && !Number.isNaN(cd)
          ? { custom_width_mm: cw, custom_depth_mm: cd, custom_note: customNote || undefined }
          : customNote
          ? { custom_note: customNote }
          : undefined
      );
      setLastFixResult(fixRes);
      setSplitMode('before_after');
      setViewMode('blueprint');
      toast.success(
        isRefine
          ? `Re-edited fix applied (${fixRes.closed_loop_verification.after_findings_count} residual)`
          : `Auto-Fix applied & verified (${fixRes.closed_loop_verification.before_findings_count} → ${fixRes.closed_loop_verification.after_findings_count})`
      );
    } catch (err: unknown) {
      toast.error((err as Error).message);
    }
    setApplyingFix(false);
  };

  const handleExitAutoFix = () => {
    setSplitMode('none');
    setLastFixResult(null);
    toast.info('Exited Auto-Fix mode — restored live inspection sheet.');
  };

  const ev0 = selectedFinding?.evidence?.[0];
  const ev1 = selectedFinding?.evidence?.[1];
  const compKey = selectedFinding?.subject.split(':')[0].trim();
  const linkedComp = takeoffSummary?.components.find((c) => c.component_id === compKey);

  return (
    <aside className="h-full liquid-glass border-l border-white/[0.08] flex flex-col shrink-0 select-none">
      {/* Inspector Segmented Tab Bar */}
      <div className="p-2.5 border-b border-white/[0.08] bg-black/40 backdrop-blur-md flex items-center space-x-1.5 font-mono text-[11px]">
        <button
          onClick={() => setActiveTab('findings')}
          className={`flex-1 py-1.5 px-2 rounded-xl flex items-center justify-center space-x-1.5 transition-all duration-180 ${
            activeTab === 'findings'
              ? 'bg-rose-500/20 text-rose-200 border border-rose-500/40 font-bold shadow-[0_2px_10px_rgba(244,63,94,0.2),inset_0_1px_0_0_rgba(255,255,255,0.2)]'
              : 'text-slate-400 hover:text-white hover:bg-white/[0.04]'
          }`}
        >
          <AlertTriangle className="w-3.5 h-3.5 text-rose-400" />
          <span>Findings ({findings.length})</span>
        </button>
        <button
          onClick={() => setActiveTab('evidence')}
          className={`flex-1 py-1.5 px-2 rounded-xl flex items-center justify-center space-x-1.5 transition-all duration-180 ${
            activeTab === 'evidence'
              ? 'bg-cyan-500/20 text-cyan-200 border border-cyan-400/40 font-bold shadow-[0_2px_10px_rgba(0,210,238,0.2),inset_0_1px_0_0_rgba(255,255,255,0.2)]'
              : 'text-slate-400 hover:text-white hover:bg-white/[0.04]'
          }`}
        >
          <Wrench className="w-3.5 h-3.5 text-cyan-400" />
          <span>Evidence & Fix</span>
        </button>
        <button
          onClick={() => setActiveTab('loops')}
          className={`flex-1 py-1.5 px-2 rounded-xl flex items-center justify-center space-x-1.5 transition-all duration-180 ${
            activeTab === 'loops'
              ? 'bg-purple-500/20 text-purple-200 border border-purple-500/40 font-bold shadow-[0_2px_10px_rgba(168,85,247,0.2),inset_0_1px_0_0_rgba(255,255,255,0.2)]'
              : 'text-slate-400 hover:text-white hover:bg-white/[0.04]'
          }`}
        >
          <Layers className="w-3.5 h-3.5 text-purple-400" />
          <span>Loops ({polygonLoops?.closed_loop_count ?? 0})</span>
        </button>
      </div>

      {/* TAB 1: Findings Ledger (@tanstack/react-table) */}
      {activeTab === 'findings' && (
        <div className="flex-1 flex flex-col overflow-hidden">
          <div className="p-2.5 border-b border-white/[0.06]">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={globalFilter}
                onChange={(e) => setGlobalFilter(e.target.value)}
                placeholder="Filter marks, types, messages..."
                className="w-full glass-input rounded-xl pl-9 pr-3 py-1.5 text-[11px] text-white font-mono"
              />
            </div>
          </div>

          <div className="flex-1 overflow-y-auto">
            {findings.length === 0 ? (
              <div className="p-8 text-center text-xs text-slate-400 font-mono">
                <ShieldCheck className="w-8 h-8 text-emerald-400 mx-auto mb-2" />
                {runId ? '0 Discrepancies — Package Harmonized' : 'Load a Blueprint or Demo to inspect'}
              </div>
            ) : (
              <table className="w-full text-left border-collapse">
                <thead className="bg-black/40 backdrop-blur-md sticky top-0 text-[9px] font-mono text-slate-400 uppercase border-b border-white/[0.08]">
                  {table.getHeaderGroups().map((hg) => (
                    <tr key={hg.id}>
                      {hg.headers.map((h) => (
                        <th
                          key={h.id}
                          onClick={h.column.getToggleSortingHandler()}
                          className="p-2.5 cursor-pointer hover:text-white"
                        >
                          <span className="inline-flex items-center space-x-1">
                            <span>{flexRender(h.column.columnDef.header, h.getContext())}</span>
                            <ArrowUpDown className="w-2.5 h-2.5 opacity-60" />
                          </span>
                        </th>
                      ))}
                    </tr>
                  ))}
                </thead>
                <tbody>
                  {table.getRowModel().rows.map((row) => {
                    const f = row.original;
                    const isSel = selectedFinding?.finding_id === f.finding_id;
                    return (
                      <tr
                        key={row.id}
                        onClick={() => {
                          focusOnFinding(f);
                          setActiveTab('evidence');
                        }}
                        className={`border-b border-white/[0.04] cursor-pointer transition-colors ${
                          isSel ? 'bg-rose-500/15' : 'hover:bg-white/[0.04]'
                        }`}
                      >
                        {row.getVisibleCells().map((cell) => (
                          <td key={cell.id} className="p-2.5 align-top">
                            {flexRender(cell.column.columnDef.cell, cell.getContext())}
                          </td>
                        ))}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: Side-by-Side Evidence Crops + Live Auto-Fix + User Re-Edit & Exit */}
      {activeTab === 'evidence' && (
        <div className="flex-1 overflow-y-auto p-3.5 space-y-3.5 text-xs font-mono">
          {!selectedFinding ? (
            <div className="p-6 text-center text-slate-500">Select a finding to inspect evidence & Auto-Fix.</div>
          ) : (
            <>
              <div className="liquid-glass-subtle border-rose-500/30 rounded-2xl p-3.5 space-y-1.5 shadow-[0_4px_16px_rgba(244,63,94,0.1)]">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-rose-300 font-mono tracking-tight">{selectedFinding.subject}</span>
                  <button
                    onClick={() => onOpenDetail(selectedFinding)}
                    className="glass-badge bg-cyan-500/15 border-cyan-400/30 text-cyan-300 hover:bg-cyan-500/25"
                  >
                    Full Dossier
                  </button>
                </div>
                <p className="text-[11px] text-slate-300 font-sans leading-relaxed">{selectedFinding.message}</p>
              </div>

              {/* Side-by-Side Live Evidence Crop Strip */}
              {runId && ev0?.provenance?.bbox && (
                <div className="grid grid-cols-2 gap-2.5">
                  {[ev0, ev1].filter(Boolean).map((ev, idx) => (
                    <div key={idx} className="liquid-glass-subtle rounded-xl p-2.5 space-y-1">
                      <div className="text-[9px] text-cyan-300 truncate font-semibold">
                        {ev!.provenance.doc_id} (p.{ev!.provenance.page || 1})
                      </div>
                      {ev!.provenance.bbox ? (
                        <img
                          src={apiClient.getCropImageUrl(
                            runId,
                            ev!.provenance.doc_id,
                            ev!.provenance.bbox.x1,
                            ev!.provenance.bbox.y1,
                            ev!.provenance.bbox.x2,
                            ev!.provenance.bbox.y2,
                            ev!.provenance.page || 1
                          )}
                          alt="Evidence Crop"
                          className="w-full h-16 object-contain bg-white rounded-lg border border-slate-300 shadow-sm"
                        />
                      ) : (
                        <div className="h-16 flex items-center justify-center text-[10px] text-slate-500">No BBox</div>
                      )}
                      <div className="text-[9px] text-slate-400 truncate">
                        Val: {String(ev!.value ?? ev!.raw_text ?? '')} {ev!.unit || ''}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {linkedComp && linkedComp.drawing_width_mm && linkedComp.drawing_depth_mm && (
                <StructuralCrossSectionSvg
                  componentId={linkedComp.component_id}
                  drawW={linkedComp.drawing_width_mm}
                  drawD={linkedComp.drawing_depth_mm}
                  schedW={linkedComp.schedule_width_mm}
                  schedD={linkedComp.schedule_depth_mm}
                />
              )}

              {/* Auto-Fix Governing Option & Apply */}
              <div className="liquid-glass-subtle border-emerald-500/30 rounded-2xl p-3.5 space-y-2.5">
                <div className="text-[10px] text-emerald-300 font-bold uppercase tracking-wider flex items-center space-x-1.5">
                  <Sparkles className="w-3.5 h-3.5 text-emerald-400" />
                  <span>Auto-Fix & Live Redraw</span>
                </div>
                <div className="grid grid-cols-2 gap-2 text-[10px]">
                  <button
                    onClick={() => setSelectedOpt('opt_schedule_governs')}
                    className={`py-2 px-2.5 rounded-xl border text-center transition-all ${
                      selectedOpt === 'opt_schedule_governs'
                        ? 'bg-emerald-500/25 border-emerald-400/60 text-emerald-100 font-bold shadow-[0_2px_10px_rgba(16,185,129,0.25)]'
                        : 'glass-btn text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    Schedule Governs
                  </button>
                  <button
                    onClick={() => setSelectedOpt('opt_drawing_governs')}
                    className={`py-2 px-2.5 rounded-xl border text-center transition-all ${
                      selectedOpt === 'opt_drawing_governs'
                        ? 'bg-emerald-500/25 border-emerald-400/60 text-emerald-100 font-bold shadow-[0_2px_10px_rgba(16,185,129,0.25)]'
                        : 'glass-btn text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    Drawing Governs
                  </button>
                </div>

                <div className="flex space-x-2 pt-1">
                  <button
                    onClick={() => handleApplyOrRefineFix(false)}
                    disabled={applyingFix}
                    className="flex-1 py-2 glass-btn-primary rounded-xl font-bold text-[11px] flex items-center justify-center space-x-1.5 disabled:opacity-50"
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    <span>{applyingFix ? 'Applying...' : 'Apply Auto-Fix & Cloud'}</span>
                  </button>
                  <button
                    onClick={() => openRemediation(selectedFinding.finding_id)}
                    className="px-3 py-2 glass-btn rounded-xl text-cyan-300 text-[10px]"
                  >
                    Studio
                  </button>
                </div>
              </div>

              {/* Active Auto-Fix Status + User-Driven Re-Edit & Clean Exit */}
              {(lastFixResult || splitMode === 'before_after') && (
                <div className="liquid-glass-elevated border-emerald-500/40 rounded-2xl p-3.5 space-y-2.5">
                  <div className="flex items-center justify-between">
                    <span className="text-[10px] text-emerald-300 font-bold flex items-center space-x-1.5">
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                      <span>
                        Fixed: {lastFixResult?.closed_loop_verification.before_findings_count ?? '?'} →{' '}
                        {lastFixResult?.closed_loop_verification.after_findings_count ?? 0} Residual
                      </span>
                    </span>
                    <button
                      onClick={handleExitAutoFix}
                      className="px-2.5 py-1 bg-rose-500/20 hover:bg-rose-500/30 border border-rose-500/50 text-rose-200 rounded-lg text-[10px] flex items-center space-x-1 transition-all"
                      title="Exit Auto-Fix & Revert View (Esc)"
                    >
                      <X className="w-3 h-3" />
                      <span>Exit</span>
                    </button>
                  </div>

                  <div className="text-[10px] text-slate-300 font-semibold pt-1 border-t border-white/[0.06]">
                    Refine / Re-Edit Specification:
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <input
                      type="number"
                      placeholder="Width mm"
                      value={customW}
                      onChange={(e) => setCustomW(e.target.value)}
                      className="glass-input rounded-xl px-2.5 py-1.5 text-[11px] text-white"
                    />
                    <input
                      type="number"
                      placeholder="Depth mm"
                      value={customD}
                      onChange={(e) => setCustomD(e.target.value)}
                      className="glass-input rounded-xl px-2.5 py-1.5 text-[11px] text-white"
                    />
                  </div>
                  <input
                    type="text"
                    placeholder="Custom revision note / instruction (e.g. ADDENDUM-04)"
                    value={customNote}
                    onChange={(e) => setCustomNote(e.target.value)}
                    className="w-full glass-input rounded-xl px-2.5 py-1.5 text-[11px] text-white"
                  />
                  <button
                    onClick={() => handleApplyOrRefineFix(true)}
                    disabled={applyingFix}
                    className="w-full py-2 glass-btn rounded-xl font-bold text-[10px] text-cyan-200 hover:text-white flex items-center justify-center space-x-1.5"
                  >
                    <RotateCcw className="w-3 h-3 text-cyan-400" />
                    <span>Regenerate Fix With Custom Spec</span>
                  </button>
                </div>
              )}

              {remediationNote && (
                <div className="liquid-glass-subtle rounded-xl p-2.5 text-[10px] text-slate-300 whitespace-pre-wrap font-sans max-h-32 overflow-y-auto">
                  {remediationNote}
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* TAB 3: Loops & Region Explainability Ledger */}
      {activeTab === 'loops' && (
        <div className="flex-1 overflow-y-auto p-3.5 space-y-2.5 text-[11px] font-mono">
          <div className="text-[10px] text-purple-300 font-bold uppercase tracking-wider">
            Closed Polygons ({polygonLoops?.closed_loop_count ?? 0})
          </div>
          {(polygonLoops?.loops || []).map((lp) => (
            <div key={lp.loop_id} className="liquid-glass-subtle rounded-xl p-2.5 space-y-0.5">
              <div className="text-purple-300 font-bold">{lp.loop_id} · {lp.doc_id}</div>
              <div className="text-[10px] text-slate-400">Area: {lp.area_pt2} pt²</div>
            </div>
          ))}
          <div className="text-[10px] text-amber-300 font-bold uppercase tracking-wider pt-2 border-t border-white/[0.06]">
            Region Decision Ledger ({regionDecisions.length})
          </div>
          {regionDecisions.slice(0, 20).map((rd) => (
            <div key={rd.region_id} className="liquid-glass-subtle rounded-xl p-2.5 space-y-0.5">
              <div className="flex items-center justify-between text-[10px]">
                <span className="text-white font-bold truncate max-w-[140px]">&quot;{rd.text}&quot;</span>
                <span className="text-amber-300 uppercase text-[9px] font-bold">{rd.status}</span>
              </div>
              <div className="text-[10px] text-slate-400 font-sans mt-0.5 leading-relaxed">{rd.reason}</div>
            </div>
          ))}
        </div>
      )}

      {/* Persistent Footer CTAs */}
      <div className="p-3 border-t border-white/[0.08] liquid-glass-subtle space-y-2">
        <button
          onClick={() => {
            if (selectedFinding?.subject) {
              useAuditStore.getState().selectComponent(selectedFinding.subject.split(':')[0]);
            }
            setViewMode('sandbox');
          }}
          disabled={!runId || !selectedFinding}
          className="w-full py-2 glass-btn rounded-lg font-mono font-semibold text-xs flex items-center justify-center space-x-2 text-blue-200 border-blue-500/35 disabled:opacity-40 cursor-pointer"
        >
          <FlaskConical className="w-3.5 h-3.5 text-blue-400" />
          <span>Explore in Sandbox</span>
        </button>
        <button
          onClick={onOpenRFI}
          disabled={!runId || findings.length === 0}
          className="w-full py-2.5 glass-btn-primary rounded-lg font-mono font-bold text-xs flex items-center justify-center space-x-2 disabled:opacity-40 cursor-pointer"
        >
          <FileText className="w-3.5 h-3.5" />
          <span>Draft Official AIA G716 RFI</span>
        </button>
      </div>
    </aside>
  );
};
