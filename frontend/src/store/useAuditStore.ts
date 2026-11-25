import { create } from 'zustand';
import { subscribeWithSelector } from 'zustand/middleware';
import { Finding } from '../types/blueprint';
import { RemediationResponse } from '../types/api';
import { apiClient } from '../services/apiClient';
import { useProjectStore } from './useProjectStore';

export type FindingFilter = 'all' | 'dimension' | 'code' | 'boq' | 'revision' | 'unresolved';

interface AuditState {
  findings: Finding[];
  selectedFindingId: string | null;
  selectedComponentId: string | null;
  selectedRegionId: string | null;
  filter: FindingFilter;
  rfiDraftMarkdown: string | null;
  isAuditing: boolean;
  isDraftingRFI: boolean;
  remediations: Record<string, RemediationResponse>;
  isRemediating: boolean;
  isApplyingFix: boolean;
  activeRemediationFindingId: string | null;
  qualityAdvisoryOpen: boolean;
  comparatorOpen: boolean;
  customScenarioModalOpen: boolean;

  setFindings: (findings: Finding[]) => void;
  selectFinding: (findingId: string | null) => void;
  selectComponent: (componentId: string | null) => void;
  selectRegion: (regionId: string | null) => void;
  setFilter: (filter: FindingFilter) => void;
  runAudit: (runId: string) => Promise<void>;
  generateRFI: (runId: string, provider?: string) => Promise<void>;
  fetchRemediation: (
    runId: string,
    findingId: string,
    provider?: string,
    selectedOption?: string,
    sim?: { concrete_rate_per_m3?: number; assumed_span_m?: number; epd_mix?: string }
  ) => Promise<RemediationResponse | null>;
  applyVisualFix: (runId: string, findingId: string, selectedOption: string) => Promise<void>;
  openRemediation: (findingId: string) => void;
  closeRemediation: () => void;
  setQualityAdvisoryOpen: (open: boolean) => void;
  setComparatorOpen: (open: boolean) => void;
  setCustomScenarioModalOpen: (open: boolean) => void;
  patchFindingCrop: (runId: string, findingId: string, note?: string) => Promise<void>;
}

export const useAuditStore = create<AuditState>()(
  subscribeWithSelector((set, get) => ({
    findings: [],
    selectedFindingId: null,
    selectedComponentId: null,
    selectedRegionId: null,
    filter: 'all',
    rfiDraftMarkdown: null,
    isAuditing: false,
    isDraftingRFI: false,
    remediations: {},
    isRemediating: false,
    isApplyingFix: false,
    activeRemediationFindingId: null,
    qualityAdvisoryOpen: false,
    comparatorOpen: false,
    customScenarioModalOpen: false,

    setFindings: (findings) => set({ findings }),
    selectFinding: (selectedFindingId) => set({ selectedFindingId }),
    selectComponent: (selectedComponentId) => set({ selectedComponentId }),
    selectRegion: (selectedRegionId) => set({ selectedRegionId }),
    setFilter: (filter) => set({ filter }),

    openRemediation: (findingId) => set({ activeRemediationFindingId: findingId }),
    closeRemediation: () => set({ activeRemediationFindingId: null }),
    setQualityAdvisoryOpen: (qualityAdvisoryOpen) => set({ qualityAdvisoryOpen }),
    setComparatorOpen: (comparatorOpen) => set({ comparatorOpen }),
    setCustomScenarioModalOpen: (customScenarioModalOpen) => set({ customScenarioModalOpen }),

    runAudit: async (runId: string) => {
      set({ isAuditing: true });
      try {
        const res = await apiClient.runAudit(runId);
        set({ findings: res.findings, isAuditing: false });
        useProjectStore.getState().applyAnalyticsPayload(res as unknown as Record<string, unknown>);
        await useProjectStore.getState().fetchHealth();
      } catch (err) {
        console.error('Audit run failed:', err);
        set({ isAuditing: false });
      }
    },

    generateRFI: async (runId: string, provider: string = 'local') => {
      set({ isDraftingRFI: true });
      try {
        const res = await apiClient.draftRFI(runId, provider);
        set({ rfiDraftMarkdown: res.rfi_markdown, isDraftingRFI: false });
      } catch (err) {
        console.error('RFI generation failed:', err);
        set({ isDraftingRFI: false });
      }
    },

    fetchRemediation: async (runId, findingId, provider = 'local', selectedOption, sim) => {
      set({ isRemediating: true });
      try {
        const res = await apiClient.getRemediation(runId, findingId, provider, selectedOption, sim);
        set((state) => ({
          remediations: { ...state.remediations, [findingId]: res },
          isRemediating: false,
        }));
        return res;
      } catch (err) {
        console.error('Failed to fetch remediation:', err);
        set({ isRemediating: false });
        return null;
      }
    },

    applyVisualFix: async (runId: string, findingId: string, selectedOption: string) => {
      set({ isApplyingFix: true });
      try {
        const res = await apiClient.applyVisualFix(runId, findingId, selectedOption);
        useProjectStore.getState().setLastFixResult(res);
        set({ isApplyingFix: false });
      } catch (err) {
        console.error('Failed to apply visual Auto-Fix:', err);
        set({ isApplyingFix: false });
      }
    },

    patchFindingCrop: async (runId: string, findingId: string, note: string = 'Human inspection confirmed') => {
      try {
        await apiClient.patchCrop(runId, findingId, note);
        set((state) => ({
          findings: state.findings.map((f) =>
            f.finding_id === findingId
              ? { ...f, low_confidence: false, message: `${f.message} [Resolved: ${note}]` }
              : f
          ),
        }));
      } catch (err) {
        console.error('Failed to patch crop:', err);
      }
    },
  }))
);
