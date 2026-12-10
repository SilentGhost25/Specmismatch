import React, { useEffect, useState } from 'react';
import {
  FolderKanban, Plus, Play, CheckCircle2, AlertTriangle, XCircle, FileText, RefreshCw,
} from 'lucide-react';
import { toast } from 'sonner';
import { projectApi } from '../../services/projectApi';
import { useProjectStore } from '../../store/useProjectStore';
import { useSimulationStore } from '../../store/useSimulationStore';
import { ProjectRecord, ProjectSummary, RunRecord } from '../../types/project';
import { ReportExportBar } from '../layout/ReportExportBar';

interface ProjectDashboardProps {
  activeProjectId: string | null;
  activeRunId: string | null;
  onSelectProjectRun: (projectId: string, runId: string | null) => void;
  onOpenFindings: () => void;
}

export const ProjectDashboard: React.FC<ProjectDashboardProps> = ({
  activeProjectId,
  activeRunId,
  onSelectProjectRun,
  onOpenFindings,
}) => {
  const [projects, setProjects] = useState<ProjectRecord[]>([]);
  const [summary, setSummary] = useState<ProjectSummary | null>(null);
  const [runs, setRuns] = useState<RunRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [newName, setNewName] = useState('');
  const [newDesc, setNewDesc] = useState('');
  const [creating, setCreating] = useState(false);

  const loadProjects = async () => {
    setLoading(true);
    try {
      const list = await projectApi.listProjects();
      setProjects(list);
      if (!activeProjectId && list.length > 0) {
        const first = list[0];
        onSelectProjectRun(first.project_id, first.runs[first.runs.length - 1] ?? null);
      }
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Failed to load projects');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadProjects();
  }, []);

  useEffect(() => {
    if (!activeProjectId) {
      setSummary(null);
      setRuns([]);
      return;
    }
    Promise.all([
      projectApi.getProjectSummary(activeProjectId),
      projectApi.listRuns(activeProjectId),
    ])
      .then(([s, r]) => {
        setSummary(s);
        setRuns(r);
      })
      .catch(() => {});
  }, [activeProjectId]);

  const handleCreateProject = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    setCreating(true);
    try {
      const created = await projectApi.createProject({ name: newName.trim(), description: newDesc.trim() });
      toast.success(`Created project "${created.name}"`);
      setNewName('');
      setNewDesc('');
      await loadProjects();
      onSelectProjectRun(created.project_id, null);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Could not create project');
    } finally {
      setCreating(false);
    }
  };

  const handleNewRun = async () => {
    if (!activeProjectId) return;
    try {
      const res = await projectApi.createRun(activeProjectId, `Run ${runs.length + 1}`);
      toast.success(`Created run ${res.run_id}`);
      const [s, r] = await Promise.all([
        projectApi.getProjectSummary(activeProjectId),
        projectApi.listRuns(activeProjectId),
      ]);
      setSummary(s);
      setRuns(r);
      onSelectProjectRun(activeProjectId, res.run_id);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Failed to create run');
    }
  };

  const score = summary ? Math.round(summary.consistency_score * 100) : 0;

  return (
    <div className="flex-1 overflow-y-auto bg-transparent p-6 space-y-6 font-sans">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.1] pb-4">
        <div className="flex items-center space-x-3.5">
          <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-cyan-400/25 to-blue-600/20 border border-cyan-400/40 flex items-center justify-center text-cyan-300 shadow-[0_4px_16px_rgba(0,210,238,0.25),inset_0_1px_1px_rgba(255,255,255,0.4)]">
            <FolderKanban className="w-5 h-5 text-cyan-300" />
          </div>
          <div>
            <h1 className="text-xl font-bold font-display text-white tracking-tight flex items-center space-x-2">
              <span>Engineering Consistency Projects</span>
              <span className="text-[10px] px-2 py-0.5 rounded-full font-mono font-bold bg-cyan-400/15 text-cyan-300 border border-cyan-400/30">
                ACTIVE
              </span>
            </h1>
            <p className="text-xs text-slate-400 font-mono mt-0.5">
              Persistent project workspaces, revision runs, and human-in-the-loop audit logs
            </p>
          </div>
        </div>

        <div className="flex items-center space-x-2.5">
          <button
            onClick={async () => {
              await useProjectStore.getState().loadDemoBlueprint('dimension_conflict');
              useSimulationStore.getState().setViewMode('blueprint');
            }}
            className="glass-btn-primary px-3.5 py-2 rounded-lg text-xs font-mono font-semibold flex items-center space-x-1.5 cursor-pointer"
          >
            <Play className="w-3.5 h-3.5 fill-current" />
            <span>Try Sample Package</span>
          </button>
          <ReportExportBar projectId={activeProjectId} runId={activeRunId} />
          <button
            onClick={() => void loadProjects()}
            className="p-2.5 rounded-xl glass-btn text-slate-300 hover:text-white cursor-pointer"
            title="Refresh projects"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left: Project Selector & Create */}
        <div className="space-y-4">
          <form
            onSubmit={handleCreateProject}
            className="bento-card p-5 space-y-3.5 shadow-xl"
          >
            <h2 className="text-xs font-mono font-bold uppercase tracking-wider text-slate-200 flex items-center space-x-2">
              <Plus className="w-4 h-4 text-cyan-400" />
              <span>New Project Workspace</span>
            </h2>
            <input
              type="text"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Project name (e.g. Tower B Structural)"
              className="w-full glass-input rounded-xl px-3.5 py-2.5 text-xs text-white placeholder-slate-500 focus:border-cyan-400"
            />
            <input
              type="text"
              value={newDesc}
              onChange={(e) => setNewDesc(e.target.value)}
              placeholder="Optional description"
              className="w-full glass-input rounded-xl px-3.5 py-2.5 text-xs text-white placeholder-slate-500 focus:border-cyan-400"
            />
            <button
              type="submit"
              disabled={creating || !newName.trim()}
              className="w-full glass-btn-primary rounded-xl text-xs font-bold py-2.5 transition-all disabled:opacity-50 cursor-pointer shadow-lg"
            >
              {creating ? 'Creating...' : 'Create Project'}
            </button>
          </form>

          <div className="bento-card p-5 space-y-3 shadow-xl">
            <h2 className="text-xs font-mono font-bold uppercase tracking-wider text-slate-400 flex items-center justify-between">
              <span>Workspaces</span>
              <span className="text-[10px] bg-slate-800 text-slate-300 px-2 py-0.5 rounded-full font-bold">{projects.length}</span>
            </h2>
            {projects.length === 0 ? (
              <p className="text-xs text-slate-500 py-6 text-center font-mono">No projects yet. Create one above.</p>
            ) : (
              <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
                {projects.map((p) => {
                  const selected = p.project_id === activeProjectId;
                  return (
                    <button
                      key={p.project_id}
                      onClick={() => onSelectProjectRun(p.project_id, p.runs[p.runs.length - 1] ?? null)}
                      className={`w-full text-left p-3.5 rounded-xl border transition-all cursor-pointer ${
                        selected
                          ? 'bg-gradient-to-r from-cyan-500/20 via-sky-500/15 to-transparent border-cyan-400/50 text-white shadow-[0_4px_16px_rgba(0,210,238,0.2),inset_0_1px_1px_rgba(255,255,255,0.25)]'
                          : 'liquid-glass-subtle border-white/[0.06] text-slate-300 hover:border-white/[0.15] hover:text-white'
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-bold truncate">{p.name}</span>
                        <span className="text-[10px] font-mono text-cyan-300 bg-cyan-950/70 border border-cyan-800/40 px-2 py-0.5 rounded-full font-semibold">
                          {p.runs.length} {p.runs.length === 1 ? 'run' : 'runs'}
                        </span>
                      </div>
                      <p className="text-[10px] font-mono text-slate-400 truncate mt-1">{p.project_id}</p>
                    </button>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        {/* Right: Active Project Summary */}
        <div className="lg:col-span-2 space-y-5">
          {!summary ? (
            <div className="liquid-glass-subtle border border-dashed border-white/10 rounded-2xl p-14 text-center text-slate-400 text-xs font-mono">
              Select or create a project workspace to inspect consistency metrics and runs.
            </div>
          ) : (
            <>
              <div className="bento-card p-6 flex flex-wrap items-center justify-between gap-4 shadow-xl">
                <div>
                  <div className="flex items-center space-x-2">
                    <h2 className="text-lg font-bold font-display text-white tracking-tight">{summary.name}</h2>
                    <span className="glass-badge bg-cyan-500/15 border-cyan-400/35 text-cyan-300">
                      ID: {summary.project_id}
                    </span>
                  </div>
                  {summary.description && (
                    <p className="text-xs text-slate-300 mt-1">{summary.description}</p>
                  )}
                  {summary.tags.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 mt-3">
                      {summary.tags.map((t) => (
                        <span
                          key={t}
                          className="text-[10px] font-mono px-2.5 py-0.5 rounded-full bg-slate-900/70 border border-white/[0.1] text-slate-300"
                        >
                          {t}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                <div className="flex items-center space-x-6">
                  <div className="text-right">
                    <div className="text-[10px] font-mono uppercase text-slate-400 font-bold tracking-wider">Consistency Score</div>
                    <div className="text-3xl font-extrabold font-mono text-cyan-300 mt-0.5 tracking-tight">{score}%</div>
                    <div className="w-32 h-2 bg-black/60 rounded-full overflow-hidden mt-1.5 border border-white/[0.08] shadow-inner">
                      <div
                        className="h-full bg-gradient-to-r from-cyan-500 to-emerald-400 transition-all rounded-full shadow-[0_0_8px_rgba(0,210,238,0.5)]"
                        style={{ width: `${score}%` }}
                      />
                    </div>
                  </div>
                  <button
                    onClick={handleNewRun}
                    className="glass-btn-primary rounded-xl text-xs font-bold px-4 py-2.5 flex items-center space-x-2 cursor-pointer shadow-lg"
                  >
                    <Play className="w-3.5 h-3.5 fill-current" />
                    <span>New Analysis Run</span>
                  </button>
                </div>
              </div>

              {/* Stat Bento Cards */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3.5">
                <div className="bento-card p-4 shadow-sm">
                  <div className="text-[10px] font-mono text-slate-400 uppercase font-semibold flex items-center justify-between">
                    <span>Runs / Docs</span>
                    <FileText className="w-4 h-4 text-cyan-400" />
                  </div>
                  <div className="text-2xl font-extrabold font-mono text-white mt-2">
                    {summary.run_count} <span className="text-xs text-slate-400 font-normal">/ {summary.document_count}</span>
                  </div>
                </div>
                <div className="bento-card p-4 shadow-sm">
                  <div className="text-[10px] font-mono text-slate-400 uppercase font-semibold flex items-center justify-between">
                    <span>Open Findings</span>
                    <AlertTriangle className="w-4 h-4 text-amber-400" />
                  </div>
                  <div className="text-2xl font-extrabold font-mono text-amber-300 mt-2">{summary.open_findings}</div>
                </div>
                <div className="bento-card p-4 shadow-sm">
                  <div className="text-[10px] font-mono text-slate-400 uppercase font-semibold flex items-center justify-between">
                    <span>Confirmed</span>
                    <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                  </div>
                  <div className="text-2xl font-extrabold font-mono text-emerald-300 mt-2">{summary.confirmed_findings}</div>
                </div>
                <div className="bento-card p-4 shadow-sm">
                  <div className="text-[10px] font-mono text-slate-400 uppercase font-semibold flex items-center justify-between">
                    <span>Dismissed</span>
                    <XCircle className="w-4 h-4 text-slate-400" />
                  </div>
                  <div className="text-2xl font-extrabold font-mono text-slate-300 mt-2">{summary.dismissed_findings}</div>
                </div>
              </div>

              {/* Runs Table */}
              <div className="bento-card p-5 shadow-xl space-y-3.5">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-mono font-bold uppercase tracking-wider text-slate-300 flex items-center space-x-2">
                    <span>Analysis Runs</span>
                    <span className="text-[10px] bg-slate-800 text-cyan-300 px-2 py-0.2 rounded-full font-bold">{runs.length}</span>
                  </h3>
                  {activeRunId && (
                    <button
                      onClick={onOpenFindings}
                      className="text-xs font-mono text-cyan-300 hover:text-cyan-200 underline font-semibold cursor-pointer"
                    >
                      Open Findings Workspace →
                    </button>
                  )}
                </div>
                {runs.length === 0 ? (
                  <p className="text-xs text-slate-500 py-6 text-center font-mono">No runs yet. Click "New Analysis Run".</p>
                ) : (
                  <div className="space-y-2.5">
                    {runs.map((r) => {
                      const isSel = r.run_id === activeRunId;
                      return (
                        <div
                          key={r.run_id}
                          onClick={() => onSelectProjectRun(summary.project_id, r.run_id)}
                          className={`p-3.5 rounded-xl border cursor-pointer flex items-center justify-between text-xs font-mono transition-all duration-180 ${
                            isSel
                              ? 'bg-cyan-500/20 border-cyan-400/50 text-white shadow-[0_4px_16px_rgba(0,210,238,0.25),inset_0_1px_1px_rgba(255,255,255,0.3)]'
                              : 'liquid-glass-subtle border-white/[0.06] text-slate-300 hover:border-white/[0.14] hover:text-white'
                          }`}
                        >
                          <div>
                            <span className="font-bold text-cyan-300">{r.run_id}</span>
                            {r.label && <span className="ml-2 text-slate-300 font-medium">— {r.label}</span>}
                          </div>
                          <div className="flex items-center space-x-3.5">
                            <span className="text-slate-400">{r.documents.length} docs</span>
                            <span className="text-amber-300 font-semibold">{r.finding_count} findings</span>
                            <span className="glass-badge bg-black/50 border-white/[0.1] text-slate-300 text-[10px] uppercase font-bold">
                              {r.status}
                            </span>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
