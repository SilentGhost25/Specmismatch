import React, { useEffect, useState } from 'react';
import { Command } from 'cmdk';
import { Search, Layers, Sparkles, Trophy, Settings, BarChart3, FileText } from 'lucide-react';
import { useProjectStore } from '../../store/useProjectStore';
import { useSimulationStore } from '../../store/useSimulationStore';
import { useAuditStore } from '../../store/useAuditStore';
import { apiClient } from '../../services/apiClient';
import { FullSuiteMeta } from '../../types/api';

interface CommandPaletteProps {
  onOpenSettings: () => void;
}

export const CommandPalette: React.FC<CommandPaletteProps> = ({ onOpenSettings }) => {
  const [open, setOpen] = useState(false);
  const [suites, setSuites] = useState<FullSuiteMeta[]>([]);

  const loadDemoBlueprint = useProjectStore((s) => s.loadDemoBlueprint);
  const loadGoldenBenchmark = useProjectStore((s) => s.loadGoldenBenchmark);
  const loadFullSuite = useProjectStore((s) => s.loadFullSuite);
  const documents = useProjectStore((s) => s.documents);
  const setActiveDocId = useProjectStore((s) => s.setActiveDocId);
  const setViewMode = useSimulationStore((s) => s.setViewMode);
  const setComparatorOpen = useAuditStore((s) => s.setComparatorOpen);

  useEffect(() => {
    apiClient.getFullSuites().then(setSuites).catch(() => {});
  }, []);

  useEffect(() => {
    const down = (e: KeyboardEvent) => {
      if ((e.key === 'k' || e.key === 'K') && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        setOpen((o) => !o);
      }
    };
    document.addEventListener('keydown', down);
    return () => document.removeEventListener('keydown', down);
  }, []);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-start justify-center pt-24 p-4 animate-in fade-in duration-150" onClick={() => setOpen(false)}>
      <div
        className="w-full max-w-lg liquid-glass-elevated rounded-2xl shadow-2xl overflow-hidden font-mono text-xs animate-in zoom-in-95 duration-150"
        onClick={(e) => e.stopPropagation()}
      >
        <Command className="w-full">
          <div className="flex items-center border-b border-white/[0.08] px-4">
            <Search className="w-4 h-4 text-cyan-400 mr-2.5 shrink-0" />
            <Command.Input
              placeholder="Jump to sheet, load blueprint suite, switch view, or open AI Vault..."
              className="w-full bg-transparent py-3.5 text-white outline-none placeholder:text-slate-400 text-xs"
              autoFocus
            />
          </div>
          <Command.List className="max-h-80 overflow-y-auto p-2.5 space-y-1">
            <Command.Empty className="p-4 text-center text-slate-500 font-mono">No matching commands.</Command.Empty>

            {documents.length > 0 && (
              <Command.Group heading="Active Package Sheets" className="text-[10px] text-slate-400 px-2.5 py-1">
                {documents.map((d) => (
                  <Command.Item
                    key={d.doc_id}
                    onSelect={() => {
                      setActiveDocId(d.doc_id);
                      setViewMode('blueprint');
                      setOpen(false);
                    }}
                    className="flex items-center space-x-2.5 px-3 py-2 rounded-xl text-slate-200 hover:bg-cyan-500/15 hover:text-cyan-200 cursor-pointer transition-colors"
                  >
                    <FileText className="w-3.5 h-3.5 text-cyan-400" />
                    <span>Open {d.filename}</span>
                  </Command.Item>
                ))}
              </Command.Group>
            )}

            <Command.Group heading="Full-Fledged Vector Suites" className="text-[10px] text-slate-400 px-2 py-1">
              {suites.map((s) => (
                <Command.Item
                  key={s.suite_id}
                  onSelect={() => {
                    void loadFullSuite(s.suite_id);
                    setOpen(false);
                  }}
                  className="flex items-center justify-between px-2 py-1.5 rounded text-emerald-300 hover:bg-emerald-950/50 cursor-pointer"
                >
                  <span className="flex items-center space-x-2">
                    <Layers className="w-3.5 h-3.5" />
                    <span>{s.suite_id}</span>
                  </span>
                  <span className="text-[9px] text-slate-400">{s.sheet_size}</span>
                </Command.Item>
              ))}
            </Command.Group>

            <Command.Group heading="Actions & Benchmarks" className="text-[10px] text-slate-400 px-2 py-1">
              <Command.Item
                onSelect={() => { void loadDemoBlueprint('dimension_conflict'); setOpen(false); }}
                className="flex items-center space-x-2 px-2 py-1.5 rounded text-slate-200 hover:bg-slate-800 cursor-pointer"
              >
                <Sparkles className="w-3.5 h-3.5 text-cyan-400" />
                <span>Load Demo: Dimension Conflict</span>
              </Command.Item>
              <Command.Item
                onSelect={() => { void loadGoldenBenchmark('case_01_subtle_50mm_delta'); setOpen(false); }}
                className="flex items-center space-x-2 px-2 py-1.5 rounded text-amber-300 hover:bg-slate-800 cursor-pointer"
              >
                <Trophy className="w-3.5 h-3.5" />
                <span>Load Golden Case 1 (Subtle 50mm Delta)</span>
              </Command.Item>
              <Command.Item
                onSelect={() => { setComparatorOpen(true); setOpen(false); }}
                className="flex items-center space-x-2 px-2 py-1.5 rounded text-slate-200 hover:bg-slate-800 cursor-pointer"
              >
                <BarChart3 className="w-3.5 h-3.5 text-cyan-400" />
                <span>Open Oracle & 6-Suite Stress Gauntlet</span>
              </Command.Item>
              <Command.Item
                onSelect={() => { onOpenSettings(); setOpen(false); }}
                className="flex items-center space-x-2 px-2 py-1.5 rounded text-slate-200 hover:bg-slate-800 cursor-pointer"
              >
                <Settings className="w-3.5 h-3.5 text-cyan-400" />
                <span>Open AI Key Vault & Provider Settings</span>
              </Command.Item>
            </Command.Group>
          </Command.List>
        </Command>
      </div>
    </div>
  );
};
