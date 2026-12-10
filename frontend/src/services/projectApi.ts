import { ProjectFinding, ProjectRecord, ProjectSummary, ReviewState, RunRecord } from '../types/project';

const API_BASE = '/api/projects';

function authHeaders(): Record<string, string> {
  const token = localStorage.getItem('specmismatch_api_key');
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export const projectApi = {
  async listProjects(): Promise<ProjectRecord[]> {
    const res = await fetch(API_BASE, { headers: authHeaders() });
    if (!res.ok) throw new Error('Failed to load projects');
    return res.json();
  },

  async createProject(payload: { name: string; description?: string; tags?: string[] }): Promise<ProjectRecord> {
    const res = await fetch(API_BASE, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders() },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error('Failed to create project');
    return res.json();
  },

  async getProjectSummary(projectId: string): Promise<ProjectSummary> {
    const res = await fetch(`${API_BASE}/${encodeURIComponent(projectId)}/summary`, {
      headers: authHeaders(),
    });
    if (!res.ok) throw new Error(`Failed to load summary for ${projectId}`);
    return res.json();
  },

  async listRuns(projectId: string): Promise<RunRecord[]> {
    const res = await fetch(`${API_BASE}/${encodeURIComponent(projectId)}/runs`, {
      headers: authHeaders(),
    });
    if (!res.ok) throw new Error('Failed to load runs');
    return res.json();
  },

  async createRun(projectId: string, label = ''): Promise<{ project_id: string; run_id: string; label: string }> {
    const res = await fetch(`${API_BASE}/${encodeURIComponent(projectId)}/runs`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders() },
      body: JSON.stringify({ label }),
    });
    if (!res.ok) throw new Error('Failed to create run');
    return res.json();
  },

  async listFindings(projectId: string, runId: string, state?: string): Promise<ProjectFinding[]> {
    const qs = state ? `?state=${encodeURIComponent(state)}` : '';
    const res = await fetch(
      `${API_BASE}/${encodeURIComponent(projectId)}/runs/${encodeURIComponent(runId)}/findings${qs}`,
      { headers: authHeaders() }
    );
    if (!res.ok) throw new Error('Failed to load findings');
    return res.json();
  },

  async submitReview(
    projectId: string,
    runId: string,
    findingId: string,
    payload: { new_state: ReviewState; reviewer: string; note?: string }
  ): Promise<unknown> {
    const res = await fetch(
      `${API_BASE}/${encodeURIComponent(projectId)}/runs/${encodeURIComponent(runId)}/findings/${encodeURIComponent(findingId)}/review`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...authHeaders() },
        body: JSON.stringify({
          reviewer: payload.reviewer,
          state: payload.new_state,
          note: payload.note ?? '',
        }),
      }
    );
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Review submission failed' }));
      throw new Error(err.detail || 'Review submission failed');
    }
    return res.json();
  },

  async createRfi(
    projectId: string,
    runId: string,
    findingId: string,
    payload: { subject?: string; description?: string; priority?: 'low' | 'medium' | 'high' | 'critical'; raised_by?: string }
  ): Promise<{ rfi_id: string; status: string; markdown: string }> {
    const res = await fetch(
      `${API_BASE}/${encodeURIComponent(projectId)}/runs/${encodeURIComponent(runId)}/findings/${encodeURIComponent(findingId)}/rfi`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...authHeaders() },
        body: JSON.stringify(payload),
      }
    );
    if (!res.ok) throw new Error('Failed to draft RFI');
    return res.json();
  },

  getCsvExportUrl(projectId: string, runId: string): string {
    return `${API_BASE}/${encodeURIComponent(projectId)}/runs/${encodeURIComponent(runId)}/findings/export.csv`;
  },

  getJsonExportUrl(projectId: string): string {
    return `${API_BASE}/${encodeURIComponent(projectId)}/export.json`;
  },

  async getBuilding3DModel(projectId: string, runId: string): Promise<any> {
    const res = await fetch(`${API_BASE}/${encodeURIComponent(projectId)}/runs/${encodeURIComponent(runId)}/3d/model`, {
      headers: authHeaders(),
    });
    if (!res.ok) throw new Error('Failed to load 3D building model');
    return res.json();
  },

  async evaluateMaterialSubstitution(
    projectId: string,
    runId: string,
    payload: { component_id: string; proposed_material: string }
  ): Promise<any> {
    const res = await fetch(
      `${API_BASE}/${encodeURIComponent(projectId)}/runs/${encodeURIComponent(runId)}/3d/substitution`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...authHeaders() },
        body: JSON.stringify(payload),
      }
    );
    if (!res.ok) throw new Error('Failed to simulate material substitution');
    return res.json();
  },

  async getComponentScenarios(projectId: string, runId: string, componentId: string): Promise<any> {
    const res = await fetch(
      `${API_BASE}/${encodeURIComponent(projectId)}/runs/${encodeURIComponent(runId)}/3d/scenarios/${encodeURIComponent(componentId)}`,
      { headers: authHeaders() }
    );
    if (!res.ok) throw new Error('Failed to load scenarios');
    return res.json();
  },

  async getRevisionIntelligence(projectId: string, runId: string, runA = 'rev-a-tender', runB = 'rev-b-addendum1'): Promise<any> {
    const res = await fetch(
      `${API_BASE}/${encodeURIComponent(projectId)}/runs/${encodeURIComponent(runId)}/3d/revision-intelligence?run_a=${encodeURIComponent(runA)}&run_b=${encodeURIComponent(runB)}`,
      { headers: authHeaders() }
    );
    if (!res.ok) throw new Error('Failed to load revision intelligence');
    return res.json();
  },

  async simulateWhatIfScenario(
    projectId: string,
    runId: string,
    payload: {
      component_id: string;
      action: 'substitute_material' | 'modify_dimensions' | 'remove_component';
      proposed_material?: string;
      proposed_depth_mm?: number;
      proposed_width_mm?: number;
    }
  ): Promise<any> {
    const res = await fetch(
      `${API_BASE}/${encodeURIComponent(projectId)}/runs/${encodeURIComponent(runId)}/3d/what-if-simulate`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...authHeaders() },
        body: JSON.stringify(payload),
      }
    );
    if (!res.ok) throw new Error('Failed to run what-if simulation');
    return res.json();
  },

  async listIfcBenchmarks(): Promise<{ benchmarks: Array<{ id: string; name: string; description: string; filename: string; available: boolean }> }> {
    const res = await fetch(`${API_BASE}/benchmarks/ifc`, { headers: authHeaders() });
    if (!res.ok) throw new Error('Failed to load IFC benchmarks');
    return res.json();
  },

  async importIfcModel(
    projectId: string,
    runId: string,
    payload: { benchmark_id?: string; ifc_content?: string }
  ): Promise<any> {
    const res = await fetch(`${API_BASE}/${encodeURIComponent(projectId)}/runs/${encodeURIComponent(runId)}/3d/import-ifc`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...authHeaders() },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error('Failed to import openBIM IFC model');
    return res.json();
  },

  async runLifecycleSandbox(
    projectId: string,
    runId: string,
    payload: {
      preset: 'commercial_3storey' | 'duplex_ifc' | 'active_run';
      faults?: Array<{
        fault_id: string;
        stage: 2 | 3 | 4 | 5;
        component_id: string;
        fault_type: 'dimension_conflict' | 'material_downgrade' | 'omitted_from_schedule' | 'unclouded_revision' | 'site_tolerance_drift';
        title?: string;
        description?: string;
        proposed_material?: string;
        proposed_depth_mm?: number;
        rework_exposure_usd?: number;
        carbon_delta_kg?: number;
        resolved?: boolean;
      }>;
      resolve_all?: boolean;
    }
  ): Promise<any> {
    const res = await fetch(
      `${API_BASE}/${encodeURIComponent(projectId)}/runs/${encodeURIComponent(runId)}/3d/lifecycle-sandbox`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...authHeaders() },
        body: JSON.stringify(payload),
      }
    );
    if (!res.ok) throw new Error('Failed to run lifecycle sandbox simulation');
    return res.json();
  },

  async runYearHorizonScenario(
    projectId: string,
    runId: string,
    payload: {
      preset: 'commercial_3storey' | 'duplex_ifc' | 'active_run';
      scenario_name?: string;
      faults?: Array<Record<string, unknown>>;
      annual_escalation_pct?: number;
      inspection_cost_per_issue_usd?: number;
    }
  ): Promise<any> {
    const res = await fetch(
      `${API_BASE}/${encodeURIComponent(projectId)}/runs/${encodeURIComponent(runId)}/3d/year-scenarios`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...authHeaders() },
        body: JSON.stringify(payload),
      }
    );
    if (!res.ok) throw new Error('Failed to run 0-10 year scenario');
    return res.json();
  },
};
