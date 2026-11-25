import React, { useState, useRef, useEffect } from 'react';
import {
  ShieldCheck, Cpu, Settings, ChevronDown, Trophy, Sparkles,
  BarChart3, AlertTriangle, DollarSign, FolderOpen, Command as CmdIcon, Lock, Zap,
} from 'lucide-react';
import { useProjectStore } from '../../store/useProjectStore';
import { useProviderStore } from '../../store/useProviderStore';
import { useAuditStore } from '../../store/useAuditStore';
import { useSimulationStore } from '../../store/useSimulationStore';
import { apiClient } from '../../services/apiClient';
import { FullSuiteMeta } from '../../types/api';

interface HeaderHUDProps {
  onOpenSettings: () => void;
  onOpenHoldout: () => void;
}

export const HeaderHUD: React.FC<HeaderHUDProps> = ({ onOpenSettings }) => {
  const health = useProjectStore((s) => s.health);
  const runId = useProjectStore((s) => s.runId);
  const activeBenchmarkType = useProjectStore((s) => s.activeBenchmarkType);
  const activeBenchmarkName = useProjectStore((s) => s.activeBenchmarkName);
  const loadDemoBlueprint = useProjectStore((s) => s.loadDemoBlueprint);
  const loadGoldenBenchmark = useProjectStore((s) => s.loadGoldenBenchmark);
  const loadFullSuite = useProjectStore((s) => s.loadFullSuite);
  const takeoffSummary = useProjectStore((s) => s.takeoffSummary);
  const isLoading = useProjectStore((s) => s.isLoading);

  const provider = useProviderStore((s) => s.provider);
  const airGapped = useProviderStore((s) => s.airGapped);
  const latency = useProviderStore((s) => s.latencyMs);

  const findings = useAuditStore((s) => s.findings);
  const setComparatorOpen = useAuditStore((s) => s.setComparatorOpen);
  const setQualityAdvisoryOpen = useAuditStore((s) => s.setQualityAdvisoryOpen);
  const setCustomScenarioModalOpen = useAuditStore((s) => s.setCustomScenarioModalOpen);

  const setViewMode = useSimulationStore((s) => s.setViewMode);

  const hasUnreadable = findings.some((f) => f.type === 'unreadable_callout' || f.low_confidence);
  const conflictCount = findings.filter((f) =>
    ['dimension_conflict', 'boq_scope_gap', 'ibc_egress_violation', 'unclouded_revision_change', 'revision_inconsistency'].includes(f.type)
  ).length;
  const ambiguityCount = findings.filter((f) =>
    ['unit_ambiguity', 'unresolved_match', 'unresolved_reference', 'unreadable_callout', 'low_fidelity_scan', 'revision_unverifiable'].includes(f.type)
  ).length;
  const liveScore = runId
    ? Math.max(10, 100 - Math.min(65, conflictCount * 15) - Math.min(30, ambiguityCount * 10))
    : null;
  const exposureUsd = takeoffSummary?.totals?.estimated_exposure_usd ?? health?.estimated_exposure_usd ?? 0;

  const [menuOpen, setMenuOpen] = useState(false);
  const [menuTab, setMenuTab] = useState<'full' | 'golden' | 'demo'>('full');
  const [fullSuites, setFullSuites] = useState<FullSuiteMeta[]>([]);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    apiClient.getFullSuites().then(setFullSuites).catch(() => {});
  }, []);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) setMenuOpen(false);
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const goldenCases = [
    { id: 'case_01_subtle_50mm_delta', title: 'Case 1: Subtle 50mm Delta', sub: 'Out-of-distribution hidden depth conflict' },
    { id: 'case_02_unit_invariance_control', title: 'Case 2: Unit Invariance Control', sub: 'Cross-unit equivalent negative control' },
    { id: 'case_03_ghost_addendum_cloud', title: 'Case 3: Ghost Addendum Cloud', sub: 'Unclouded member revision trap' },
    { id: 'case_04_omitted_schedule_mark', title: 'Case 4: Omitted Schedule Mark', sub: 'Drawn member omitted from table' },
    { id: 'case_05_permitshield_egress', title: 'Case 5: PermitShield Egress', sub: '40" corridor vs 44" IBC 1020.2 violation' },
    { id: 'case_06_prebid_boq_dollar_gap', title: 'Case 6: Pre-Bid BOQ Dollar Gap', sub: 'Live BOQ takeoff arbitrage audit' },
  ];

  const demoCases = [
    { id: 'dimension_conflict', title: 'Subtle Dimension Conflict', sub: 'Framing Plan vs Beam Schedule mismatch' },
    { id: 'clean', title: 'Clean Negative Control', sub: 'All 3 sheets harmonized (0 false alarms)' },
    { id: 'unresolved_reference', title: 'Unresolved Schedule Mark', sub: 'Beam present on plan, omitted from schedule' },
    { id: 'revision_conflict', title: 'Revision Inconsistency', sub: 'Titleblock revision mismatches Register' },
    { id: 'unit_variation', title: 'Unit Invariance Control', sub: 'Mixed m / mm notation equivalence' },
  ];

  return (
    <header className="h-12 bg-[#070A14] border-b border-slate-800/80 px-3 flex items-center justify-between z-30 select-none shrink-0">
      {/* Brand Logo & Active Mode */}
      <div className="flex items-center space-x-2.5 min-w-0">
        <div className="w-7 h-7 rounded bg-cyan-500/15 border border-cyan-500/40 flex items-center justify-center text-cyan-400 font-bold text-xs tracking-tight shrink-0">
          CG
        </div>
        <div className="min-w-0">
          <div className="flex items-center space-x-2">
            <span className="font-semibold text-sm tracking-wide text-white whitespace-nowrap">
              ConstructGraph Pro
            </span>
            {activeBenchmarkType && (
              <span
                className={`text-[9px] px-1.5 py-0.5 rounded font-mono font-bold uppercase border whitespace-nowrap ${
                  activeBenchmarkType === 'golden'
                    ? 'bg-amber-950/60 text-amber-300 border-amber-600/50'
                    : activeBenchmarkType === 'custom'
                    ? 'bg-purple-950/60 text-purple-300 border-purple-600/50'
                    : activeBenchmarkType === 'full'
                    ? 'bg-emerald-950/60 text-emerald-300 border-emerald-600/50'
                    : 'bg-cyan-950/60 text-cyan-300 border-cyan-600/50'
                }`}
              >
                {activeBenchmarkType === 'golden'
                  ? 'Golden'
                  : activeBenchmarkType === 'custom'
                  ? 'Procedural'
                  : activeBenchmarkType === 'full'
                  ? 'Vector Suite'
                  : 'Demo'}
              </span>
            )}
          </div>
          <p className="text-[10px] text-slate-400 font-mono truncate max-w-[230px]">
            {activeBenchmarkName || health?.project_id || 'Upload CAD/PDF or load scenario'}
          </p>
        </div>
      </div>

      {/* Center: Compact Integrity + Unified Scenarios Dropdown + Benchmarks */}
      <div className="flex items-center space-x-2">
        <div className="bg-[#0D1322] border border-slate-800 rounded px-2.5 py-1 flex items-center space-x-2 text-[11px] font-mono">
          <ShieldCheck
            className={`w-3.5 h-3.5 ${
              liveScore === null ? 'text-slate-500' : liveScore >= 90 ? 'text-emerald-400' : 'text-rose-400'
            }`}
          />
          <span className="font-bold text-white">{liveScore !== null ? `${liveScore}%` : '--'}</span>
          <span className="text-slate-700">|</span>
          <span className={conflictCount > 0 ? 'text-rose-400 font-bold' : 'text-slate-400'}>
            {conflictCount} Conflicts
          </span>
          <span className="text-slate-700">|</span>
          <span className={ambiguityCount > 0 ? 'text-amber-400 font-semibold' : 'text-slate-400'}>
            {ambiguityCount} Unsure
          </span>
          {runId && (
            <>
              <span className="text-slate-700">|</span>
              <button
                onClick={() => setViewMode('takeoff')}
                className="flex items-center space-x-0.5 text-emerald-300 hover:text-emerald-200"
                title="Open Takeoff & Risk Lab"
              >
                <DollarSign className="w-3 h-3" />
                <span>{Math.round(exposureUsd).toLocaleString()}</span>
              </button>
            </>
          )}
        </div>

        {/* Unified Scenarios & Blueprints Menu */}
        <div className="relative" ref={menuRef}>
          <button
            onClick={() => setMenuOpen(!menuOpen)}
            disabled={isLoading}
            className="bg-cyan-950/50 hover:bg-cyan-900/60 border border-cyan-600/50 text-cyan-200 text-xs px-2.5 py-1.5 rounded flex items-center space-x-1.5 transition-all font-mono font-semibold"
          >
            <FolderOpen className="w-3.5 h-3.5 text-cyan-400" />
            <span>Scenarios</span>
            <ChevronDown className="w-3 h-3 text-cyan-400" />
          </button>

          {menuOpen && (
            <div className="absolute right-0 mt-1.5 w-[410px] bg-[#0D1322] border border-slate-700 rounded-lg shadow-2xl z-50 text-xs font-mono overflow-hidden">
              <div className="flex items-center border-b border-slate-800 bg-[#070A14] p-1.5 space-x-1">
                {[
                  { id: 'full' as const, label: `Full Vector (${fullSuites.length})` },
                  { id: 'golden' as const, label: 'Golden (6)' },
                  { id: 'demo' as const, label: 'Demo (5)' },
                ].map((t) => (
                  <button
                    key={t.id}
                    onClick={() => setMenuTab(t.id)}
                    className={`flex-1 py-1 rounded text-[10px] font-bold transition-colors ${
                      menuTab === t.id
                        ? 'bg-cyan-600 text-white'
                        : 'text-slate-400 hover:text-white hover:bg-slate-800'
                    }`}
                  >
                    {t.label}
                  </button>
                ))}
                <button
                  onClick={() => {
                    setCustomScenarioModalOpen(true);
                    setMenuOpen(false);
                  }}
                  className="px-2 py-1 rounded text-[10px] font-bold bg-purple-950/70 border border-purple-600/60 text-purple-200 hover:bg-purple-900 flex items-center space-x-1"
                >
                  <Sparkles className="w-3 h-3" />
                  <span>Live Gen</span>
                </button>
              </div>

              <div className="max-h-80 overflow-y-auto divide-y divide-slate-800/50">
                {menuTab === 'full' &&
                  fullSuites.map((s) => (
                    <button
                      key={s.suite_id}
                      onClick={() => {
                        void loadFullSuite(s.suite_id);
                        setMenuOpen(false);
                      }}
                      className="w-full text-left px-3 py-2 hover:bg-slate-800/70"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-emerald-300">{s.suite_id}</span>
                        <span className="text-[9px] text-cyan-300 bg-cyan-950/70 px-1.5 py-0.5 rounded">{s.sheet_size}</span>
                      </div>
                      <div className="text-[10px] text-slate-400 mt-0.5">{s.challenge}</div>
                    </button>
                  ))}

                {menuTab === 'golden' &&
                  goldenCases.map((c) => (
                    <button
                      key={c.id}
                      onClick={() => {
                        void loadGoldenBenchmark(c.id);
                        setMenuOpen(false);
                      }}
                      className="w-full text-left px-3 py-2 hover:bg-slate-800/70"
                    >
                      <div className="font-bold text-amber-300 flex items-center space-x-1.5">
                        <Trophy className="w-3 h-3" />
                        <span>{c.title}</span>
                      </div>
                      <div className="text-[10px] text-slate-400 mt-0.5">{c.sub}</div>
                    </button>
                  ))}

                {menuTab === 'demo' &&
                  demoCases.map((d) => (
                    <button
                      key={d.id}
                      onClick={() => {
                        void loadDemoBlueprint(d.id);
                        setMenuOpen(false);
                      }}
                      className="w-full text-left px-3 py-2 hover:bg-slate-800/70"
                    >
                      <div className="font-bold text-cyan-300">{d.title}</div>
                      <div className="text-[10px] text-slate-400 mt-0.5">{d.sub}</div>
                    </button>
                  ))}
              </div>
            </div>
          )}
        </div>

        <button
          onClick={() => setComparatorOpen(true)}
          className="bg-slate-800/70 hover:bg-slate-700 border border-slate-700 text-slate-200 text-xs px-2.5 py-1.5 rounded flex items-center space-x-1 font-mono"
          title="Oracle Comparator & 6-Suite Stress-Test Gauntlet"
        >
          <BarChart3 className="w-3.5 h-3.5 text-cyan-400" />
          <span>Benchmarks</span>
        </button>

        {hasUnreadable && (
          <button
            onClick={() => setQualityAdvisoryOpen(true)}
            className="bg-amber-950/60 border border-amber-600/60 text-amber-300 text-xs px-2 py-1.5 rounded flex items-center space-x-1 font-mono animate-pulse"
          >
            <AlertTriangle className="w-3.5 h-3.5" />
            <span>DIQA</span>
          </button>
        )}
      </div>

      {/* Right: Command Palette Shortcut + Live Provider Pill + Settings */}
      <div className="flex items-center space-x-2">
        <span className="hidden lg:inline-flex items-center space-x-1 text-[10px] font-mono text-slate-400 bg-[#0D1322] border border-slate-800 px-2 py-1 rounded">
          <CmdIcon className="w-3 h-3 text-cyan-400" />
          <span>Ctrl+K</span>
        </span>

        <button
          onClick={onOpenSettings}
          className={`flex items-center space-x-1.5 px-2.5 py-1 rounded border text-[11px] font-mono transition-colors ${
            airGapped || provider === 'local'
              ? 'bg-emerald-950/40 border-emerald-800/70 text-emerald-300 hover:border-emerald-600'
              : 'bg-cyan-950/40 border-cyan-700/70 text-cyan-200 hover:border-cyan-500'
          }`}
          title="Open AI Key Vault & Provider Settings"
        >
          {airGapped || provider === 'local' ? <Lock className="w-3 h-3" /> : <Zap className="w-3 h-3" />}
          <span className="uppercase font-bold">{airGapped ? 'AIR-GAPPED' : provider}</span>
          <span className="text-slate-600">·</span>
          <span className="text-[10px]">{latency !== null ? `${latency.toFixed(0)}ms` : 'READY'}</span>
        </button>

        <button
          onClick={onOpenSettings}
          className="p-1.5 hover:bg-slate-800 text-slate-400 hover:text-white rounded border border-transparent hover:border-slate-700"
          title="AI Key Vault Settings"
        >
          <Settings className="w-4 h-4" />
        </button>
      </div>
    </header>
  );
};
