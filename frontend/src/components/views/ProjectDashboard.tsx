import React, { useEffect, useState } from 'react';
import {
  FolderKanban, Plus, Play, CheckCircle2, AlertTriangle, XCircle, FileText, RefreshCw,
} from 'lucide-react';
import { toast } from 'sonner';
import { projectApi } from '../../services/projectApi';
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
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.08] pb-4">
        <div className="flex items-center space-x-3.5">
          <div className="w-10 h-10 rounded-xl bg-cyan-500/15 border border-cyan-400/35 flex items-center justify-center text-cyan-300 shadow-[0_0_15px_rgba(0,210,238,0.2)]">
            <FolderKanban className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-white tracking-tight">Engineering Consistency Projects</h1>
            <p className="text-xs text-slate-400 font-mono">
              Persistent project workspaces, revision runs, and human-reviewed findings
            </p>
          </div>
        </div>

        <div className="flex items-center space-x-2.5">
          <ReportExportBar projectId={activeProjectId} runId={activeRunId} />
          <button
            onClick={() => void loadProjects()}
            className="p-2 rounded-xl glass-btn text-slate-300 hover:text-white"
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
            className="liquid-glass rounded-2xl p-4 space-y-3 shadow-lg"
          >
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-slate-300 flex items-center space-x-2">
              <Plus className="w-3.5 h-3.5 text-cyan-400" />
              <span>New Project Workspace</span>
            </h2>
            <input
              type="text"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Project name (e.g. Tower B Structural)"
              className="w-full glass-input rounded-xl px-3 py-2 text-xs text-white placeholder-slate-500"
            />
            <input
              type="text"
              value={newDesc}
              onChange={(e) => setNewDesc(e.target.value)}
              placeholder="Optional description"
              className="w-full glass-input rounded-xl px-3 py-2 text-xs text-white placeholder-slate-500"
            />
            <button
              type="submit"
              disabled={creating || !newName.trim()}
              className="w-full glass-btn-primary rounded-xl text-xs font-semibold py-2.5 transition-all disabled:opacity-50"
            >
              {creating ? 'Creating...' : 'Create Project'}
            </button>
          </form>

          <div className="liquid-glass rounded-2xl p-4 space-y-2.5 shadow-lg">
            <h2 className="text-xs font-mono font-semibold uppercase tracking-wider text-slate-400">
              Workspaces ({projects.length})
            </h2>
            {projects.length === 0 ? (
              <p className="text-xs text-slate-500 py-4 text-center font-mono">No projects yet. Create one above.</p>
            ) : (
              <div className="space-y-2 max-h-80 overflow-y-auto pr-1">
                {projects.map((p) => {
                  const selected = p.project_id === activeProjectId;
                  return (
                    <button
                      key={p.project_id}
                      onClick={() => onSelectProjectRun(p.project_id, p.runs[p.runs.length - 1] ?? null)}
                      className={`w-full text-left p-3 rounded-xl border transition-all ${
                        selected
                          ? 'bg-cyan-500/15 border-cyan-400/40 text-white shadow-[0_2px_12px_rgba(0,210,238,0.18)]'
                          : 'liquid-glass-subtle border-white/[0.06] text-slate-300 hover:border-white/[0.12]'
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-semibold truncate">{p.name}</span>
                        <span className="text-[10px] font-mono text-cyan-300 bg-cyan-950/70 border border-cyan-800/40 px-1.5 py-0.5 rounded-full">{p.runs.length} runs</span>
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
            <div className="liquid-glass-subtle border border-dashed border-white/10 rounded-2xl p-12 text-center text-slate-500 text-xs font-mono">
              Select or create a project workspace to inspect consistency metrics and runs.
            </div>
          ) : (
            <>
              <div className="liquid-glass rounded-2xl p-5 flex flex-wrap items-center justify-between gap-4 shadow-lg">
                <div>
                  <h2 className="text-base font-bold text-white tracking-tight">{summary.name}</h2>
                  {summary.description && (
                    <p className="text-xs text-slate-400 mt-1">{summary.description}</p>
                  )}
                  {summary.tags.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 mt-2.5">
                      {summary.tags.map((t) => (
                        <span
                          key={t}
                          className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-slate-900/60 border border-white/[0.08] text-slate-300"
                        >
                          {t}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                <div className="flex items-center space-x-5">
                  <div className="text-right">
                    <div className="text-[10px] font-mono uppercase text-slate-400">Consistency Score</div>
                    <div className="text-2xl font-bold font-mono text-cyan-400 mt-0.5">{score}%</div>
                    <div className="w-28 h-1.5 bg-black/50 rounded-full overflow-hidden mt-1.5 border border-white/[0.06]">
                      <div
                        className="h-full bg-gradient-to-r from-cyan-500 to-emerald-400 transition-all rounded-full"
                        style={{ width: `${score}%` }}
                      />
                    </div>
                  </div>
                  <button
                    onClick={handleNewRun}
                    className="glass-btn-primary rounded-xl text-xs font-semibold px-3.5 py-2 flex items-center space-x-2"
                  >
                    <Play className="w-3.5 h-3.5 fill-current" />
                    <span>New Analysis Run</span>
                  </button>
                </div>
              </div>

              {/* Stat Cards */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="liquid-glass-subtle rounded-2xl p-3.5 shadow-sm">
                  <div className="text-[10px] font-mono text-slate-400 uppercase flex items-center justify-between">
                    <span>Runs / Docs</span>
                    <FileText className="w-3.5 h-3.5 text-cyan-400" />
                  </div>
                  <div className="text-xl font-bold font-mono text-white mt-1.5">
                    {summary.run_count} <span className="text-xs text-slate-400">/ {summary.document_count}</span>
                  </div>
                </div>
                <div className="liquid-glass-subtle rounded-2xl p-3.5 shadow-sm">
                  <div className="text-[10px] font-mono text-slate-400 uppercase flex items-center justify-between">
                    <span>Open Findings</span>
                    <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />
                  </div>
                  <div className="text-xl font-bold font-mono text-amber-300 mt-1.5">{summary.open_findings}</div>
                </div>
                <div className="liquid-glass-subtle rounded-2xl p-3.5 shadow-sm">
                  <div className="text-[10px] font-mono text-slate-400 uppercase flex items-center justify-between">
                    <span>Confirmed</span>
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                  </div>
                  <div className="text-xl font-bold font-mono text-emerald-300 mt-1.5">{summary.confirmed_findings}</div>
                </div>
                <div className="liquid-glass-subtle rounded-2xl p-3.5 shadow-sm">
                  <div className="text-[10px] font-mono text-slate-400 uppercase flex items-center justify-between">
                    <span>Dismissed</span>
                    <XCircle className="w-3.5 h-3.5 text-slate-400" />
                  </div>
                  <div className="text-xl font-bold font-mono text-slate-300 mt-1.5">{summary.dismissed_findings}</div>
                </div>
              </div>

              {/* Runs Table */}
              <div className="liquid-glass rounded-2xl p-4 shadow-lg space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-mono font-semibold uppercase tracking-wider text-slate-300">
                    Analysis Runs
                  </h3>
                  {activeRunId && (
                    <button
                      onClick={onOpenFindings}
                      className="text-xs font-mono text-cyan-400 hover:text-cyan-300 underline"
                    >
                      Open Findings Workspace →
                    </button>
                  )}
                </div>
                {runs.length === 0 ? (
                  <p className="text-xs text-slate-500 py-4 text-center font-mono">No runs yet. Click "New Analysis Run".</p>
                ) : (
                  <div className="space-y-2">
                    {runs.map((r) => {
                      const isSel = r.run_id === activeRunId;
                      return (
                        <div
                          key={r.run_id}
                          onClick={() => onSelectProjectRun(summary.project_id, r.run_id)}
                          className={`p-3 rounded-xl border cursor-pointer flex items-center justify-between text-xs font-mono transition-all ${
                            isSel
                              ? 'bg-cyan-500/15 border-cyan-400/50 text-white shadow-[0_2px_12px_rgba(0,210,238,0.18)]'
                              : 'liquid-glass-subtle border-white/[0.05] text-slate-300 hover:border-white/[0.12]'
                          }`}
                        >
                          <div>
                            <span className="font-bold text-cyan-300">{r.run_id}</span>
                            {r.label && <span className="ml-2 text-slate-300">— {r.label}</span>}
                          </div>
                          <div className="flex items-center space-x-3">
                            <span className="text-slate-400">{r.documents.length} docs</span>
                            <span className="text-amber-300 font-semibold">{r.finding_count} findings</span>
                            <span className="glass-badge bg-black/40 border-white/[0.08] text-slate-400 text-[10px] uppercase">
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
