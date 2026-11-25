import React, { useState } from 'react';
import { Database, Play, Lock, Download, FileText } from 'lucide-react';
import { useProjectStore } from '../../store/useProjectStore';
import { apiClient } from '../../services/apiClient';
import { DuckQueryResponse } from '../../types/api';

const SQL_PRESETS = [
  {
    label: 'Cross-Sheet Dimension Diffs',
    sql: `SELECT a.component_id, a.prop, a.doc_id AS doc_a, a.value_mm AS mm_a, b.doc_id AS doc_b, b.value_mm AS mm_b, ROUND(ABS(a.value_mm - b.value_mm), 2) AS delta_mm FROM facts a JOIN facts b ON a.component_id = b.component_id AND a.prop = b.prop AND a.doc_id < b.doc_id WHERE a.prop IN ('width', 'depth') ORDER BY delta_mm DESC`,
  },
  {
    label: 'Unit Normalization Audit',
    sql: `SELECT doc_id, component_id, prop, value AS raw_value, unit AS raw_unit, value_mm FROM facts WHERE unit IS NOT NULL ORDER BY component_id, doc_id`,
  },
  {
    label: 'Unscheduled Elements',
    sql: `SELECT DISTINCT component_id, doc_id, doc_type FROM facts WHERE component_id IS NOT NULL ORDER BY component_id`,
  },
];

export const DuckDBLedgerView: React.FC = () => {
  const runId = useProjectStore((s) => s.runId);
  const certificateSummary = useProjectStore((s) => s.certificateSummary);
  const polygonLoops = useProjectStore((s) => s.polygonLoops);

  const [sql, setSql] = useState(SQL_PRESETS[0].sql);
  const [queryRes, setQueryRes] = useState<DuckQueryResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [certData, setCertData] = useState<Record<string, unknown> | null>(null);

  const executeSql = async (queryText?: string) => {
    if (!runId) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.runDuckQuery(runId, queryText ?? sql);
      setQueryRes(res);
    } catch (err) {
      setError((err as Error).message);
    }
    setLoading(false);
  };

  const downloadCertificate = async () => {
    if (!runId) return;
    const cert = await apiClient.getCertificate(runId);
    setCertData(cert);
    const blob = new Blob([JSON.stringify(cert, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `SpecMismatch_PE_Certificate_${runId}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="w-full h-full overflow-y-auto bg-[#050811] p-5 space-y-4 font-mono text-xs">
      {/* Live DuckDB SQL Console */}
      <div className="bg-[#0D1322] border border-cyan-800/60 rounded-lg p-4 space-y-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2 text-cyan-300 font-bold">
            <Database className="w-4 h-4" />
            <span>In-Memory DuckDB Relational Constraint SQL Console</span>
          </div>
          {queryRes && (
            <span className="text-[10px] text-emerald-300 bg-emerald-950/60 px-2 py-0.5 rounded border border-emerald-700">
              {queryRes.row_count} rows · {queryRes.execution_ms} ms
            </span>
          )}
        </div>

        <div className="flex flex-wrap gap-1.5">
          {SQL_PRESETS.map((p) => (
            <button
              key={p.label}
              onClick={() => {
                setSql(p.sql);
                executeSql(p.sql);
              }}
              className="px-2 py-1 rounded bg-slate-900 hover:bg-slate-800 border border-slate-700 text-[10px] text-cyan-200"
            >
              {p.label}
            </button>
          ))}
        </div>

        <textarea
          value={sql}
          onChange={(e) => setSql(e.target.value)}
          rows={3}
          className="w-full bg-[#070A14] border border-slate-700 rounded p-2.5 text-[11px] text-emerald-300 focus:border-cyan-500 focus:outline-none"
        />

        <div className="flex items-center justify-between">
          <span className="text-[10px] text-slate-500">Read-only SELECT/WITH sandbox over `facts` table</span>
          <button
            onClick={() => executeSql()}
            disabled={!runId || loading}
            className="bg-cyan-600 hover:bg-cyan-500 text-white px-4 py-1.5 rounded font-bold flex items-center space-x-1.5 disabled:opacity-40"
          >
            <Play className="w-3.5 h-3.5 fill-current" />
            <span>{loading ? 'Executing...' : 'Run SQL Query'}</span>
          </button>
        </div>

        {error && <div className="text-rose-400 text-[11px] bg-rose-950/40 p-2 rounded border border-rose-800">{error}</div>}

        {queryRes && (
          <div className="overflow-x-auto max-h-60 border border-slate-800 rounded">
            <table className="w-full text-left text-[10px]">
              <thead className="bg-[#070A14] text-slate-400 border-b border-slate-800">
                <tr>
                  {queryRes.columns.map((col) => (
                    <th key={col} className="py-1.5 px-2">{col}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/50">
                {queryRes.rows.map((row, idx) => (
                  <tr key={idx} className="hover:bg-slate-900/50">
                    {queryRes.columns.map((col) => (
                      <td key={col} className="py-1 px-2 text-slate-200">{String(row[col] ?? '--')}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Cryptographic SHA-256 Chain of Custody & Shapely Loop Diagnostics */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-[#0D1322] border border-emerald-800/60 rounded-lg p-4 space-y-3">
          <div className="flex items-center space-x-2 text-emerald-300 font-bold">
            <Lock className="w-4 h-4" />
            <span>Cryptographic SHA-256 Chain-of-Custody (PE Audit)</span>
          </div>
          {certificateSummary ? (
            <div className="bg-[#070A14] border border-slate-800 rounded p-3 text-[10px] space-y-1.5">
              <div>Root SHA-256: <span className="text-emerald-400 break-all">{certificateSummary.chain_of_custody_root_sha256}</span></div>
              <div>Issued UTC: <span className="text-slate-300">{certificateSummary.issued_at_utc}</span></div>
              <div>Locked Source Documents: <span className="text-cyan-300">{certificateSummary.source_count}</span></div>
            </div>
          ) : (
            <div className="text-slate-500 text-[11px]">Load or run a package to generate cryptographic digest.</div>
          )}

          <div className="flex flex-wrap gap-2">
            <button
              onClick={downloadCertificate}
              disabled={!runId}
              className="px-3 py-1.5 bg-emerald-700 hover:bg-emerald-600 text-white rounded text-[11px] font-bold flex items-center space-x-1.5 disabled:opacity-40"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Export SHA-256 Certificate (.json)</span>
            </button>
            {runId && (
              <a
                href={apiClient.getReportUrl(runId)}
                target="_blank"
                rel="noreferrer"
                className="px-3 py-1.5 bg-slate-800 hover:bg-slate-700 border border-slate-600 text-cyan-300 rounded text-[11px] font-bold flex items-center space-x-1.5"
              >
                <FileText className="w-3.5 h-3.5" />
                <span>Open Standalone HTML Evidence Report</span>
              </a>
            )}
          </div>
          {certData && (
            <pre className="text-[9px] bg-[#070A14] p-2 rounded border border-slate-800 max-h-36 overflow-y-auto text-slate-400">
              {JSON.stringify(certData, null, 2)}
            </pre>
          )}
        </div>

        <div className="bg-[#0D1322] border border-purple-800/60 rounded-lg p-4 space-y-2">
          <div className="text-purple-300 font-bold">Shapely Vector Polygon Loops Detected: {polygonLoops?.closed_loop_count ?? 0}</div>
          <p className="text-[11px] text-slate-400 font-sans">
            Closed vector boundaries (table frames, room boundaries, corridor loops, title blocks) extracted via Shapely 2.2 geometric analysis.
          </p>
          <div className="max-h-40 overflow-y-auto space-y-1 text-[10px]">
            {(polygonLoops?.loops || []).slice(0, 10).map((lp, idx) => (
              <div key={idx} className="bg-[#070A14] border border-slate-800 rounded px-2.5 py-1 flex justify-between">
                <span className="text-purple-200">{lp.doc_id} · {lp.loop_id}</span>
                <span className="text-slate-400">Area {lp.area_pt2} pt² · Pinch {lp.min_pinch_width_pt} pt</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
