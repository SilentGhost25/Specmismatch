import React, { useState } from 'react';
import { Microscope, ShieldAlert, AlertTriangle, Play, CheckCircle2 } from 'lucide-react';
import { useProjectStore } from '../../store/useProjectStore';
import { apiClient } from '../../services/apiClient';
import { ForensicsResponse } from '../../types/api';

export const ForensicsLabView: React.FC = () => {
  const runId = useProjectStore((s) => s.runId);
  const takeoffSummary = useProjectStore((s) => s.takeoffSummary);

  const componentsWithBbox = (takeoffSummary?.components || []).filter((c) => c.drawing_bbox);
  const [selectedCompIdx, setSelectedCompIdx] = useState(0);
  const [degradeKind, setDegradeKind] = useState('blur');
  const [severity, setSeverity] = useState(2);
  const [restoreMethod, setRestoreMethod] = useState('dae');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<ForensicsResponse | null>(null);

  const target = componentsWithBbox[selectedCompIdx];

  const runStressTest = async () => {
    if (!runId || !target?.drawing_bbox) return;
    setLoading(true);
    try {
      const res = await apiClient.runForensics({
        run_id: runId,
        doc_id: target.drawing_doc || 'Drawing.pdf',
        x1: target.drawing_bbox.x1,
        y1: target.drawing_bbox.y1,
        x2: target.drawing_bbox.x2,
        y2: target.drawing_bbox.y2,
        degrade_kind: degradeKind,
        degrade_severity: severity,
        restore_method: restoreMethod,
      });
      setResult(res);
    } catch (err) {
      console.error('Forensics failed:', err);
    }
    setLoading(false);
  };

  return (
    <div className="w-full h-full overflow-y-auto bg-[#050811] p-5 space-y-4 font-mono text-xs">
      <div className="bg-[#0D1322] border border-amber-700/50 rounded-lg p-4">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center space-x-2 text-amber-300 font-bold">
            <Microscope className="w-4 h-4" />
            <span>DIQA Selective Abstention & Neural Restoration Forensics Lab</span>
          </div>
          <span className="text-[10px] bg-amber-950/60 text-amber-300 px-2 py-0.5 rounded border border-amber-700">
            VoL Gate &lt; 60 · Temperature Calibrated CNN (T=0.8569)
          </span>
        </div>

        <p className="text-[11px] text-slate-400 font-sans mb-4">
          Stress-test any extracted component crop with optical degradation to observe OpenCV Variance of Laplacian (VoL) blur gating, calibrated Region CNN probabilities, and why restoration models (DAE/VAE/DocDiff) remain inspection-only previews.
        </p>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-3 mb-4">
          <div>
            <label className="text-slate-400 block mb-1">Target Member Crop</label>
            <select
              value={selectedCompIdx}
              onChange={(e) => setSelectedCompIdx(Number(e.target.value))}
              className="w-full bg-[#070A14] border border-slate-700 rounded px-2 py-1.5 text-white"
            >
              {componentsWithBbox.length === 0 ? (
                <option value={0}>No bounding boxes loaded</option>
              ) : (
                componentsWithBbox.map((c, idx) => (
                  <option key={c.component_id} value={idx}>
                    {c.component_id} ({c.drawing_width_mm}×{c.drawing_depth_mm})
                  </option>
                ))
              )}
            </select>
          </div>

          <div>
            <label className="text-slate-400 block mb-1">Optical Stress Test</label>
            <select
              value={degradeKind}
              onChange={(e) => setDegradeKind(e.target.value)}
              className="w-full bg-[#070A14] border border-slate-700 rounded px-2 py-1.5 text-white"
            >
              <option value="none">None (Clean Original)</option>
              <option value="blur">Optical Lens Blur</option>
              <option value="lowcontrast">Low Contrast Fade</option>
              <option value="noise">Gaussian Scan Noise</option>
            </select>
          </div>

          <div>
            <label className="text-slate-400 block mb-1">Stress Severity: {severity}</label>
            <input
              type="range" min={1} max={3} value={severity}
              onChange={(e) => setSeverity(Number(e.target.value))}
              className="w-full accent-amber-400 mt-1.5"
            />
          </div>

          <div>
            <label className="text-slate-400 block mb-1">Preview Restorer (Safety Check)</label>
            <select
              value={restoreMethod}
              onChange={(e) => setRestoreMethod(e.target.value)}
              className="w-full bg-[#070A14] border border-slate-700 rounded px-2 py-1.5 text-white"
            >
              <option value="dae">DAE Autoencoder</option>
              <option value="vae">VAE Anomaly Restorer</option>
              <option value="diffusion">DocDiff Diffusion (Preview Only)</option>
            </select>
          </div>
        </div>

        <button
          onClick={runStressTest}
          disabled={!runId || !target || loading}
          className="bg-amber-600 hover:bg-amber-500 text-white px-4 py-2 rounded font-bold flex items-center space-x-2 disabled:opacity-40"
        >
          <Play className="w-3.5 h-3.5 fill-current" />
          <span>{loading ? 'Running OpenCV DIQA & CNN Forensics...' : 'Execute Live Forensic Inspection'}</span>
        </button>
      </div>

      {result && (
        <div className="space-y-4">
          {/* Abstention Decision Banner */}
          <div className={`rounded-lg p-3.5 border flex items-center justify-between ${
            result.abstention_triggered
              ? 'bg-amber-950/40 border-amber-500 text-amber-200'
              : 'bg-emerald-950/30 border-emerald-600/60 text-emerald-200'
          }`}>
            <div className="flex items-center space-x-2">
              {result.abstention_triggered ? <ShieldAlert className="w-5 h-5 text-amber-400" /> : <CheckCircle2 className="w-5 h-5 text-emerald-400" />}
              <div>
                <div className="font-bold">{result.abstention_triggered ? 'ABSTENTION TRIGGERED — REFUSED TO FABRICATE' : 'DIQA LEGIBILITY PASSED'}</div>
                <div className="text-[11px]">{result.abstention_reason}</div>
              </div>
            </div>
            <div className="text-right">
              <div className="font-bold text-sm">VoL: {result.diqa.vol_score}</div>
              <div className="text-[10px]">Contrast: {result.diqa.contrast_range}</div>
            </div>
          </div>

          {/* Original vs Stressed vs Restored Images */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <div className="bg-[#0D1322] border border-slate-800 rounded p-3">
              <span className="text-cyan-300 font-bold block mb-2">1. Ground Original Crop</span>
              <div className="bg-white rounded p-2 flex items-center justify-center min-h-[100px]">
                {result.original_crop_b64 && <img src={result.original_crop_b64} alt="Original" className="max-h-28 object-contain" />}
              </div>
            </div>
            <div className="bg-[#0D1322] border border-slate-800 rounded p-3">
              <span className="text-amber-300 font-bold block mb-2">2. Stressed Scan ({degradeKind} s{severity})</span>
              <div className="bg-white rounded p-2 flex items-center justify-center min-h-[100px]">
                {result.stressed_crop_b64 && <img src={result.stressed_crop_b64} alt="Stressed" className="max-h-28 object-contain" />}
              </div>
            </div>
            <div className="bg-[#0D1322] border border-rose-800/60 rounded p-3">
              <span className="text-rose-300 font-bold block mb-2">3. Neural Restorer ({result.restoration_method})</span>
              <div className="bg-white rounded p-2 flex items-center justify-center min-h-[100px]">
                {result.restored_crop_b64 ? (
                  <img src={result.restored_crop_b64} alt="Restored" className="max-h-28 object-contain" />
                ) : (
                  <span className="text-slate-500 text-[10px]">Model checkpoint not present for selected restorer</span>
                )}
              </div>
              <p className="text-[10px] text-rose-300/90 mt-2 flex items-start space-x-1">
                <AlertTriangle className="w-3 h-3 shrink-0 mt-0.5" />
                <span>{result.restoration_warning}</span>
              </p>
            </div>
          </div>

          {/* CNN Calibrated Probabilities */}
          {Object.keys(result.cnn_probabilities).length > 0 && (
            <div className="bg-[#0D1322] border border-slate-800 rounded p-4">
              <div className="font-bold text-white mb-2">
                Calibrated 7-Class Region CNN Prediction: <span className="text-cyan-300">{result.cnn_prediction}</span> ({(result.cnn_confidence * 100).toFixed(1)}%)
              </div>
              <div className="space-y-1.5">
                {Object.entries(result.cnn_probabilities).map(([cls, prob]) => (
                  <div key={cls} className="flex items-center space-x-2 text-[10px]">
                    <span className="w-28 text-slate-400">{cls}</span>
                    <div className="flex-1 bg-slate-900 h-2.5 rounded overflow-hidden">
                      <div className="bg-cyan-500 h-full" style={{ width: `${Math.round(prob * 100)}%` }} />
                    </div>
                    <span className="w-12 text-right text-slate-300">{(prob * 100).toFixed(1)}%</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
