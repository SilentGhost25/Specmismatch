import {
  ApplyFixResponse,
  AuditRunResponse,
  DuckQueryResponse,
  ForensicsResponse,
  FullSuiteMeta,
  GauntletResponse,
  ImageQualityReport,
  ProjectHealthResponse,
  RemediationResponse,
  SheetMeta,
  UploadResponse,
} from '../types/api';
import { useProviderStore } from '../store/useProviderStore';

const API_BASE = '/api';

export const apiClient = {
  async uploadDocuments(files: File[]): Promise<UploadResponse> {
    const formData = new FormData();
    for (const f of files) {
      formData.append('files', f);
    }
    const res = await fetch(`${API_BASE}/project/upload`, {
      method: 'POST',
      body: formData,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Upload failed' }));
      throw new Error(err.detail || 'Upload failed');
    }
    return res.json();
  },

  async uploadBoqCsv(runId: string, file: File) {
    const formData = new FormData();
    formData.append('file', file);
    const res = await fetch(`${API_BASE}/project/${runId}/upload_boq`, {
      method: 'POST',
      body: formData,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'BOQ upload failed' }));
      throw new Error(err.detail || 'BOQ upload failed');
    }
    return res.json();
  },

  async getProjectHealth(runId: string): Promise<ProjectHealthResponse> {
    const res = await fetch(`${API_BASE}/project/health/${runId}`);
    if (!res.ok) throw new Error('Failed to fetch project health');
    return res.json();
  },

  async runAudit(
    runId: string,
    params?: {
      normalize_ids?: boolean;
      convert_units?: boolean;
      tol_mm?: number;
      concrete_rate_per_m3?: number;
      assumed_span_m?: number;
      epd_mix?: string;
    }
  ): Promise<AuditRunResponse> {
    const res = await fetch(`${API_BASE}/audit/run`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        run_id: runId,
        classifier: 'regex',
        use_vector_fast_path: true,
        normalize_ids: params?.normalize_ids ?? true,
        convert_units: params?.convert_units ?? true,
        tol_mm: params?.tol_mm ?? 0.5,
        concrete_rate_per_m3: params?.concrete_rate_per_m3 ?? 220.0,
        assumed_span_m: params?.assumed_span_m ?? 6.0,
        epd_mix: params?.epd_mix ?? 'opc_c30',
      }),
    });
    if (!res.ok) throw new Error('Audit run failed');
    return res.json();
  },

  async simulateWhatIf(params: {
    run_id: string;
    normalize_ids: boolean;
    convert_units: boolean;
    tol_mm: number;
    concrete_rate_per_m3: number;
    assumed_span_m: number;
    epd_mix: string;
    ibc_occupancy_gt_50: boolean;
  }) {
    const res = await fetch(`${API_BASE}/audit/simulate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(params),
    });
    if (!res.ok) throw new Error('Simulation failed');
    return res.json();
  },

  async draftRFI(runId: string, provider: string = 'local'): Promise<{ rfi_markdown: string }> {
    const activeKey = useProviderStore.getState().apiKeys[provider] || undefined;
    const res = await fetch(`${API_BASE}/audit/rfi`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        run_id: runId,
        recipient: 'Structural Engineer of Record (SEOR)',
        provider,
        api_key: activeKey,
      }),
    });
    if (!res.ok) throw new Error('RFI drafting failed');
    return res.json();
  },

  async fetchRandomHoldout() {
    const res = await fetch(`${API_BASE}/benchmark/holdout/random`);
    if (!res.ok) throw new Error('Failed to load holdout blueprint');
    return res.json();
  },

  async getDemoScenarios() {
    const res = await fetch(`${API_BASE}/benchmark/demo/scenarios`);
    if (!res.ok) throw new Error('Failed to fetch demo scenarios');
    return res.json();
  },

  async loadDemoBlueprint(scenario: string) {
    const res = await fetch(`${API_BASE}/benchmark/demo/load`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ scenario }),
    });
    if (!res.ok) throw new Error('Failed to load demo blueprint');
    return res.json();
  },

  async generateCustomScenario(params: {
    family: string;
    kind: string;
    seed: number;
    n_beams: number;
    degradation: string;
    degradation_severity?: number;
  }) {
    const res = await fetch(`${API_BASE}/benchmark/custom/generate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(params),
    });
    if (!res.ok) throw new Error('Failed to generate custom live scenario');
    return res.json();
  },

  async getGoldenCases() {
    const res = await fetch(`${API_BASE}/benchmark/golden/cases`);
    if (!res.ok) throw new Error('Failed to fetch golden cases');
    return res.json();
  },

  async loadGoldenCase(caseId: string) {
    const res = await fetch(`${API_BASE}/benchmark/golden/load`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ case_id: caseId }),
    });
    if (!res.ok) throw new Error('Failed to load golden holdout package');
    return res.json();
  },

  async getRemediation(
    runId: string,
    findingId: string,
    provider: string = 'local',
    selectedOption?: string,
    sim?: { concrete_rate_per_m3?: number; assumed_span_m?: number; epd_mix?: string },
    customSpec?: string
  ): Promise<RemediationResponse> {
    const pState = useProviderStore.getState();
    const effProv = pState.airGapped ? 'local' : provider;
    const activeKey = pState.apiKeys[effProv] || undefined;
    const res = await fetch(`${API_BASE}/audit/remediate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        run_id: runId,
        finding_id: findingId,
        provider: effProv,
        api_key: activeKey,
        selected_option: selectedOption,
        concrete_rate_per_m3: sim?.concrete_rate_per_m3 ?? 220.0,
        assumed_span_m: sim?.assumed_span_m ?? 6.0,
        epd_mix: sim?.epd_mix ?? 'opc_c30',
        custom_spec: customSpec,
      }),
    });
    if (!res.ok) throw new Error('Failed to generate remediation');
    return res.json();
  },

  async applyVisualFix(
    runId: string,
    findingId: string,
    selectedOption: string,
    custom?: { custom_width_mm?: number; custom_depth_mm?: number; custom_note?: string }
  ): Promise<ApplyFixResponse> {
    const res = await fetch(`${API_BASE}/audit/apply_fix`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        run_id: runId,
        finding_id: findingId,
        selected_option: selectedOption,
        ...custom,
      }),
    });
    if (!res.ok) throw new Error('Failed to apply visual Auto-Fix PDF redraw');
    return res.json();
  },

  async getProviderStatus() {
    const res = await fetch(`${API_BASE}/providers/status`);
    if (!res.ok) throw new Error('Failed to fetch provider vault status');
    return res.json();
  },

  async saveProviderConfig(payload: {
    provider: string;
    air_gapped: boolean;
    api_keys: Record<string, string>;
    models: Record<string, string>;
  }) {
    const res = await fetch(`${API_BASE}/providers/save`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error('Failed to save provider config');
    return res.json();
  },

  async testProviderKey(provider: string, api_key?: string, model?: string) {
    const res = await fetch(`${API_BASE}/providers/test`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ provider, api_key, model }),
    });
    if (!res.ok) throw new Error('Provider test failed');
    return res.json();
  },

  async runDuckQuery(runId: string, sql: string): Promise<DuckQueryResponse> {
    const res = await fetch(`${API_BASE}/audit/query`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ run_id: runId, sql }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Query failed' }));
      throw new Error(err.detail || 'SQL query failed');
    }
    return res.json();
  },

  async runForensics(params: {
    run_id: string;
    doc_id: string;
    x1: number;
    y1: number;
    x2: number;
    y2: number;
    degrade_kind: string;
    degrade_severity: number;
    restore_method: string;
  }): Promise<ForensicsResponse> {
    const res = await fetch(`${API_BASE}/canvas/forensics`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(params),
    });
    if (!res.ok) throw new Error('Forensics inspection failed');
    return res.json();
  },

  async getPatchDiqa(
    runId: string,
    docId: string,
    bbox?: { x1: number; y1: number; x2: number; y2: number }
  ): Promise<ImageQualityReport> {
    const qs = bbox
      ? `?x1=${bbox.x1}&y1=${bbox.y1}&x2=${bbox.x2}&y2=${bbox.y2}`
      : '';
    const res = await fetch(`${API_BASE}/canvas/diqa/${runId}/${encodeURIComponent(docId)}${qs}`);
    if (!res.ok) throw new Error('DIQA check failed');
    return res.json();
  },

  async getCertificate(runId: string) {
    const res = await fetch(`${API_BASE}/project/${runId}/certificate`);
    if (!res.ok) throw new Error('Failed to fetch SHA-256 certificate');
    return res.json();
  },

  getReportUrl(runId: string): string {
    return `${API_BASE}/project/${runId}/report`;
  },

  async patchCrop(runId: string, findingId: string, note: string = 'Human re-scan resolution') {
    const res = await fetch(`${API_BASE}/audit/patch_crop`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ run_id: runId, finding_id: findingId, note }),
    });
    if (!res.ok) throw new Error('Failed to patch crop');
    return res.json();
  },

  getSheetImageUrl(runId: string, docId: string, preprocessMethod: string = 'none', page: number = 1): string {
    const params = new URLSearchParams();
    if (preprocessMethod !== 'none') params.set('preprocess_method', preprocessMethod);
    if (page > 1) params.set('page', String(page));
    const qs = params.toString() ? `?${params.toString()}` : '';
    return `${API_BASE}/canvas/sheet/${runId}/${encodeURIComponent(docId)}${qs}`;
  },

  getCropImageUrl(
    runId: string,
    docId: string,
    x1: number,
    y1: number,
    x2: number,
    y2: number,
    page: number = 1
  ): string {
    return `${API_BASE}/canvas/crop/${runId}/${encodeURIComponent(docId)}?x1=${x1}&y1=${y1}&x2=${x2}&y2=${y2}&page=${page}`;
  },

  async getSheetMeta(runId: string, docId: string): Promise<SheetMeta> {
    const res = await fetch(`${API_BASE}/canvas/meta/${runId}/${encodeURIComponent(docId)}`);
    if (!res.ok) throw new Error('Failed to fetch sheet metadata');
    return res.json();
  },

  async getFullSuites(): Promise<FullSuiteMeta[]> {
    const res = await fetch(`${API_BASE}/benchmark/full/suites`);
    if (!res.ok) throw new Error('Failed to load full blueprint suites');
    return res.json();
  },

  async loadFullSuite(suiteId: string) {
    const res = await fetch(`${API_BASE}/benchmark/full/load`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ suite_id: suiteId }),
    });
    if (!res.ok) throw new Error(`Failed to load full blueprint suite: ${suiteId}`);
    return res.json();
  },

  async runStressGauntlet(): Promise<GauntletResponse> {
    const res = await fetch(`${API_BASE}/benchmark/full/gauntlet`, {
      method: 'POST',
    });
    if (!res.ok) throw new Error('Failed to run full stress-test gauntlet');
    return res.json();
  },
};
