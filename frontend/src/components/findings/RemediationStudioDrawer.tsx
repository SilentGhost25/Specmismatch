import React, { useEffect, useState } from 'react';
import {
  X, Wrench, Copy, Check, Download, ShieldCheck, DollarSign,
  Clock, FileCode, FileText, Sparkles, CheckCircle2, Eye,
} from 'lucide-react';
import { useAuditStore } from '../../store/useAuditStore';
import { useProjectStore } from '../../store/useProjectStore';
import { useSimulationStore } from '../../store/useSimulationStore';
import { useProviderStore } from '../../store/useProviderStore';
import { RemediationResponse } from '../../types/api';

export const RemediationStudioDrawer: React.FC = () => {
  const runId = useProjectStore((s) => s.runId);
  const lastFixResult = useProjectStore((s) => s.lastFixResult);
  const activeFindingId = useAuditStore((s) => s.activeRemediationFindingId);
  const closeRemediation = useAuditStore((s) => s.closeRemediation);
  const fetchRemediation = useAuditStore((s) => s.fetchRemediation);
  const applyVisualFix = useAuditStore((s) => s.applyVisualFix);
  const remediations = useAuditStore((s) => s.remediations);
  const isRemediating = useAuditStore((s) => s.isRemediating);
  const isApplyingFix = useAuditStore((s) => s.isApplyingFix);

  const concreteRatePerM3 = useSimulationStore((s) => s.concreteRatePerM3);
  const assumedSpanM = useSimulationStore((s) => s.assumedSpanM);
  const epdMix = useSimulationStore((s) => s.epdMix);
  const setSplitMode = useSimulationStore((s) => s.setSplitMode);
  const setViewMode = useSimulationStore((s) => s.setViewMode);
  const provider = useProviderStore((s) => s.provider);

  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [selectedOption, setSelectedOption] = useState<string | undefined>(undefined);

  useEffect(() => {
    if (runId && activeFindingId) {
      fetchRemediation(runId, activeFindingId, provider, selectedOption, {
        concrete_rate_per_m3: concreteRatePerM3,
        assumed_span_m: assumedSpanM,
        epd_mix: epdMix,
      });
    }
  }, [runId, activeFindingId, selectedOption, concreteRatePerM3, assumedSpanM, epdMix, provider]);

  useEffect(() => {
    setSelectedOption(undefined);
  }, [activeFindingId]);

  if (!activeFindingId) return null;

  const data: RemediationResponse | undefined = remediations[activeFindingId];
  const activeOptId = data?.selected_option || selectedOption || data?.remediation_options?.[0]?.option_id || 'opt_schedule_governs';

  const handleCopy = (text: string, key: string) => {
    navigator.clipboard.writeText(text);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 2000);
  };

  const handleDownload = (content: string, filename: string) => {
    const blob = new Blob([content], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleApplyLivePdfFix = async () => {
    if (!runId || !activeFindingId) return;
    await applyVisualFix(runId, activeFindingId, activeOptId);
    setViewMode('blueprint');
    setSplitMode('before_after');
  };

  const fixMatchesActive = lastFixResult && lastFixResult.finding_id === activeFindingId;

  return (
    <div className="fixed inset-y-0 right-0 z-50 w-[540px] bg-[#0A0E1A] border-l border-slate-800 shadow-2xl flex flex-col font-mono select-text transition-transform duration-300">
      {/* Header */}
      <div className="h-14 border-b border-slate-800 px-5 flex items-center justify-between shrink-0 bg-[#070A14]">
        <div className="flex items-center space-x-2.5">
          <div className="w-8 h-8 rounded bg-cyan-950/60 border border-cyan-500/40 flex items-center justify-center text-cyan-400">
            <Wrench className="w-4 h-4" />
          </div>
          <div>
            <h2 className="text-sm font-bold text-white tracking-wide">
              Autonomous Remediation & Live PDF Auto-Fix
            </h2>
            <p className="text-[11px] text-slate-400">
              Option-Driven Synthesis · PyMuPDF Redraw · Closed-Loop Verification
            </p>
          </div>
        </div>
        <button
          onClick={closeRemediation}
          className="text-slate-400 hover:text-white p-1 rounded hover:bg-slate-800"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      {/* Body Content */}
      <div className="flex-1 overflow-y-auto p-5 space-y-5 text-xs text-slate-300">
        {isRemediating && !data ? (
          <div className="flex items-center justify-center h-48 text-cyan-400 animate-pulse">
            Synthesizing evidence-driven pathways & CAD formats...
          </div>
        ) : data ? (
          <>
            {/* Component Subject & Live Auto-Fix CTA */}
            <div className="bg-[#0D1322] border border-cyan-800/60 rounded-lg p-3.5 space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <span className="text-[10px] text-slate-500 uppercase block">Target Component</span>
                  <span className="text-sm font-bold text-white">{data.subject}</span>
                </div>
                <span className="text-[10px] bg-cyan-950/80 text-cyan-300 border border-cyan-700/60 px-2 py-0.5 rounded uppercase">
                  AIA A201 Evaluated
                </span>
              </div>

              <button
                onClick={handleApplyLivePdfFix}
                disabled={isApplyingFix}
                className="w-full bg-gradient-to-r from-cyan-600 to-emerald-600 hover:from-cyan-500 hover:to-emerald-500 text-white py-2 px-3 rounded font-bold flex items-center justify-center space-x-2 shadow-lg shadow-cyan-950/50 transition-all disabled:opacity-50"
              >
                <Sparkles className="w-4 h-4" />
                <span>
                  {isApplyingFix
                    ? 'Redacting PDF & Drawing Revision Cloud...'
                    : 'Draw Live Proposed Fix PDF + Run Closed-Loop Re-Audit'}
                </span>
              </button>

              {fixMatchesActive && lastFixResult && (
                <div className="bg-emerald-950/40 border border-emerald-600/60 rounded p-2.5 space-y-1.5 text-[11px]">
                  <div className="flex items-center justify-between text-emerald-300 font-bold">
                    <span className="flex items-center space-x-1.5">
                      <CheckCircle2 className="w-4 h-4" />
                      <span>
                        Closed-Loop Re-Audit: {lastFixResult.closed_loop_verification.before_findings_count} →{' '}
                        {lastFixResult.closed_loop_verification.after_findings_count} Mismatches
                      </span>
                    </span>
                    <button
                      onClick={() => {
                        setViewMode('blueprint');
                        setSplitMode('before_after');
                      }}
                      className="text-[10px] bg-emerald-800/60 hover:bg-emerald-700 px-2 py-0.5 rounded text-white flex items-center space-x-1"
                    >
                      <Eye className="w-3 h-3" />
                      <span>Before/After View</span>
                    </button>
                  </div>
                  <div className="text-[10px] text-slate-300 flex items-center justify-between">
                    <span>
                      Patched: <strong className="text-white">{lastFixResult.patched_doc_id}</strong> ({lastFixResult.cloud_label})
                    </span>
                    <a
                      href={`/static/runs/${runId}/${lastFixResult.patched_doc_id}`}
                      download={lastFixResult.patched_doc_id}
                      className="text-cyan-300 hover:underline font-semibold"
                    >
                      Download PDF
                    </a>
                  </div>
                </div>
              )}
            </div>

            {/* Section 1: Root-Cause Diagnosis */}
            <div className="bg-[#0D1322] border border-slate-800 rounded-lg p-4 space-y-2.5">
              <div className="flex items-center space-x-2 text-cyan-400 font-bold text-xs uppercase tracking-wider">
                <span>🔍 Root-Cause Diagnosis</span>
              </div>
              <div className="text-amber-300 font-semibold text-xs">
                {data.root_cause_diagnosis.likely_cause}
              </div>
              <p className="text-slate-400 text-[11px] leading-relaxed">
                {data.root_cause_diagnosis.engineering_context}
              </p>
              <div className="bg-[#070A14] border border-slate-800/80 rounded p-2.5 text-[10px] text-slate-400 flex items-start space-x-2">
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-400 shrink-0 mt-0.5" />
                <span>{data.root_cause_diagnosis.contract_precedence}</span>
              </div>
            </div>

            {/* Section 2: Interactive Clickable Remediation Pathways */}
            <div className="space-y-2">
              <span className="text-xs font-bold text-slate-300 uppercase tracking-wider block">
                Select Remediation Strategy (Click to Re-Synthesize Outputs)
              </span>
              {data.remediation_options.map((opt) => {
                const isSelected = opt.option_id === activeOptId;
                return (
                  <button
                    key={opt.option_id}
                    type="button"
                    onClick={() => setSelectedOption(opt.option_id)}
                    className={`w-full text-left p-3 rounded-lg border text-xs transition-all cursor-pointer ${
                      isSelected
                        ? 'bg-cyan-950/40 border-cyan-400 ring-1 ring-cyan-400/50 shadow-lg shadow-cyan-950/40'
                        : 'bg-[#0D1322] border-slate-800 hover:border-slate-600'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-1.5">
                      <span className={`font-bold ${isSelected ? 'text-cyan-200' : 'text-slate-200'}`}>
                        {isSelected ? '● ' : '○ '}
                        {opt.title}
                      </span>
                      <div className="flex items-center space-x-1">
                        {opt.recommended && (
                          <span className="text-[9px] bg-cyan-900/60 text-cyan-300 px-1.5 py-0.5 rounded border border-cyan-700">
                            RECOMMENDED
                          </span>
                        )}
                        {isSelected && (
                          <span className="text-[9px] bg-emerald-900/70 text-emerald-300 px-1.5 py-0.5 rounded border border-emerald-600">
                            ACTIVE
                          </span>
                        )}
                      </div>
                    </div>
                    <p className="text-slate-400 text-[11px] mb-2">{opt.action}</p>
                    <div className="flex flex-wrap gap-3 text-[10px] text-slate-400 font-mono">
                      <span className="flex items-center space-x-1">
                        <DollarSign className="w-3 h-3 text-emerald-400" />
                        <span>{opt.cost_impact}</span>
                      </span>
                      <span className="flex items-center space-x-1">
                        <Clock className="w-3 h-3 text-amber-400" />
                        <span>{opt.schedule_impact}</span>
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>

            {/* Section 3: Generated Dynamic Formats */}
            <div className="space-y-3">
              <span className="text-xs font-bold text-slate-300 uppercase tracking-wider block">
                Export Dynamic Corrected Engineering Formats ({activeOptId})
              </span>

              <div className="bg-[#070A14] border border-slate-800 rounded-lg p-3 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-white flex items-center space-x-1.5">
                    <FileText className="w-3.5 h-3.5 text-cyan-400" />
                    <span>Reconciled Table Row (CSV)</span>
                  </span>
                  <div className="flex space-x-1.5">
                    <button onClick={() => handleCopy(data.fixed_formats.corrected_schedule_row_csv, 'csv')} className="px-2 py-1 bg-slate-800 hover:bg-slate-700 rounded text-[10px] text-slate-300 flex items-center space-x-1">
                      {copiedKey === 'csv' ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                      <span>Copy</span>
                    </button>
                    <button onClick={() => handleDownload(data.fixed_formats.corrected_schedule_row_csv, `${data.subject}_fixed.csv`)} className="px-2 py-1 bg-cyan-900/50 hover:bg-cyan-800/60 rounded text-[10px] text-cyan-300 flex items-center space-x-1">
                      <Download className="w-3 h-3" />
                      <span>Download</span>
                    </button>
                  </div>
                </div>
                <pre className="text-[10px] bg-slate-900/80 p-2 rounded text-slate-300 overflow-x-auto">
                  {data.fixed_formats.corrected_schedule_row_csv}
                </pre>
              </div>

              <div className="bg-[#070A14] border border-slate-800 rounded-lg p-3 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-white flex items-center space-x-1.5">
                    <FileCode className="w-3.5 h-3.5 text-purple-400" />
                    <span>AutoCAD Vector Script (.SCR at Real Sheet BBox)</span>
                  </span>
                  <button onClick={() => handleCopy(data.fixed_formats.corrected_cad_callout_dxf, 'dxf')} className="px-2 py-1 bg-slate-800 hover:bg-slate-700 rounded text-[10px] text-slate-300 flex items-center space-x-1">
                    {copiedKey === 'dxf' ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                    <span>Copy Script</span>
                  </button>
                </div>
                <pre className="text-[10px] bg-slate-900/80 p-2 rounded text-slate-300 overflow-x-auto">
                  {data.fixed_formats.corrected_cad_callout_dxf}
                </pre>
              </div>

              <div className="bg-[#070A14] border border-slate-800 rounded-lg p-3 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-white flex items-center space-x-1.5">
                    <FileText className="w-3.5 h-3.5 text-emerald-400" />
                    <span>AIA / CSI Addendum Bulletin</span>
                  </span>
                  <button onClick={() => handleCopy(data.fixed_formats.addendum_bulletin_text, 'addendum')} className="px-2 py-1 bg-slate-800 hover:bg-slate-700 rounded text-[10px] text-slate-300 flex items-center space-x-1">
                    {copiedKey === 'addendum' ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                    <span>Copy Clause</span>
                  </button>
                </div>
                <pre className="text-[10px] bg-slate-900/80 p-2 rounded text-slate-300 whitespace-pre-wrap">
                  {data.fixed_formats.addendum_bulletin_text}
                </pre>
              </div>
            </div>
          </>
        ) : null}
      </div>
    </div>
  );
};
