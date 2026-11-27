import React, { useState, useEffect } from 'react';
import { X, Cpu, Key, Lock, Zap, Eye, EyeOff, ShieldCheck, Globe, CheckCircle2, AlertCircle } from 'lucide-react';
import { useProviderStore, AIProvider } from '../../store/useProviderStore';
import { apiClient } from '../../services/apiClient';

interface ProviderSettingsDrawerProps {
  isOpen: boolean;
  onClose: () => void;
}

export const ProviderSettingsDrawer: React.FC<ProviderSettingsDrawerProps> = ({ isOpen, onClose }) => {
  const provider = useProviderStore((s) => s.provider);
  const setProvider = useProviderStore((s) => s.setProvider);
  const airGapped = useProviderStore((s) => s.airGapped);
  const toggleAirGapped = useProviderStore((s) => s.toggleAirGapped);
  const apiKeys = useProviderStore((s) => s.apiKeys);
  const maskedKeys = useProviderStore((s) => s.maskedKeys);
  const setApiKey = useProviderStore((s) => s.setApiKey);
  const models = useProviderStore((s) => s.models);
  const setModel = useProviderStore((s) => s.setModel);
  const availableModels = useProviderStore((s) => s.availableModels);
  const setAvailableModels = useProviderStore((s) => s.setAvailableModels);
  const syncFromVault = useProviderStore((s) => s.syncFromVault);
  const saveToVault = useProviderStore((s) => s.saveToVault);

  const [showKey, setShowKey] = useState<Record<string, boolean>>({});
  const [testing, setTesting] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testResult, setTestResult] = useState<{
    ok: boolean;
    message: string;
    latency_ms?: number;
  } | null>(null);

  useEffect(() => {
    if (isOpen) {
      void syncFromVault();
      setTestResult(null);
    }
  }, [isOpen, syncFromVault]);

  if (!isOpen) return null;

  const toggleShowKey = (id: string) => {
    setShowKey((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const handleTest = async (pid: AIProvider) => {
    setTesting(true);
    setTestResult(null);
    try {
      const res = await apiClient.testProviderKey(pid, apiKeys[pid], models[pid]);
      if (res.available_models && res.available_models.length > 0) {
        setAvailableModels(pid, res.available_models);
      }
      if (res.ok && res.model) {
        setModel(pid, res.model);
      }
      setTestResult({
        ok: Boolean(res.ok),
        latency_ms: res.latency_ms,
        message: res.ok
          ? `Connected to ${res.provider} (${res.model}) in ${res.latency_ms}ms`
          : res.error || 'Connection failed',
      });
    } catch (err: unknown) {
      setTestResult({ ok: false, message: (err as Error).message });
    }
    setTesting(false);
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      await saveToVault();
      onClose();
    } catch (err: unknown) {
      setTestResult({ ok: false, message: (err as Error).message });
    }
    setSaving(false);
  };

  const providers: Array<{ id: AIProvider; name: string; desc: string; free: boolean; placeholder: string; portal: string }> = [
    {
      id: 'local',
      name: 'Local Deterministic + ONNX',
      desc: '100% Air-Gapped, Zero Data Egress (RTX 3050 Ti DirectML)',
      free: true,
      placeholder: '',
      portal: '',
    },
    {
      id: 'groq',
      name: 'Groq Cloud (Qwen 3.8 / GPT-OSS)',
      desc: 'Ultra-fast RFI & Addendum synthesis with live model discovery',
      free: true,
      placeholder: 'gsk_...',
      portal: 'console.groq.com',
    },
    {
      id: 'nvidia',
      name: 'NVIDIA NIM (Llama-3.2-11B-Vision)',
      desc: 'Architect seal/stamp verification & visual linework inspection',
      free: true,
      placeholder: 'nvapi-...',
      portal: 'build.nvidia.com',
    },
    {
      id: 'gemini',
      name: 'Google Gemini 2.5 Flash',
      desc: '1-Million token context for 200-page CSI specification books',
      free: true,
      placeholder: 'AIzaSy...',
      portal: 'aistudio.google.com',
    },
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-md p-4 animate-in fade-in duration-150">
      <div className="liquid-glass-elevated rounded-2xl max-w-lg w-full p-6 shadow-2xl relative select-text font-mono animate-in zoom-in-95 duration-150">
        <button
          onClick={onClose}
          className="absolute top-4 right-4 text-slate-400 hover:text-white p-2 rounded-xl hover:bg-white/[0.08] transition-all"
        >
          <X className="w-5 h-5" />
        </button>

        <div className="flex items-center space-x-3.5 mb-4">
          <div className="w-11 h-11 rounded-xl bg-cyan-500/20 border border-cyan-400/40 flex items-center justify-center text-cyan-300 font-bold shadow-[0_0_15px_rgba(0,210,238,0.25)]">
            <Cpu className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base font-bold text-white tracking-tight">AI Acceleration & Persistent Key Vault</h2>
            <p className="text-xs text-slate-400">Keys persist locally in backend vault until changed</p>
          </div>
        </div>

        {/* Air-Gapped Toggle */}
        <div
          className={`border rounded-xl p-3.5 mb-4 transition-all ${
            airGapped
              ? 'bg-emerald-500/15 border-emerald-500/40 shadow-[0_2px_12px_rgba(16,185,129,0.15)]'
              : 'bg-cyan-500/15 border-cyan-500/40 shadow-[0_2px_12px_rgba(0,210,238,0.15)]'
          }`}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-2 text-xs">
              {airGapped ? <Lock className="w-4 h-4 text-emerald-400" /> : <Globe className="w-4 h-4 text-cyan-400" />}
              <span className="text-white font-semibold">Strict Air-Gapped Mode</span>
            </div>
            <input
              type="checkbox"
              checked={airGapped}
              onChange={(e) => toggleAirGapped(e.target.checked)}
              className="w-4 h-4 accent-cyan-500 rounded cursor-pointer"
            />
          </div>
          <p className="text-[11px] text-slate-300 mt-1.5 font-sans leading-relaxed">
            {airGapped
              ? 'Active: Zero external network traffic. Local deterministic engine & ONNX inference only.'
              : 'Online: Cloud LLM acceleration enabled using your persisted API key.'}
          </p>
        </div>

        {/* Provider List */}
        <div className="space-y-2.5 mb-4 max-h-[45vh] overflow-y-auto pr-1">
          {providers.map((p) => {
            const isSelected = provider === p.id;
            const savedMask = maskedKeys[p.id];
            const modelOpts = availableModels[p.id] || [];
            return (
              <div
                key={p.id}
                onClick={() => {
                  setProvider(p.id);
                  if (p.id !== 'local') toggleAirGapped(false);
                }}
                className={`p-3 rounded border text-xs cursor-pointer transition-all ${
                  isSelected
                    ? 'bg-cyan-950/40 border-cyan-500/60 text-white shadow-lg shadow-cyan-950/30'
                    : 'bg-[#070A14] border-slate-800 text-slate-400 hover:border-slate-700'
                }`}
              >
                <div className="flex items-center justify-between mb-1">
                  <span className="font-bold flex items-center space-x-2">
                    <span>{p.name}</span>
                  </span>
                  <div className="flex items-center space-x-1.5">
                    {savedMask && (
                      <span className="text-[9px] bg-cyan-950 text-cyan-300 border border-cyan-700/60 px-1.5 py-0.5 rounded">
                        Saved: {savedMask}
                      </span>
                    )}
                    {p.free && (
                      <span className="text-[9px] bg-emerald-950/80 text-emerald-400 border border-emerald-800/80 px-1.5 py-0.5 rounded">
                        FREE TIER
                      </span>
                    )}
                  </div>
                </div>
                <p className="text-[11px] text-slate-400 font-sans">{p.desc}</p>

                {p.id !== 'local' && isSelected && (
                  <div className="mt-3 pt-2.5 border-t border-slate-800/80 space-y-2" onClick={(e) => e.stopPropagation()}>
                    <div className="flex items-center justify-between">
                      <label className="text-[10px] text-cyan-300 font-semibold flex items-center space-x-1.5">
                        <Key className="w-3 h-3 text-cyan-400" />
                        <span>{p.name.split(' ')[0]} API Key:</span>
                      </label>
                      <button
                        type="button"
                        onClick={() => handleTest(p.id)}
                        disabled={testing}
                        className="text-[10px] px-2 py-0.5 bg-cyan-900/60 hover:bg-cyan-800 text-cyan-200 border border-cyan-600/60 rounded flex items-center space-x-1"
                      >
                        <Zap className="w-3 h-3" />
                        <span>{testing ? 'Testing...' : 'Test Connection'}</span>
                      </button>
                    </div>

                    <div className="relative">
                      <input
                        type={showKey[p.id] ? 'text' : 'password'}
                        value={apiKeys[p.id] ?? ''}
                        onChange={(e) => setApiKey(p.id, e.target.value)}
                        placeholder={savedMask ? `Saved (${savedMask}) — paste new key to replace` : p.placeholder}
                        className="w-full bg-[#050811] border border-slate-700 focus:border-cyan-400 rounded px-3 py-1.5 text-xs text-white font-mono outline-none pr-9 transition-colors shadow-inner"
                      />
                      <button
                        type="button"
                        onClick={() => toggleShowKey(p.id)}
                        className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200"
                        title={showKey[p.id] ? 'Hide Key' : 'Show Key'}
                      >
                        {showKey[p.id] ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                      </button>
                    </div>

                    {modelOpts.length > 0 && (
                      <div className="flex items-center justify-between space-x-2">
                        <span className="text-[10px] text-slate-400">Active Model:</span>
                        <select
                          value={models[p.id] || modelOpts[0]}
                          onChange={(e) => setModel(p.id, e.target.value)}
                          className="flex-1 bg-[#050811] border border-slate-700 rounded px-2 py-1 text-[11px] text-cyan-200 outline-none"
                        >
                          {modelOpts.map((m) => (
                            <option key={m} value={m}>
                              {m}
                            </option>
                          ))}
                        </select>
                      </div>
                    )}

                    <div className="flex items-center justify-between text-[10px] text-slate-500">
                      <span>
                        Get key at <span className="text-cyan-400 underline">{p.portal}</span>
                      </span>
                      {(apiKeys[p.id] || savedMask) && (
                        <span className="text-emerald-400 flex items-center space-x-1">
                          <ShieldCheck className="w-3 h-3" />
                          <span>Vault Ready</span>
                        </span>
                      )}
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>

        {testResult && (
          <div
            className={`mb-3 p-2.5 rounded border text-[11px] flex items-center space-x-2 ${
              testResult.ok
                ? 'bg-emerald-950/40 border-emerald-700 text-emerald-300'
                : 'bg-rose-950/40 border-rose-700 text-rose-300'
            }`}
          >
            {testResult.ok ? <CheckCircle2 className="w-4 h-4 shrink-0" /> : <AlertCircle className="w-4 h-4 shrink-0" />}
            <span className="truncate">{testResult.message}</span>
          </div>
        )}

        <button
          onClick={handleSave}
          disabled={saving}
          className="w-full glass-btn-primary disabled:opacity-50 text-white text-xs py-2.5 rounded-xl font-bold transition-all shadow-lg"
        >
          {saving ? 'Saving to Vault...' : 'Save & Persist to Vault'}
        </button>
      </div>
    </div>
  );
};
