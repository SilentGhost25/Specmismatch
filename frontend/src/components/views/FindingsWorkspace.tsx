import React, { useEffect, useMemo, useState } from 'react';
import { Check, HelpCircle, X, FileWarning, Filter, Play, FlaskConical, AlertTriangle } from 'lucide-react';
import { toast } from 'sonner';
import { projectApi } from '../../services/projectApi';
import { useProjectStore } from '../../store/useProjectStore';
import { useSimulationStore } from '../../store/useSimulationStore';
import { ProjectFinding, ReviewState } from '../../types/project';
import { ReportExportBar } from '../layout/ReportExportBar';

interface FindingsWorkspaceProps {
  projectId: string | null;
  runId: string | null;
}

const STATE_BADGE: Record<string, string> = {
  needs_human_review: 'bg-amber-950/60 text-amber-300 border-amber-600/40',
  under_review: 'bg-cyan-950/60 text-cyan-300 border-cyan-600/40',
  confirmed: 'bg-emerald-950/60 text-emerald-300 border-emerald-600/40',
  dismissed: 'bg-slate-800 text-slate-400 border-slate-700',
  needs_clarification: 'bg-purple-950/60 text-purple-300 border-purple-600/40',
  resolved: 'bg-emerald-950/80 text-emerald-200 border-emerald-500/50',
};

export const FindingsWorkspace: React.FC<FindingsWorkspaceProps> = ({ projectId, runId }) => {
  const [findings, setFindings] = useState<ProjectFinding[]>([]);
  const [loading, setLoading] = useState(false);
  const [apiError, setApiError] = useState<string | null>(null);
  const [typeFilter, setTypeFilter] = useState('all');
  const [stateFilter, setStateFilter] = useState('all');
  const [selected, setSelected] = useState<ProjectFinding | null>(null);
  const [note, setNote] = useState('');

  const load = async () => {
    if (!projectId || !runId) {
      setFindings([]);
      setApiError(null);
      return;
    }
    setLoading(true);
    setApiError(null);
    try {
      const data = await projectApi.listFindings(projectId, runId);
      setFindings(data);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to load findings';
      setApiError(msg);
      toast.error(msg);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, [projectId, runId]);

  const types = useMemo(
    () => Array.from(new Set(findings.map((f) => f.type))).sort(),
    [findings]
  );

  const filtered = useMemo(
    () =>
      findings.filter((f) => {
        if (typeFilter !== 'all' && f.type !== typeFilter) return false;
        const st = f.review_state ?? 'needs_human_review';
        if (stateFilter !== 'all' && st !== stateFilter) return false;
        return true;
      }),
    [findings, typeFilter, stateFilter]
  );

  const handleReview = async (findingId: string, newState: ReviewState) => {
    if (!projectId || !runId) return;
    try {
      await projectApi.submitReview(projectId, runId, findingId, {
        new_state: newState,
        reviewer: 'engineer',
        note: note.trim(),
      });
      toast.success(`Marked ${findingId} as ${newState.replace(/_/g, ' ')}`);
      setNote('');
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Review update failed');
    }
  };

  const handleDraftRfi = async (finding: ProjectFinding) => {
    if (!projectId || !runId) return;
    try {
      const rfi = await projectApi.createRfi(projectId, runId, finding.finding_id, {
        subject: `${finding.subject}: ${finding.type.replace(/_/g, ' ')}`,
        description: finding.message,
        priority: 'medium',
        raised_by: 'engineer',
      });
      toast.success(`Drafted RFI ${rfi.rfi_id}`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Failed to draft RFI');
    }
  };

  return (
    <div className="flex-1 overflow-y-auto bg-transparent p-6 space-y-6 font-sans">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.1] pb-4">
        <div>
          <h1 className="text-xl font-bold font-display text-white flex items-center space-x-3 tracking-tight">
            <div className="w-10 h-10 rounded-2xl bg-gradient-to-br from-amber-500/25 to-rose-600/20 border border-amber-500/40 flex items-center justify-center text-amber-300 shadow-[0_4px_16px_rgba(245,158,11,0.25),inset_0_1px_1px_rgba(255,255,255,0.4)]">
              <FileWarning className="w-5 h-5 text-amber-400" />
            </div>
            <span>Findings & Human Review Workspace</span>
          </h1>
          <p className="text-xs font-mono text-slate-400 mt-1">
            {projectId && runId ? `Project: ${projectId} · Run: ${runId}` : 'Select a project run in Project Dashboard'}
          </p>
        </div>
        <ReportExportBar projectId={projectId} runId={runId} />
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3 bento-card p-4 text-xs font-mono shadow-md">
        <span className="flex items-center space-x-1.5 text-slate-300 font-semibold">
          <Filter className="w-3.5 h-3.5 text-cyan-400" />
          <span>Filter:</span>
        </span>
        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="glass-input rounded-xl px-3.5 py-1.5 text-slate-200 cursor-pointer"
        >
          <option value="all">All Types ({findings.length})</option>
          {types.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>

        <select
          value={stateFilter}
          onChange={(e) => setStateFilter(e.target.value)}
          className="glass-input rounded-xl px-3.5 py-1.5 text-slate-200 cursor-pointer"
        >
          <option value="all">All Review States</option>
          <option value="needs_human_review">Needs Human Review</option>
          <option value="under_review">Under Review</option>
          <option value="confirmed">Confirmed</option>
          <option value="needs_clarification">Needs Clarification</option>
          <option value="dismissed">Dismissed</option>
          <option value="resolved">Resolved</option>
        </select>

        <span className="ml-auto text-slate-400 font-mono text-[11px] font-semibold bg-black/40 px-3 py-1 rounded-full border border-white/[0.08]">
          Showing {filtered.length} {filtered.length === 1 ? 'finding' : 'findings'}
        </span>
      </div>

      {/* Table */}
      {apiError ? (
        <div className="bento-card border border-rose-500/40 bg-rose-950/20 p-6 rounded-2xl flex items-center justify-between gap-4 text-xs font-mono">
          <div className="flex items-center space-x-3 text-rose-200">
            <AlertTriangle className="w-5 h-5 text-rose-400 shrink-0" />
            <div>
              <div className="font-bold text-rose-300">Backend Findings Request Failed</div>
              <div className="text-slate-300 mt-0.5">{apiError}</div>
            </div>
          </div>
          <button
            onClick={() => void load()}
            className="glass-btn px-3 py-1.5 rounded-xl text-rose-200 border-rose-400/40 cursor-pointer shrink-0"
          >
            Retry
          </button>
        </div>
      ) : loading ? (
        <div className="p-12 text-center text-xs font-mono text-cyan-300 flex items-center justify-center space-x-2">
          <span className="w-2 h-2 rounded-full bg-cyan-400 animate-ping" />
          <span>Loading verified specification findings...</span>
        </div>
      ) : filtered.length === 0 ? (
        <div className="bento-card border border-dashed border-white/15 p-10 text-center space-y-4">
          <div className="w-12 h-12 mx-auto rounded-2xl bg-cyan-500/10 border border-cyan-400/30 flex items-center justify-center text-cyan-300">
            <FileWarning className="w-6 h-6" />
          </div>
          <div className="space-y-1">
            <h3 className="text-sm font-bold text-white font-display">No Discrepancy Findings Loaded</h3>
            <p className="text-xs text-slate-400 font-mono max-w-md mx-auto">
              Run a Guided Demo package to inspect cross-sheet conflicts, or explore the 5-stage Lifecycle Sandbox.
            </p>
          </div>
          <div className="flex items-center justify-center gap-3 pt-1 font-mono text-xs">
            <button
              onClick={() => void useProjectStore.getState().loadDemoBlueprint('dimension_conflict')}
              className="glass-btn-primary px-4 py-2 rounded-xl font-bold flex items-center space-x-2 cursor-pointer"
            >
              <Play className="w-3.5 h-3.5 fill-current" />
              <span>Run Guided Demo Package</span>
            </button>
            <button
              onClick={() => useSimulationStore.getState().setViewMode('sandbox')}
              className="glass-btn px-4 py-2 rounded-xl text-purple-200 border-purple-400/30 flex items-center space-x-2 cursor-pointer"
            >
              <FlaskConical className="w-3.5 h-3.5 text-purple-300" />
              <span>Open Lifecycle Sandbox</span>
            </button>
          </div>
        </div>
      ) : (
        <div className="liquid-glass rounded-2xl overflow-hidden shadow-2xl border border-white/[0.1]">
          <table className="w-full text-left text-xs">
            <thead className="bg-black/50 backdrop-blur-md border-b border-white/[0.08] font-mono text-[10px] uppercase text-slate-400 tracking-wider">
              <tr>
                <th className="p-4">Type</th>
                <th className="p-4">Subject</th>
                <th className="p-4">Message</th>
                <th className="p-4">Confidence</th>
                <th className="p-4">Review State</th>
                <th className="p-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.05]">
              {filtered.map((f) => {
                const st = f.review_state ?? 'needs_human_review';
                return (
                  <tr
                    key={f.finding_id}
                    onClick={() => setSelected(f)}
                    className={`cursor-pointer hover:bg-white/[0.06] transition-colors ${
                      selected?.finding_id === f.finding_id
                        ? 'bg-gradient-to-r from-cyan-500/20 via-sky-500/10 to-transparent border-l-2 border-l-cyan-400'
                        : ''
                    }`}
                  >
                    <td className="p-4 font-mono text-[11px] text-cyan-300 font-bold">{f.type}</td>
                    <td className="p-4 font-mono font-semibold text-white">{f.subject}</td>
                    <td className="p-4 text-slate-300 max-w-md truncate">{f.message}</td>
                    <td className="p-4 font-mono">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-[10px] border font-bold ${
                          f.low_confidence
                            ? 'bg-amber-500/20 text-amber-300 border-amber-500/40 shadow-[0_0_8px_rgba(245,158,11,0.2)]'
                            : 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40 shadow-[0_0_8px_rgba(16,185,129,0.2)]'
                        }`}
                      >
                        {f.low_confidence ? 'LOW' : 'HIGH'}
                      </span>
                    </td>
                    <td className="p-4 font-mono">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-[10px] border uppercase font-bold ${
                          STATE_BADGE[st] ?? STATE_BADGE.needs_human_review
                        }`}
                      >
                        {st.replace(/_/g, ' ')}
                      </span>
                    </td>
                    <td className="p-4 text-right space-x-1.5" onClick={(e) => e.stopPropagation()}>
                      <button
                        onClick={() => void handleReview(f.finding_id, 'confirmed')}
                        title="Confirm finding"
                        className="p-2 rounded-xl bg-emerald-500/20 hover:bg-emerald-500/35 text-emerald-300 border border-emerald-500/40 transition-colors cursor-pointer"
                      >
                        <Check className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={() => void handleReview(f.finding_id, 'needs_clarification')}
                        title="Needs clarification"
                        className="p-2 rounded-xl bg-purple-500/20 hover:bg-purple-500/35 text-purple-300 border border-purple-500/40 transition-colors cursor-pointer"
                      >
                        <HelpCircle className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={() => void handleReview(f.finding_id, 'dismissed')}
                        title="Dismiss finding"
                        className="p-2 rounded-xl glass-btn hover:text-white cursor-pointer"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {/* Selected Finding Review Panel */}
      {selected && (
        <div className="bento-card border-cyan-400/50 p-6 space-y-4 shadow-2xl animate-in fade-in slide-in-from-bottom-2 duration-200">
          <div className="flex items-center justify-between pb-3 border-b border-white/[0.08]">
            <div>
              <div className="flex items-center space-x-2">
                <span className="glass-badge bg-cyan-500/20 border-cyan-400/40 text-cyan-300">
                  {selected.type.toUpperCase()}
                </span>
                <h3 className="text-sm font-bold text-white font-mono">{selected.subject}</h3>
              </div>
              <p className="text-xs text-slate-300 mt-1 leading-relaxed">{selected.message}</p>
            </div>
            <button
              onClick={() => void handleDraftRfi(selected)}
              className="bg-amber-500/20 border border-amber-500/40 text-amber-200 hover:bg-amber-500/30 text-xs font-bold px-4 py-2.5 rounded-xl transition-all cursor-pointer shadow-lg"
            >
              Draft Formal RFI
            </button>
          </div>
          <div className="flex flex-wrap gap-2.5 items-center">
            <input
              type="text"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Optional engineering review note..."
              className="flex-1 min-w-[220px] glass-input rounded-xl px-3 py-2 text-xs text-white"
            />
            <button
              onClick={() => void handleReview(selected.finding_id, 'confirmed')}
              className="px-3.5 py-2 rounded-xl bg-emerald-500/25 border border-emerald-500/40 text-emerald-100 hover:bg-emerald-500/35 text-xs font-semibold transition-all"
            >
              Confirm
            </button>
            <button
              onClick={() => void handleReview(selected.finding_id, 'needs_clarification')}
              className="px-3.5 py-2 rounded-xl bg-purple-500/25 border border-purple-500/40 text-purple-100 hover:bg-purple-500/35 text-xs font-semibold transition-all"
            >
              Clarify
            </button>
            <button
              onClick={() => void handleReview(selected.finding_id, 'dismissed')}
              className="px-3.5 py-2 rounded-xl glass-btn text-slate-300 hover:text-white text-xs font-semibold transition-all"
            >
              Dismiss
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
