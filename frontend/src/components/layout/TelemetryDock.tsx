import React from 'react';
import { Terminal, Shield, Database, Activity, Lock } from 'lucide-react';
import { useProjectStore } from '../../store/useProjectStore';

export const TelemetryDock: React.FC = () => {
  const runId = useProjectStore((s) => s.runId);
  const health = useProjectStore((s) => s.health);
  const telemetry = useProjectStore((s) => s.telemetry);
  const cert = useProjectStore((s) => s.certificateSummary);

  const latency = telemetry?.inference_latency_ms ?? health?.inference_latency_ms;
  const factsCount = telemetry?.duckdb_summary?.total_facts ?? health?.duckdb_facts_count ?? 0;
  const diqaVol = telemetry?.diqa_avg_vol ?? health?.diqa_avg_vol ?? 0;
  const loops = telemetry?.closed_loops_detected ?? 0;

  return (
    <footer className="h-8.5 liquid-glass border-t border-white/[0.1] px-4 flex items-center justify-between text-[11px] font-mono text-slate-400 z-10 select-none shrink-0 shadow-xl">
      <div className="flex items-center space-x-6 overflow-x-auto">
        <div className="flex items-center space-x-2 whitespace-nowrap">
          <span className="w-1.5 h-1.5 rounded-full bg-cyan-400 animate-pulse shadow-[0_0_6px_rgba(0,210,238,0.8)]" />
          <Terminal className="w-3.5 h-3.5 text-cyan-400" />
          <span className="text-slate-400 font-semibold">Engine:</span>
          <span className={`font-bold ${runId ? 'text-emerald-300' : 'text-slate-400'}`}>
            {runId
              ? `${telemetry?.tier_used || health?.engine_mode || 'Active'} (${latency ? `${latency.toFixed(1)}ms` : 'ready'})`
              : 'Standby / Awaiting Ingestion'}
          </span>
        </div>

        <div className="flex items-center space-x-2 whitespace-nowrap">
          <Database className="w-3.5 h-3.5 text-slate-400" />
          <span className="text-slate-400 font-semibold">DuckDB:</span>
          <span className={`font-bold ${factsCount > 0 ? 'text-white' : 'text-slate-500'}`}>
            {factsCount > 0 ? `${factsCount} facts indexed` : '0 facts'}
          </span>
        </div>

        <div className="flex items-center space-x-2 whitespace-nowrap">
          <Activity className="w-3.5 h-3.5 text-cyan-400" />
          <span className="text-slate-400 font-semibold">DIQA VoL:</span>
          <span className={`font-bold ${diqaVol === 0 ? 'text-slate-500' : diqaVol >= 60 ? 'text-emerald-300' : 'text-amber-300'}`}>
            {diqaVol > 0 ? `${diqaVol.toFixed(1)} (${diqaVol >= 60 ? 'Sharp 400DPI' : 'Review Quality'})` : '--'}
          </span>
        </div>

        {loops > 0 && (
          <div className="flex items-center space-x-1.5 whitespace-nowrap">
            <span className="text-slate-400 font-semibold">Shapely Loops:</span>
            <span className="text-purple-300 font-bold bg-purple-500/20 px-2 py-0.5 rounded-full border border-purple-500/40">{loops}</span>
          </div>
        )}

        {cert && (
          <div className="hidden lg:flex items-center space-x-1.5 whitespace-nowrap" title={cert.chain_of_custody_root_sha256}>
            <Lock className="w-3.5 h-3.5 text-emerald-400" />
            <span className="text-slate-400 font-semibold">SHA-256 Ledger:</span>
            <span className="text-emerald-300 font-mono font-bold">{cert.chain_of_custody_root_sha256.slice(0, 10)}…</span>
          </div>
        )}
      </div>

      <div className="flex items-center space-x-1.5 shrink-0 pl-3 whitespace-nowrap">
        <Shield className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
        <span className="text-[10px] text-slate-400 tracking-wider font-semibold whitespace-nowrap">
          TECHNICAL AI AUDIT · VERIFY WITH SEOR
        </span>
      </div>
    </footer>
  );
};
