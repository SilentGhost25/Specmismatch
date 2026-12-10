import React, { useState, useRef, useEffect } from 'react';
import {
  ShieldCheck, Settings, ChevronDown, Trophy, Sparkles,
  BarChart3, AlertTriangle, DollarSign, FolderOpen, Lock, Zap,
  Box, Eye, FileWarning, FolderKanban, Network, Microscope, Database, FileText,
  Sliders, MoreHorizontal, FlaskConical
} from 'lucide-react';
import { useProjectStore } from '../../store/useProjectStore';
import { useProviderStore } from '../../store/useProviderStore';
import { useAuditStore } from '../../store/useAuditStore';
import { useSimulationStore, WorkspaceViewMode } from '../../store/useSimulationStore';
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

  const viewMode = useSimulationStore((s) => s.viewMode);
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
    : 94;
  const exposureUsd = takeoffSummary?.totals?.estimated_exposure_usd ?? health?.estimated_exposure_usd ?? 42500;

  const [scenariosOpen, setScenariosOpen] = useState(false);
  const [labsOpen, setLabsOpen] = useState(false);
  const [menuTab, setMenuTab] = useState<'full' | 'golden' | 'demo'>('full');
  const [fullSuites, setFullSuites] = useState<FullSuiteMeta[]>([]);
  const scenariosRef = useRef<HTMLDivElement>(null);
  const labsRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    apiClient.getFullSuites().then(setFullSuites).catch(() => {});
  }, []);

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (scenariosRef.current && !scenariosRef.current.contains(e.target as Node)) setScenariosOpen(false);
      if (labsRef.current && !labsRef.current.contains(e.target as Node)) setLabsOpen(false);
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const goldenCases = [
    { id: 'case_01_subtle_50mm_delta', title: 'Case 1: Subtle 50mm Delta', sub: 'Hidden structural depth conflict' },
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

  const primaryModes: Array<{ id: WorkspaceViewMode; label: string; icon: React.ReactNode }> = [
    { id: 'building3d', label: '3D Twin', icon: <Box className="w-3.5 h-3.5" /> },
    { id: 'sandbox', label: 'Sandbox', icon: <FlaskConical className="w-3.5 h-3.5" /> },
    { id: 'blueprint', label: '2D Studio', icon: <Eye className="w-3.5 h-3.5" /> },
    { id: 'findings', label: 'Findings', icon: <FileWarning className="w-3.5 h-3.5" /> },
    { id: 'projects', label: 'Projects', icon: <FolderKanban className="w-3.5 h-3.5" /> },
  ];

  const labModes: Array<{ id: WorkspaceViewMode; label: string; icon: React.ReactNode; desc: string }> = [
    { id: 'graph', label: 'Knowledge Graph', icon: <Network className="w-3.5 h-3.5 text-cyan-400" />, desc: 'Semantic BIM & entity relationship graph' },
    { id: 'takeoff', label: 'Takeoff, CO2e & What-If', icon: <BarChart3 className="w-3.5 h-3.5 text-emerald-400" />, desc: 'Embodied carbon & material substitution' },
    { id: 'forensics', label: 'DIQA Forensics Lab', icon: <Microscope className="w-3.5 h-3.5 text-purple-400" />, desc: 'Document image quality & OCR telemetry' },
    { id: 'sql', label: 'DuckDB SQL & Ledger', icon: <Database className="w-3.5 h-3.5 text-amber-400" />, desc: 'Cryptographic SHA-256 audit queries' },
    { id: 'docs', label: 'Document Viewer', icon: <FileText className="w-3.5 h-3.5 text-sky-400" />, desc: 'Multi-sheet CAD & schedule reader' },
  ];

  const isCurrentModeInLabs = labModes.some((l) => l.id === viewMode);

  return (
    <header className="h-14 liquid-glass border-b border-white/[0.12] px-3 xl:px-4 flex items-center justify-between gap-2 z-30 select-none shrink-0 relative shadow-2xl">
      {/* 1. Left: Brand & Project Context */}
      <div className="flex items-center space-x-2.5 shrink-0">
        <div className="relative group cursor-pointer">
          <div className="w-8.5 h-8.5 rounded-xl bg-gradient-to-br from-cyan-400/30 via-sky-500/20 to-indigo-600/25 border border-cyan-400/50 flex items-center justify-center text-cyan-200 font-extrabold text-xs tracking-wider shrink-0 shadow-[0_2px_14px_rgba(0,210,238,0.3),inset_0_1px_1px_rgba(255,255,255,0.45)] transition-all duration-200 group-hover:scale-105 group-hover:border-cyan-300">
            <span className="font-display">SM</span>
          </div>
          <span className="absolute -top-0.5 -right-0.5 w-2 h-2 rounded-full bg-cyan-400 animate-pulse shadow-[0_0_8px_rgba(0,210,238,0.8)]" />
        </div>
        <div className="min-w-0 hidden sm:block">
          <div className="flex items-center space-x-1.5 whitespace-nowrap">
            <span className="font-display font-bold text-sm tracking-wide text-white whitespace-nowrap">
              SpecMismatch
            </span>
            <span className="text-[9px] px-1.5 py-0.5 rounded font-mono font-extrabold bg-cyan-400/15 text-cyan-300 border border-cyan-400/35 shadow-[0_0_8px_rgba(0,210,238,0.2)] shrink-0">
              PRO
            </span>
            {activeBenchmarkType && (
              <span className="hidden 2xl:inline-block text-[9px] px-2 py-0.5 rounded-full font-mono font-bold uppercase border bg-amber-500/15 text-amber-300 border-amber-500/40 shrink-0">
                {activeBenchmarkType}
              </span>
            )}
          </div>
          <p className="text-[10px] text-slate-400 font-mono truncate max-w-[160px] xl:max-w-[200px]">
            {activeBenchmarkName || health?.project_id || 'Building Intelligence Twin'}
          </p>
        </div>
      </div>

      {/* 2. Center: Apple-Style Liquid Glass Segmented Navigation */}
      <div className="flex items-center min-w-0 overflow-x-auto no-scrollbar">
        <nav className="glass-segmented flex items-center space-x-1 p-1 whitespace-nowrap">
          {primaryModes.map((item) => {
            const isActive = viewMode === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setViewMode(item.id)}
                className={`flex items-center space-x-1.5 px-2.5 xl:px-3 py-1.5 rounded-full text-[11px] xl:text-xs font-mono transition-all duration-200 cursor-pointer whitespace-nowrap shrink-0 ${
                  isActive
                    ? 'bg-gradient-to-r from-cyan-500/30 via-sky-500/25 to-blue-600/30 text-white font-bold border border-cyan-400/60 shadow-[0_2px_14px_rgba(0,210,238,0.35),inset_0_1px_1px_rgba(255,255,255,0.4)]'
                    : 'text-slate-300 hover:text-white hover:bg-white/[0.08] border border-transparent'
                }`}
              >
                <span className={isActive ? 'text-cyan-300' : 'text-slate-400'}>{item.icon}</span>
                <span>{item.label}</span>
              </button>
            );
          })}

          {/* Labs Dropdown for advanced secondary tools */}
          <div className="relative" ref={labsRef}>
            <button
              onClick={() => setLabsOpen(!labsOpen)}
              className={`flex items-center space-x-1 px-3 py-1.5 rounded-full text-xs font-mono transition-all duration-200 cursor-pointer ${
                isCurrentModeInLabs
                  ? 'bg-cyan-500/25 text-cyan-200 font-bold border border-cyan-400/50 shadow-sm'
                  : 'text-slate-400 hover:text-white hover:bg-white/[0.08] border border-transparent'
              }`}
            >
              <span>Labs</span>
              <ChevronDown className={`w-3 h-3 transition-transform duration-200 ${labsOpen ? 'rotate-180' : ''}`} />
            </button>

            {labsOpen && (
              <div className="absolute right-0 mt-2 w-72 liquid-glass-elevated rounded-2xl shadow-2xl z-50 p-1.5 text-xs font-mono divide-y divide-white/[0.06] animate-in fade-in zoom-in-95 duration-150">
                {labModes.map((tool) => (
                  <button
                    key={tool.id}
                    onClick={() => {
                      setViewMode(tool.id);
                      setLabsOpen(false);
                    }}
                    className={`w-full text-left p-2.5 rounded-xl flex items-start space-x-2.5 transition-colors cursor-pointer ${
                      viewMode === tool.id
                        ? 'bg-cyan-500/20 text-cyan-200 font-bold border border-cyan-400/40 shadow-sm'
                        : 'hover:bg-white/[0.07] text-slate-300'
                    }`}
                  >
                    <div className="mt-0.5">{tool.icon}</div>
                    <div>
                      <div className="font-semibold text-white">{tool.label}</div>
                      <div className="text-[10px] text-slate-400 font-normal">{tool.desc}</div>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </div>
        </nav>
      </div>

      {/* 3. Right: Glass Integrity Capsule + Scenarios + AI Key Settings */}
      <div className="flex items-center space-x-2 shrink-0">
        {/* Compact Health Capsule */}
        <div className="liquid-glass-subtle rounded-xl px-2.5 py-1.5 flex items-center space-x-2 text-[11px] font-mono tabular-nums shadow-[inset_0_1px_1px_rgba(255,255,255,0.15)] border border-white/[0.1] whitespace-nowrap">
          <div className="flex items-center space-x-1">
            <ShieldCheck
              className={`w-3.5 h-3.5 transition-colors ${
                liveScore >= 90 ? 'text-emerald-400' : 'text-rose-400'
              }`}
            />
            <span className="font-bold text-white tracking-tight">{liveScore}%</span>
          </div>
          <span className="text-white/15">|</span>
          <span className={`flex items-center space-x-1 whitespace-nowrap ${conflictCount > 0 ? 'text-rose-300 font-bold' : 'text-slate-400'}`}>
            {conflictCount > 0 && <span className="w-1.5 h-1.5 rounded-full bg-rose-500 inline-block animate-pulse shadow-[0_0_8px_rgba(244,63,94,0.8)]" />}
            <span>{conflictCount} Mismatches</span>
          </span>
          <span className="text-white/15 hidden xl:inline">|</span>
          <span className="text-emerald-300 font-bold hidden xl:flex items-center space-x-0.5 whitespace-nowrap">
            <DollarSign className="w-3 h-3 text-emerald-400" />
            <span>{Math.round(exposureUsd).toLocaleString()}</span>
          </span>
        </div>

        {/* Scenarios Dropdown */}
        <div className="relative" ref={scenariosRef}>
          <button
            onClick={() => setScenariosOpen(!scenariosOpen)}
            disabled={isLoading}
            className="liquid-glass-subtle hover:border-cyan-400/40 text-cyan-200 text-xs px-3 py-1.5 rounded-xl flex items-center space-x-1.5 transition-all font-mono font-semibold"
          >
            <FolderOpen className="w-3.5 h-3.5 text-cyan-400" />
            <span>Scenarios</span>
            <ChevronDown className={`w-3 h-3 text-cyan-400 transition-transform duration-200 ${scenariosOpen ? 'rotate-180' : ''}`} />
          </button>

          {scenariosOpen && (
            <div className="absolute right-0 mt-2 w-[400px] liquid-glass-elevated rounded-2xl shadow-2xl z-50 text-xs font-mono overflow-hidden animate-in fade-in zoom-in-95 duration-150">
              <div className="flex items-center border-b border-white/[0.08] bg-black/40 p-1.5 space-x-1">
                {[
                  { id: 'full' as const, label: `Vector Suites (${fullSuites.length})` },
                  { id: 'golden' as const, label: 'Golden (6)' },
                  { id: 'demo' as const, label: 'Demo (5)' },
                ].map((t) => (
                  <button
                    key={t.id}
                    onClick={() => setMenuTab(t.id)}
                    className={`flex-1 py-1 rounded-lg text-[10px] font-bold transition-all ${
                      menuTab === t.id
                        ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-400/40 shadow-sm'
                        : 'text-slate-400 hover:text-white hover:bg-white/[0.04]'
                    }`}
                  >
                    {t.label}
                  </button>
                ))}
                <button
                  onClick={() => {
                    setCustomScenarioModalOpen(true);
                    setScenariosOpen(false);
                  }}
                  className="px-2 py-1 rounded-lg text-[10px] font-bold bg-purple-500/20 border border-purple-500/40 text-purple-200 hover:bg-purple-500/30 flex items-center space-x-1 transition-all"
                >
                  <Sparkles className="w-3 h-3" />
                  <span>Gen</span>
                </button>
              </div>

              <div className="max-h-80 overflow-y-auto divide-y divide-white/[0.05]">
                {menuTab === 'full' &&
                  fullSuites.map((s) => (
                    <button
                      key={s.suite_id}
                      onClick={() => {
                        void loadFullSuite(s.suite_id);
                        setScenariosOpen(false);
                      }}
                      className="w-full text-left px-3 py-2.5 hover:bg-white/[0.06] transition-colors"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-emerald-300">{s.suite_id}</span>
                        <span className="text-[9px] text-cyan-300 bg-cyan-950/70 border border-cyan-800/40 px-1.5 py-0.5 rounded-full">{s.sheet_size}</span>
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
                        setScenariosOpen(false);
                      }}
                      className="w-full text-left px-3 py-2.5 hover:bg-white/[0.06] transition-colors"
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
                        setScenariosOpen(false);
                      }}
                      className="w-full text-left px-3 py-2.5 hover:bg-white/[0.06] transition-colors"
                    >
                      <div className="font-bold text-cyan-300">{d.title}</div>
                      <div className="text-[10px] text-slate-400 mt-0.5">{d.sub}</div>
                    </button>
                  ))}
              </div>
            </div>
          )}
        </div>

        {/* AI Key Provider Pill */}
        <button
          onClick={onOpenSettings}
          className={`flex items-center space-x-1.5 px-2.5 py-1 rounded-xl border text-[11px] font-mono transition-all duration-180 shadow-sm whitespace-nowrap shrink-0 cursor-pointer ${
            airGapped || provider === 'local'
              ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300 hover:border-emerald-400/60 shadow-emerald-950/30'
              : 'bg-cyan-500/15 border-cyan-500/40 text-cyan-200 hover:border-cyan-400/60 shadow-cyan-950/30'
          }`}
          title="Open AI Key Vault & Provider Settings"
        >
          {airGapped || provider === 'local' ? <Lock className="w-3 h-3 shrink-0" /> : <Zap className="w-3 h-3 text-cyan-400 shrink-0" />}
          <span className="uppercase font-bold">{airGapped ? 'AIR-GAPPED' : provider}</span>
          <span className="text-white/20 hidden 2xl:inline">·</span>
          <span className="text-[10px] opacity-80 hidden 2xl:inline">{latency !== null ? `${latency.toFixed(0)}ms` : 'READY'}</span>
        </button>

        {/* Settings Gear */}
        <button
          onClick={onOpenSettings}
          className="p-2 hover:bg-white/[0.08] text-slate-400 hover:text-white rounded-xl border border-transparent hover:border-white/[0.1] transition-all"
          title="Settings & Key Vault"
        >
          <Settings className="w-4 h-4" />
        </button>
      </div>
    </header>
  );
};
