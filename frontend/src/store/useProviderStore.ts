import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import { apiClient } from '../services/apiClient';

export type AIProvider = 'local' | 'groq' | 'nvidia' | 'gemini';

interface ProviderState {
  provider: AIProvider;
  apiKeys: Record<string, string>;
  maskedKeys: Record<string, string>;
  models: Record<string, string>;
  availableModels: Record<string, string[]>;
  airGapped: boolean;
  latencyMs: number | null;
  lastProviderUsed: string | null;
  lastFallbackReason: string | null;

  setProvider: (provider: AIProvider) => void;
  setApiKey: (provider: string, key: string) => void;
  setModel: (provider: string, model: string) => void;
  setAvailableModels: (provider: string, models: string[]) => void;
  toggleAirGapped: (enabled: boolean) => void;
  setLatency: (ms: number | null) => void;
  setLiveTelemetry: (used: string | null, reason: string | null, ms?: number | null) => void;
  syncFromVault: () => Promise<void>;
  saveToVault: () => Promise<void>;
}

export const useProviderStore = create<ProviderState>()(
  persist(
    (set, get) => ({
      provider: 'local',
      apiKeys: {},
      maskedKeys: {},
      models: {
        groq: 'qwen/qwen3.8-27b',
        nvidia: 'meta/llama-3.2-11b-vision-instruct',
        gemini: 'gemini-2.5-flash',
      },
      availableModels: {
        groq: ['qwen/qwen3.8-27b', 'openai/gpt-oss-120b', 'openai/gpt-oss-20b'],
        nvidia: ['meta/llama-3.2-11b-vision-instruct'],
        gemini: ['gemini-2.5-flash'],
      },
      airGapped: true,
      latencyMs: null,
      lastProviderUsed: null,
      lastFallbackReason: null,

      setProvider: (provider) => set({ provider }),
      setApiKey: (provider, key) =>
        set((state) => ({
          apiKeys: { ...state.apiKeys, [provider]: key },
          airGapped: key.trim().length > 0 ? false : state.airGapped,
        })),
      setModel: (provider, model) =>
        set((state) => ({ models: { ...state.models, [provider]: model } })),
      setAvailableModels: (provider, list) =>
        set((state) => ({ availableModels: { ...state.availableModels, [provider]: list } })),
      toggleAirGapped: (airGapped) => set({ airGapped }),
      setLatency: (latencyMs) => set({ latencyMs }),
      setLiveTelemetry: (lastProviderUsed, lastFallbackReason, ms) =>
        set((state) => ({
          lastProviderUsed,
          lastFallbackReason,
          latencyMs: ms !== undefined ? ms : state.latencyMs,
        })),
      syncFromVault: async () => {
        try {
          const st = await apiClient.getProviderStatus();
          set((state) => ({
            provider: (st.provider as AIProvider) || state.provider,
            airGapped: typeof st.air_gapped === 'boolean' ? st.air_gapped : state.airGapped,
            models: { ...state.models, ...(st.models || {}) },
            maskedKeys: st.masked_keys || {},
          }));
        } catch {
          // ignore if backend not ready
        }
      },
      saveToVault: async () => {
        const s = get();
        const st = await apiClient.saveProviderConfig({
          provider: s.provider,
          air_gapped: s.airGapped,
          api_keys: s.apiKeys,
          models: s.models,
        });
        set({
          provider: (st.provider as AIProvider) || s.provider,
          airGapped: st.air_gapped,
          maskedKeys: st.masked_keys || {},
          models: { ...s.models, ...(st.models || {}) },
        });
      },
    }),
    {
      name: 'constructgraph-provider-credentials',
      partialize: (state) => ({
        provider: state.provider,
        models: state.models,
        airGapped: state.airGapped,
      }),
    }
  )
);
