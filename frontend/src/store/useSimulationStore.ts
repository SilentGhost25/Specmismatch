import { create } from 'zustand';
import { apiClient } from '../services/apiClient';
import { useProjectStore } from './useProjectStore';
import { useAuditStore } from './useAuditStore';

export type WorkspaceViewMode = 'blueprint' | 'graph' | 'takeoff' | 'forensics' | 'sql';
export type SplitCompareMode = 'none' | 'cross_sheet' | 'before_after';
export type OpticalDiffMode = 'none' | 'difference' | 'blink';

export interface ExplainabilityLayers {
  mismatches: boolean;
  verified: boolean;
  unsure: boolean;
  excluded: boolean;
  loops: boolean;
}

interface SimulationState {
  viewMode: WorkspaceViewMode;
  splitMode: SplitCompareMode;
  opticalDiffMode: OpticalDiffMode;
  blinkSpeedMs: number;
  preprocessMethod: string;
  layers: ExplainabilityLayers;

  // Live Rule & Commercial What-If Parameters
  tolMm: number;
  normalizeIds: boolean;
  convertUnits: boolean;
  concreteRatePerM3: number;
  assumedSpanM: number;
  epdMix: 'opc_c30' | 'scm_30_slag' | 'recycled_rca';
  ibcOccupancyGt50: boolean;
  isSimulating: boolean;

  setViewMode: (mode: WorkspaceViewMode) => void;
  setSplitMode: (mode: SplitCompareMode) => void;
  setOpticalDiffMode: (mode: OpticalDiffMode) => void;
  setBlinkSpeedMs: (ms: number) => void;
  setPreprocessMethod: (method: string) => void;
  toggleLayer: (key: keyof ExplainabilityLayers) => void;
  updateParams: (partial: Partial<Pick<SimulationState, 'tolMm' | 'normalizeIds' | 'convertUnits' | 'concreteRatePerM3' | 'assumedSpanM' | 'epdMix' | 'ibcOccupancyGt50'>>) => Promise<void>;
}

export const useSimulationStore = create<SimulationState>((set, get) => ({
  viewMode: 'blueprint',
  splitMode: 'none',
  opticalDiffMode: 'none',
  blinkSpeedMs: 500,
  preprocessMethod: 'none',
  layers: {
    mismatches: true,
    verified: true,
    unsure: true,
    excluded: false,
    loops: false,
  },

  tolMm: 0.5,
  normalizeIds: true,
  convertUnits: true,
  concreteRatePerM3: 220,
  assumedSpanM: 6.0,
  epdMix: 'opc_c30',
  ibcOccupancyGt50: true,
  isSimulating: false,

  setViewMode: (viewMode) => set({ viewMode }),
  setSplitMode: (splitMode) => set({ splitMode }),
  setOpticalDiffMode: (opticalDiffMode) => set({ opticalDiffMode }),
  setBlinkSpeedMs: (blinkSpeedMs) => set({ blinkSpeedMs }),
  setPreprocessMethod: (preprocessMethod) => set({ preprocessMethod }),
  toggleLayer: (key) =>
    set((state) => ({
      layers: { ...state.layers, [key]: !state.layers[key] },
    })),

  updateParams: async (partial) => {
    set((state) => ({ ...state, ...partial, isSimulating: true }));
    const runId = useProjectStore.getState().runId;
    if (!runId) {
      set({ isSimulating: false });
      return;
    }
    const st = get();
    try {
      const res = await apiClient.simulateWhatIf({
        run_id: runId,
        normalize_ids: st.normalizeIds,
        convert_units: st.convertUnits,
        tol_mm: st.tolMm,
        concrete_rate_per_m3: st.concreteRatePerM3,
        assumed_span_m: st.assumedSpanM,
        epd_mix: st.epdMix,
        ibc_occupancy_gt_50: st.ibcOccupancyGt50,
      });
      useAuditStore.getState().setFindings(res.findings || []);
      useProjectStore.getState().applyAnalyticsPayload(res);
      set({ isSimulating: false });
    } catch (err) {
      console.error('Simulation error:', err);
      set({ isSimulating: false });
    }
  },
}));
