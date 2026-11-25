import React, { useState } from 'react';
import { X, AlertTriangle, Upload, CheckCircle, ShieldAlert, Sparkles, FileText } from 'lucide-react';
import { useAuditStore } from '../../store/useAuditStore';
import { useProjectStore } from '../../store/useProjectStore';

export const ScanQualityAdvisoryModal: React.FC = () => {
  const qualityAdvisoryOpen = useAuditStore((s) => s.qualityAdvisoryOpen);
  const setQualityAdvisoryOpen = useAuditStore((s) => s.setQualityAdvisoryOpen);
  const selectedFindingId = useAuditStore((s) => s.selectedFindingId);
  const runId = useProjectStore((s) => s.runId);
  const patchFindingCrop = useAuditStore((s) => s.patchFindingCrop);

  const [patchNote, setPatchNote] = useState('');
  const [targetFindingId, setTargetFindingId] = useState(selectedFindingId || '');
  const [successMsg, setSuccessMsg] = useState(false);

  React.useEffect(() => {
    if (selectedFindingId) {
      setTargetFindingId(selectedFindingId);
    }
  }, [selectedFindingId]);

  if (!qualityAdvisoryOpen) return null;

  const handlePatch = async () => {
    if (!runId || !targetFindingId) return;
    await patchFindingCrop(runId, targetFindingId, patchNote || 'Clean 300 DPI Crop Provided');
    setSuccessMsg(true);
    setTimeout(() => {
      setSuccessMsg(false);
      setQualityAdvisoryOpen(false);
    }, 1500);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
      <div className="bg-[#0D1322] border border-amber-600/70 rounded-lg max-w-xl w-full p-6 shadow-2xl relative select-text font-mono">
        <button
          onClick={() => setQualityAdvisoryOpen(false)}
          className="absolute top-4 right-4 text-slate-400 hover:text-white p-1 rounded hover:bg-slate-800"
        >
          <X className="w-5 h-5" />
        </button>

        <div className="flex items-center space-x-3 mb-4 border-b border-slate-800 pb-3">
          <div className="w-10 h-10 rounded bg-amber-950/60 border border-amber-500/50 flex items-center justify-center text-amber-400">
            <ShieldAlert className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base font-bold text-white tracking-wide">
              Document Quality Advisory & Re-Scan Guide
            </h2>
            <p className="text-xs text-amber-400/90">
              Zero-Fabrication Guardrail: AI Refused to Guess Unreadable Callout
            </p>
          </div>
        </div>

        {/* Epistemic Guardrail Notice */}
        <div className="bg-[#070A14] border border-slate-800 rounded p-4 text-xs text-slate-300 space-y-2 mb-5 font-sans leading-relaxed">
          <p className="text-slate-200">
            <strong>Why did the AI refuse to extract this callout?</strong><br />
            Our Document Image Quality Assessment (DIQA) gatekeeper detected severe optical or motion blur
            (Variance of Laplacian score <span className="text-amber-400 font-mono font-bold">VoL &lt; 60.0</span>)
            or low OCR confidence (<span className="text-amber-400 font-mono font-bold">&lt; 70%</span>).
          </p>
          <p className="text-slate-400 text-[11px]">
            In structural engineering, guessing a degraded digit (e.g. distinguishing 'B01' from '801' or '450mm' from '550mm') creates catastrophic failure risk. The system strictly abstains from guessing.
          </p>
        </div>

        {/* 4 Actionable Guidelines */}
        <div className="space-y-2.5 mb-6 text-xs text-slate-300 font-sans">
          <h3 className="font-mono text-cyan-400 text-xs font-bold uppercase tracking-wider">
            Recommendations for Legally Defensible Scans:
          </h3>
          <ul className="space-y-1.5 list-disc list-inside text-slate-400 text-xs">
            <li><strong className="text-slate-200">Resolution:</strong> Scan at <span className="text-cyan-300 font-mono">≥ 300 DPI</span> (600 DPI for 1/8" scale structural framing details).</li>
            <li><strong className="text-slate-200">Flatness:</strong> Use a flatbed scanner; avoid angled mobile photos (perspective skew distorts calipers by ±3.2%).</li>
            <li><strong className="text-slate-200">Lighting:</strong> Ensure uniform diffuse white lighting without glare or shadows across title blocks.</li>
            <li><strong className="text-slate-200">Best Practice:</strong> Export directly as a <span className="text-emerald-400 font-mono font-bold">Vector PDF</span> from AutoCAD, Revit, or Bluebeam for 0.0ms OCR latency.</li>
          </ul>
        </div>

        {/* Inline Patch Crop Dropzone */}
        <div className="border border-dashed border-slate-700 bg-[#070A14] rounded-lg p-4 text-center">
          <Upload className="w-6 h-6 text-slate-500 mx-auto mb-2" />
          <p className="text-xs text-slate-300 font-bold mb-1">
            Resolve Callout via Single High-Res Crop
          </p>
          <p className="text-[11px] text-slate-500 mb-3">
            Enter finding subject or ID and verified value to update the audit record:
          </p>
          <div className="flex space-x-2 mb-2">
            <input
              type="text"
              placeholder="Finding ID (e.g. B12)"
              value={targetFindingId}
              onChange={(e) => setTargetFindingId(e.target.value)}
              className="bg-slate-900 border border-slate-700 rounded px-2.5 py-1.5 text-xs text-white w-1/3 font-mono"
            />
            <input
              type="text"
              placeholder="Human Verified Note (e.g. B12 depth 550mm confirmed)"
              value={patchNote}
              onChange={(e) => setPatchNote(e.target.value)}
              className="bg-slate-900 border border-slate-700 rounded px-2.5 py-1.5 text-xs text-white w-2/3 font-mono"
            />
          </div>
          <button
            onClick={handlePatch}
            disabled={!targetFindingId}
            className="w-full bg-cyan-600 hover:bg-cyan-500 text-white text-xs py-2 rounded font-mono font-bold transition-colors disabled:opacity-40"
          >
            {successMsg ? '✓ Patch Applied Successfully!' : 'Apply Verified Crop Patch'}
          </button>
        </div>
      </div>
    </div>
  );
};
