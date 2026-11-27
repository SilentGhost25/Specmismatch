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
    <footer className="h-8 liquid-glass border-t border-white/[0.08] px-4 flex items-center justify-between text-[11px] font-mono text-slate-400 z-10 select-none shrink-0 shadow-lg">
      <div className="flex items-center space-x-5 overflow-x-auto">
        <div className="flex items-center space-x-1.5 whitespace-nowrap">
          <Terminal className="w-3.5 h-3.5 text-cyan-400" />
          <span className="text-slate-400">Pipeline:</span>
          <span className={`font-semibold ${runId ? 'text-emerald-400' : 'text-slate-500'}`}>
            {runId
              ? `${telemetry?.tier_used || health?.engine_mode || 'Active'} (${latency ? `${latency.toFixed(1)}ms` : 'ready'})`
              : 'Awaiting Ingestion'}
          </span>
        </div>

        <div className="flex items-center space-x-1.5 whitespace-nowrap">
          <Database className="w-3.5 h-3.5 text-slate-400" />
          <span className="text-slate-400">DuckDB:</span>
          <span className={`font-semibold ${factsCount > 0 ? 'text-white' : 'text-slate-500'}`}>
            {factsCount > 0 ? `${factsCount} facts indexed` : 'Empty'}
          </span>
        </div>

        <div className="flex items-center space-x-1.5 whitespace-nowrap">
          <Activity className="w-3.5 h-3.5 text-cyan-400" />
          <span className="text-slate-400">DIQA VoL:</span>
          <span className={`font-semibold ${diqaVol === 0 ? 'text-slate-500' : diqaVol >= 60 ? 'text-emerald-400' : 'text-amber-400'}`}>
            {diqaVol > 0 ? `${diqaVol.toFixed(1)} (${diqaVol >= 60 ? 'Sharp' : 'Blurry'})` : '--'}
          </span>
        </div>

        {loops > 0 && (
          <div className="flex items-center space-x-1.5 whitespace-nowrap">
            <span className="text-slate-400">Shapely Loops:</span>
            <span className="text-purple-300 font-bold">{loops}</span>
          </div>
        )}

        {cert && (
          <div className="hidden lg:flex items-center space-x-1.5 whitespace-nowrap" title={cert.chain_of_custody_root_sha256}>
            <Lock className="w-3.5 h-3.5 text-emerald-400" />
            <span className="text-slate-400">SHA-256:</span>
            <span className="text-emerald-300 font-semibold">{cert.chain_of_custody_root_sha256.slice(0, 12)}…</span>
          </div>
        )}
      </div>

      <div className="flex items-center space-x-2 shrink-0">
        <Shield className="w-3.5 h-3.5 text-cyan-400" />
        <span className="text-[10px] text-slate-400 tracking-wider">
          FOR HUMAN TECHNICAL REVIEW ONLY · NO DESIGN CERTIFICATION
        </span>
      </div>
    </footer>
  );
};
