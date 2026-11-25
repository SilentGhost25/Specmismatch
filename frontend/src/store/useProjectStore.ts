import { create } from 'zustand';
import { subscribeWithSelector } from 'zustand/middleware';
import {
  ApplyFixResponse,
  BenchmarkCompareResult,
  CertificateSummary,
  GauntletResponse,
  PolygonLoop,
  ProjectHealthResponse,
  RegionDecision,
  RiskArbitrageItem,
  RunTelemetry,
  SheetMeta,
  TakeoffSummary,
} from '../types/api';
import { Fact } from '../types/blueprint';
import { apiClient } from '../services/apiClient';
import { useAuditStore } from './useAuditStore';
import { useProviderStore } from './useProviderStore';

interface ProjectDocument {
  doc_id: string;
  filename: string;
  size_bytes: number;
}

interface ProjectState {
  runId: string | null;
  projectId: string;
  documents: ProjectDocument[];
  activeDocId: string | null;
  activePage: number;
  sheetMeta: SheetMeta | null;
  gauntletReport: GauntletResponse | null;
  health: ProjectHealthResponse | null;
  isLoading: boolean;
  error: string | null;
  activeBenchmarkType: 'demo' | 'golden' | 'custom' | 'full' | null;
  activeBenchmarkName: string | null;
  benchmarkComparison: BenchmarkCompareResult | null;

  facts: Fact[];
  takeoffSummary: TakeoffSummary | null;
  riskArbitrage: RiskArbitrageItem[];
  regionDecisions: RegionDecision[];
  polygonLoops: { closed_loop_count: number; loops: PolygonLoop[] } | null;
  telemetry: RunTelemetry | null;
  certificateSummary: CertificateSummary | null;
  lastFixResult: ApplyFixResponse | null;

  setRunId: (runId: string) => void;
  setActiveDocId: (docId: string | null) => void;
  setActivePage: (page: number) => void;
  fetchSheetMeta: (docId?: string) => Promise<void>;
  applyAnalyticsPayload: (payload: Record<string, unknown>) => void;
  setLastFixResult: (fix: ApplyFixResponse | null) => void;
  uploadFiles: (files: File[]) => Promise<void>;
  uploadBoqCsv: (file: File) => Promise<void>;
  fetchHealth: () => Promise<void>;
  loadDemoBlueprint: (scenario: string) => Promise<void>;
  generateCustomScenario: (params: {
    family: string;
    kind: string;
    seed: number;
    n_beams: number;
    degradation: string;
    degradation_severity?: number;
  }) => Promise<void>;
  loadGoldenBenchmark: (caseId: string) => Promise<void>;
  loadRandomHoldout: () => Promise<void>;
  loadFullSuite: (suiteId: string) => Promise<void>;
  runStressGauntlet: () => Promise<void>;
}

export const useProjectStore = create<ProjectState>()(
  subscribeWithSelector((set, get) => ({
    runId: null,
    projectId: 'NO-RUN',
    documents: [],
    activeDocId: null,
    activePage: 1,
    sheetMeta: null,
    gauntletReport: null,
    health: null,
    isLoading: false,
    error: null,
    activeBenchmarkType: null,
    activeBenchmarkName: null,
    benchmarkComparison: null,

    facts: [],
    takeoffSummary: null,
    riskArbitrage: [],
    regionDecisions: [],
    polygonLoops: null,
    telemetry: null,
    certificateSummary: null,
    lastFixResult: null,

    setRunId: (runId) => set({ runId }),
    setActiveDocId: (docId) => {
      set({ activeDocId: docId, activePage: 1, sheetMeta: null });
      if (docId) {
        void get().fetchSheetMeta(docId);
      }
    },
    setActivePage: (page) => set({ activePage: Math.max(1, page) }),
    fetchSheetMeta: async (docId?: string) => {
      const rid = get().runId;
      const did = docId ?? get().activeDocId;
      if (!rid || !did) return;
      try {
        const meta = await apiClient.getSheetMeta(rid, did);
        set({ sheetMeta: meta });
      } catch {
        set({ sheetMeta: null });
      }
    },
    setLastFixResult: (lastFixResult) => set({ lastFixResult }),

    applyAnalyticsPayload: (res: Record<string, unknown>) => {
      const telem = (res.telemetry as RunTelemetry | undefined) || null;
      if (telem && typeof telem.inference_latency_ms === 'number') {
        useProviderStore.getState().setLatency(telem.inference_latency_ms);
      }
      set({
        facts: (res.facts as Fact[] | undefined) ?? get().facts,
        takeoffSummary: (res.takeoff_summary as TakeoffSummary | undefined) ?? get().takeoffSummary,
        riskArbitrage: (res.risk_arbitrage as RiskArbitrageItem[] | undefined) ?? get().riskArbitrage,
        regionDecisions: (res.region_decisions as RegionDecision[] | undefined) ?? get().regionDecisions,
        polygonLoops: (res.polygon_loops as { closed_loop_count: number; loops: PolygonLoop[] } | undefined) ?? get().polygonLoops,
        telemetry: telem ?? get().telemetry,
        certificateSummary: (res.certificate_summary as CertificateSummary | undefined) ?? get().certificateSummary,
      });
    },

    uploadFiles: async (files: File[]) => {
      set({ isLoading: true, error: null, activeBenchmarkType: null, activeBenchmarkName: null, lastFixResult: null });
      try {
        const res = await apiClient.uploadDocuments(files);
        set({
          runId: res.run_id,
          documents: res.documents.map((d) => ({
            doc_id: d.doc_id || d.filename,
            filename: d.filename,
            size_bytes: d.size_bytes,
          })),
          activeDocId: res.documents[0]?.doc_id || res.documents[0]?.filename || null,
          isLoading: false,
        });
        // Auto-run real-time extraction & audit upon upload
        await useAuditStore.getState().runAudit(res.run_id);
        await get().fetchHealth();
      } catch (err: unknown) {
        set({ error: (err as Error).message, isLoading: false });
      }
    },

    uploadBoqCsv: async (file: File) => {
      const { runId } = get();
      if (!runId) return;
      set({ isLoading: true, error: null });
      try {
        const res = await apiClient.uploadBoqCsv(runId, file);
        useAuditStore.getState().setFindings(res.findings || []);
        get().applyAnalyticsPayload(res);
        set({ isLoading: false });
        await get().fetchHealth();
      } catch (err: unknown) {
        set({ error: (err as Error).message, isLoading: false });
      }
    },

    fetchHealth: async () => {
      const { runId } = get();
      if (!runId) return;
      try {
        const health = await apiClient.getProjectHealth(runId);
        set({ health });
        if (health.inference_latency_ms > 0) {
          useProviderStore.getState().setLatency(health.inference_latency_ms);
        }
      } catch (err) {
        console.error('Failed to fetch health:', err);
      }
    },

    loadDemoBlueprint: async (scenario: string) => {
      set({ isLoading: true, error: null, activeBenchmarkType: 'demo', benchmarkComparison: null, lastFixResult: null });
      try {
        const res = await apiClient.loadDemoBlueprint(scenario);
        set({
          runId: res.run_id,
          activeBenchmarkName: res.sample_name,
          documents: (res.documents || []).map((name: string) => ({
            doc_id: name,
            filename: name,
            size_bytes: 4096,
          })),
          activeDocId: res.documents?.[0] || null,
          isLoading: false,
        });
        useAuditStore.getState().setFindings(res.findings || []);
        useAuditStore.getState().selectFinding(res.findings?.[0]?.finding_id || null);
        get().applyAnalyticsPayload(res);
        await get().fetchHealth();
      } catch (err: unknown) {
        set({ error: (err as Error).message, isLoading: false });
      }
    },

    generateCustomScenario: async (params) => {
      set({ isLoading: true, error: null, activeBenchmarkType: 'custom', benchmarkComparison: null, lastFixResult: null });
      try {
        const res = await apiClient.generateCustomScenario(params);
        set({
          runId: res.run_id,
          activeBenchmarkName: res.sample_name,
          documents: (res.documents || []).map((name: string) => ({
            doc_id: name,
            filename: name,
            size_bytes: 4096,
          })),
          activeDocId: res.documents?.[0] || null,
          isLoading: false,
        });
        useAuditStore.getState().setFindings(res.findings || []);
        useAuditStore.getState().selectFinding(res.findings?.[0]?.finding_id || null);
        get().applyAnalyticsPayload(res);
        await get().fetchHealth();
      } catch (err: unknown) {
        set({ error: (err as Error).message, isLoading: false });
      }
    },

    loadGoldenBenchmark: async (caseId: string) => {
      set({ isLoading: true, error: null, activeBenchmarkType: 'golden', lastFixResult: null });
      try {
        const res = await apiClient.loadGoldenCase(caseId);
        set({
          runId: res.run_id,
          activeBenchmarkName: res.sample_name,
          benchmarkComparison: res,
          documents: (res.documents || []).map((name: string) => ({
            doc_id: name,
            filename: name,
            size_bytes: 8192,
          })),
          activeDocId: res.documents?.[0] || null,
          isLoading: false,
        });
        useAuditStore.getState().setFindings(res.findings || []);
        useAuditStore.getState().selectFinding(res.findings?.[0]?.finding_id || null);
        get().applyAnalyticsPayload(res);
        await get().fetchHealth();
      } catch (err: unknown) {
        set({ error: (err as Error).message, isLoading: false });
      }
    },

    loadRandomHoldout: async () => {
      set({ isLoading: true, error: null, activeBenchmarkType: 'golden', lastFixResult: null });
      try {
        const res = await apiClient.fetchRandomHoldout();
        set({
          runId: res.run_id,
          activeBenchmarkName: res.sample_name,
          benchmarkComparison: res,
          documents: (res.documents || []).map((name: string) => ({
            doc_id: name,
            filename: name,
            size_bytes: 8192,
          })),
          activeDocId: res.documents?.[0] || null,
          isLoading: false,
        });
        useAuditStore.getState().setFindings(res.findings || []);
        useAuditStore.getState().selectFinding(res.findings?.[0]?.finding_id || null);
        get().applyAnalyticsPayload(res);
        await get().fetchHealth();
      } catch (err: unknown) {
        set({ error: (err as Error).message, isLoading: false });
      }
    },

    loadFullSuite: async (suiteId: string) => {
      set({ isLoading: true, error: null, activeBenchmarkType: 'full', benchmarkComparison: null, lastFixResult: null, activePage: 1, sheetMeta: null });
      try {
        const res = await apiClient.loadFullSuite(suiteId);
        const firstDoc = res.documents?.[0] || null;
        set({
          runId: res.run_id,
          activeBenchmarkName: res.sample_name,
          documents: (res.documents || []).map((name: string) => ({
            doc_id: name,
            filename: name,
            size_bytes: 65536,
          })),
          activeDocId: firstDoc,
          isLoading: false,
        });
        useAuditStore.getState().setFindings(res.findings || []);
        useAuditStore.getState().selectFinding(res.findings?.[0]?.finding_id || null);
        get().applyAnalyticsPayload(res);
        await get().fetchHealth();
        if (firstDoc) {
          await get().fetchSheetMeta(firstDoc);
        }
      } catch (err: unknown) {
        set({ error: (err as Error).message, isLoading: false });
      }
    },

    runStressGauntlet: async () => {
      set({ isLoading: true, error: null });
      try {
        const report = await apiClient.runStressGauntlet();
        set({ gauntletReport: report, isLoading: false });
      } catch (err: unknown) {
        set({ error: (err as Error).message, isLoading: false });
      }
    },
  }))
);
