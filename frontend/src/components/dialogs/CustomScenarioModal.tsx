import React, { useState } from 'react';
import { X, Sparkles, Play } from 'lucide-react';
import { useAuditStore } from '../../store/useAuditStore';
import { useProjectStore } from '../../store/useProjectStore';
import { useSimulationStore } from '../../store/useSimulationStore';

export const CustomScenarioModal: React.FC = () => {
  const isOpen = useAuditStore((s) => s.customScenarioModalOpen);
  const setOpen = useAuditStore((s) => s.setCustomScenarioModalOpen);
  const generateCustomScenario = useProjectStore((s) => s.generateCustomScenario);
  const isLoading = useProjectStore((s) => s.isLoading);
  const setViewMode = useSimulationStore((s) => s.setViewMode);

  const [family, setFamily] = useState('ledger');
  const [kind, setKind] = useState('dimension_conflict');
  const [seed, setSeed] = useState(42);
  const [nBeams, setNBeams] = useState(12);
  const [degradation, setDegradation] = useState('none');

  if (!isOpen) return null;

  const handleGenerate = async () => {
    await generateCustomScenario({
      family,
      kind,
      seed,
      n_beams: nBeams,
      degradation,
      degradation_severity: 2,
    });
    setViewMode('blueprint');
    setOpen(false);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
      <div className="bg-[#0D1322] border border-purple-700/60 rounded-lg max-w-lg w-full p-6 shadow-2xl relative font-mono">
        <button
          onClick={() => setOpen(false)}
          className="absolute top-4 right-4 text-slate-400 hover:text-white p-1 rounded hover:bg-slate-800"
        >
          <X className="w-5 h-5" />
        </button>

        <div className="flex items-center space-x-3 mb-5 border-b border-slate-800 pb-4">
          <div className="w-10 h-10 rounded bg-purple-950/60 border border-purple-500/40 flex items-center justify-center text-purple-300">
            <Sparkles className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base font-bold text-white">Live Procedural Blueprint Generator</h2>
            <p className="text-xs text-slate-400">
              Synthesize brand-new multi-PDF packages from scratch (Zero Pre-Baked Files)
            </p>
          </div>
        </div>

        <div className="space-y-4 text-xs mb-6">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-slate-400 block mb-1">Layout Family</label>
              <select
                value={family}
                onChange={(e) => setFamily(e.target.value)}
                className="w-full bg-[#070A14] border border-slate-700 rounded px-2.5 py-2 text-white"
              >
                <option value="classic">classic (Grid)</option>
                <option value="compact">compact (Dense)</option>
                <option value="wide_table">wide_table (Wide)</option>
                <option value="annotated">annotated (Distractors L=)</option>
                <option value="ledger">ledger (OOD Split Ledger)</option>
              </select>
            </div>
            <div>
              <label className="text-slate-400 block mb-1">Mutation / Defect Type</label>
              <select
                value={kind}
                onChange={(e) => setKind(e.target.value)}
                className="w-full bg-[#070A14] border border-slate-700 rounded px-2.5 py-2 text-white"
              >
                <option value="dimension_conflict">dimension_conflict (Depth Δ)</option>
                <option value="unresolved_reference">unresolved_reference (Omitted)</option>
                <option value="revision_conflict">revision_conflict (Title vs Reg)</option>
                <option value="unit_variation">unit_variation (0.45m vs 450mm)</option>
                <option value="clean">clean (Negative Control)</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-slate-400 block mb-1">Structural Beams: {nBeams}</label>
              <input
                type="range"
                min={4}
                max={24}
                value={nBeams}
                onChange={(e) => setNBeams(Number(e.target.value))}
                className="w-full accent-purple-400"
              />
            </div>
            <div>
              <label className="text-slate-400 block mb-1">Random Seed</label>
              <input
                type="number"
                value={seed}
                onChange={(e) => setSeed(Number(e.target.value))}
                className="w-full bg-[#070A14] border border-slate-700 rounded px-2.5 py-1.5 text-white"
              />
            </div>
          </div>

          <div>
            <label className="text-slate-400 block mb-1">Optical Scan Degradation (Tests DIQA Gate)</label>
            <select
              value={degradation}
              onChange={(e) => setDegradation(e.target.value)}
              className="w-full bg-[#070A14] border border-slate-700 rounded px-2.5 py-2 text-white"
            >
              <option value="none">None (Crisp Native Vector PDF)</option>
              <option value="blur">Optical Blur (Triggers VoL Abstention / OCR Fallback)</option>
              <option value="lowcontrast">Faded Scan Low Contrast</option>
              <option value="noise">Heavy Scanner Gaussian Noise</option>
            </select>
          </div>
        </div>

        <button
          onClick={handleGenerate}
          disabled={isLoading}
          className="w-full bg-purple-600 hover:bg-purple-500 text-white py-2.5 rounded text-xs font-bold flex items-center justify-center space-x-2 transition-colors disabled:opacity-50"
        >
          <Play className="w-4 h-4 fill-current" />
          <span>{isLoading ? 'Synthesizing & Auditing PDF Package...' : 'Generate & Execute Live Audit'}</span>
        </button>
      </div>
    </div>
  );
};
