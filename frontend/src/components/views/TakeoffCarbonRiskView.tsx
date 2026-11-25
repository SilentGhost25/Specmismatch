import React, { useEffect, useRef } from 'react';
import * as d3 from 'd3';
import { DollarSign, Leaf, SlidersHorizontal, Upload, ArrowUpRight } from 'lucide-react';
import { useProjectStore } from '../../store/useProjectStore';
import { useSimulationStore } from '../../store/useSimulationStore';
import { useCanvasStore } from '../../store/useCanvasStore';

export const TakeoffCarbonRiskView: React.FC = () => {
  const chartRef = useRef<SVGSVGElement>(null);
  const boqInputRef = useRef<HTMLInputElement>(null);

  const runId = useProjectStore((s) => s.runId);
  const takeoffSummary = useProjectStore((s) => s.takeoffSummary);
  const riskArbitrage = useProjectStore((s) => s.riskArbitrage);
  const uploadBoqCsv = useProjectStore((s) => s.uploadBoqCsv);
  const setActiveDocId = useProjectStore((s) => s.setActiveDocId);
  const focusBBox = useCanvasStore((s) => s.focusBBox);

  const {
    tolMm, normalizeIds, convertUnits, concreteRatePerM3,
    assumedSpanM, epdMix, ibcOccupancyGt50, isSimulating, updateParams, setViewMode,
  } = useSimulationStore();

  useEffect(() => {
    const svgEl = chartRef.current;
    if (!svgEl || !takeoffSummary?.components?.length) return;

    const comps = takeoffSummary.components.slice(0, 14);
    const width = svgEl.clientWidth || 620;
    const height = 220;
    const margin = { top: 20, right: 20, bottom: 32, left: 45 };

    const svg = d3.select(svgEl);
    svg.selectAll('*').remove();

    const innerW = width - margin.left - margin.right;
    const innerH = height - margin.top - margin.bottom;
    const g = svg.append('g').attr('transform', `translate(${margin.left},${margin.top})`);

    const x = d3.scaleBand()
      .domain(comps.map((c) => c.component_id))
      .range([0, innerW])
      .padding(0.25);

    const maxVol = d3.max(comps, (c) => Math.max(c.drawing_volume_m3, c.schedule_volume_m3)) || 1;
    const y = d3.scaleLinear().domain([0, maxVol * 1.15]).range([innerH, 0]);

    g.append('g')
      .attr('transform', `translate(0,${innerH})`)
      .call(d3.axisBottom(x))
      .selectAll('text')
      .attr('fill', '#94a3b8')
      .style('font-size', '9px');

    g.append('g')
      .call(d3.axisLeft(y).ticks(4))
      .selectAll('text')
      .attr('fill', '#94a3b8')
      .style('font-size', '9px');

    // Drawing Volume Bars
    g.selectAll('.bar-draw')
      .data(comps)
      .enter()
      .append('rect')
      .attr('x', (d) => x(d.component_id) || 0)
      .attr('y', (d) => y(d.drawing_volume_m3))
      .attr('width', x.bandwidth() / 2)
      .attr('height', (d) => innerH - y(d.drawing_volume_m3))
      .attr('fill', '#22d3ee');

    // Schedule Volume Bars (Red if discrepancy, Emerald if matched)
    g.selectAll('.bar-sched')
      .data(comps)
      .enter()
      .append('rect')
      .attr('x', (d) => (x(d.component_id) || 0) + x.bandwidth() / 2)
      .attr('y', (d) => y(d.schedule_volume_m3))
      .attr('width', x.bandwidth() / 2)
      .attr('height', (d) => innerH - y(d.schedule_volume_m3))
      .attr('fill', (d) => (d.status === 'mismatch' ? '#ef4444' : '#10b981'));
  }, [takeoffSummary]);

  const totals = takeoffSummary?.totals;

  return (
    <div className="w-full h-full overflow-y-auto bg-[#050811] p-4 space-y-4 font-mono text-xs">
      {/* Live Parametric What-If Control Deck */}
      <div className="bg-[#0D1322] border border-cyan-800/60 rounded-lg p-4">
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center space-x-2 text-cyan-300 font-bold">
            <SlidersHorizontal className="w-4 h-4" />
            <span>Live "What-If" Simulation Controls ({isSimulating ? 'Recalculating...' : 'Stateless <20ms Engine'})</span>
          </div>
          {runId && (
            <div>
              <input
                ref={boqInputRef}
                type="file"
                accept=".csv"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) uploadBoqCsv(f);
                }}
              />
              <button
                onClick={() => boqInputRef.current?.click()}
                className="px-2.5 py-1 bg-emerald-950/60 hover:bg-emerald-900 border border-emerald-600/60 text-emerald-300 rounded text-[11px] flex items-center space-x-1"
              >
                <Upload className="w-3 h-3" />
                <span>Upload Custom BOQ (.csv)</span>
              </button>
            </div>
          )}
        </div>

        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 text-[11px]">
          <div>
            <label className="text-slate-400 block mb-1">
              Dimension Tolerance: <strong className="text-white">{tolMm.toFixed(1)} mm</strong>
            </label>
            <input
              type="range" min={0} max={100} step={0.5} value={tolMm}
              onChange={(e) => updateParams({ tolMm: Number(e.target.value) })}
              className="w-full accent-cyan-400"
            />
          </div>

          <div>
            <label className="text-slate-400 block mb-1">
              Concrete Rate: <strong className="text-emerald-300">${concreteRatePerM3}/m³</strong>
            </label>
            <input
              type="range" min={120} max={500} step={10} value={concreteRatePerM3}
              onChange={(e) => updateParams({ concreteRatePerM3: Number(e.target.value) })}
              className="w-full accent-emerald-400"
            />
          </div>

          <div>
            <label className="text-slate-400 block mb-1">
              Assumed Beam Span: <strong className="text-white">{assumedSpanM.toFixed(1)} m</strong>
            </label>
            <input
              type="range" min={3} max={12} step={0.5} value={assumedSpanM}
              onChange={(e) => updateParams({ assumedSpanM: Number(e.target.value) })}
              className="w-full accent-cyan-400"
            />
          </div>

          <div>
            <label className="text-slate-400 block mb-1">EPD Concrete Mix (CO2e)</label>
            <select
              value={epdMix}
              onChange={(e) => updateParams({ epdMix: e.target.value as 'opc_c30' | 'scm_30_slag' | 'recycled_rca' })}
              className="w-full bg-[#070A14] border border-slate-700 rounded px-2 py-1 text-white"
            >
              <option value="opc_c30">Standard OPC C30/37 (340 kg/m³)</option>
              <option value="scm_30_slag">Low-Carbon 30% Slag (238 kg/m³)</option>
              <option value="recycled_rca">Recycled Aggregate+SCM (204 kg/m³)</option>
            </select>
          </div>
        </div>

        <div className="flex flex-wrap gap-4 mt-3 pt-3 border-t border-slate-800 text-[11px]">
          <label className="flex items-center space-x-1.5 text-slate-300 cursor-pointer">
            <input type="checkbox" checked={normalizeIds} onChange={(e) => updateParams({ normalizeIds: e.target.checked })} />
            <span>Canonical ID Normalization (`b-01` → `B01`)</span>
          </label>
          <label className="flex items-center space-x-1.5 text-slate-300 cursor-pointer">
            <input type="checkbox" checked={convertUnits} onChange={(e) => updateParams({ convertUnits: e.target.checked })} />
            <span>Unit Conversion Invariance (`0.45m` ≡ `450mm`)</span>
          </label>
          <label className="flex items-center space-x-1.5 text-slate-300 cursor-pointer">
            <input type="checkbox" checked={ibcOccupancyGt50} onChange={(e) => updateParams({ ibcOccupancyGt50: e.target.checked })} />
            <span>IBC Occupancy &gt; 50 (44" Corridor Min)</span>
          </label>
        </div>
      </div>

      {/* Live Commercial & Embodied Carbon KPI Cards */}
      {totals && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="bg-[#0D1322] border border-slate-800 rounded p-3">
            <span className="text-[10px] text-slate-400">Plan Concrete Volume</span>
            <div className="text-lg font-bold text-cyan-300 mt-1">{totals.drawing_volume_m3} m³</div>
            <div className="text-[10px] text-slate-500">Schedule: {totals.schedule_volume_m3} m³</div>
          </div>
          <div className="bg-[#0D1322] border border-slate-800 rounded p-3">
            <span className="text-[10px] text-slate-400 flex items-center space-x-1"><DollarSign className="w-3 h-3 text-emerald-400" /><span>Cost Exposure Risk</span></span>
            <div className="text-lg font-bold text-rose-400 mt-1">${totals.estimated_exposure_usd.toLocaleString()}</div>
            <div className="text-[10px] text-slate-500">Package Value: ${totals.drawing_cost_usd.toLocaleString()}</div>
          </div>
          <div className="bg-[#0D1322] border border-slate-800 rounded p-3">
            <span className="text-[10px] text-slate-400 flex items-center space-x-1"><Leaf className="w-3 h-3 text-emerald-400" /><span>Embodied Carbon (CO2e)</span></span>
            <div className="text-lg font-bold text-emerald-300 mt-1">{totals.drawing_co2_kg.toLocaleString()} kg</div>
            <div className="text-[10px] text-slate-500">Saved vs OPC: {totals.carbon_savings_vs_opc_kg.toLocaleString()} kg</div>
          </div>
          <div className="bg-[#0D1322] border border-slate-800 rounded p-3">
            <span className="text-[10px] text-slate-400">Carbon Variance (Mismatch)</span>
            <div className="text-lg font-bold text-amber-300 mt-1">{totals.carbon_variance_kg >= 0 ? '+' : ''}{totals.carbon_variance_kg} kg</div>
            <div className="text-[10px] text-slate-500">{takeoffSummary?.epd_label}</div>
          </div>
        </div>
      )}

      {/* D3 Volume Chart & Pre-Bid Risk Arbitrage Table */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-[#0D1322] border border-slate-800 rounded-lg p-3">
          <div className="flex items-center justify-between mb-2">
            <span className="font-bold text-slate-200">D3 Per-Beam Volume (Drawing vs Schedule m³)</span>
            <div className="flex space-x-3 text-[10px]">
              <span className="text-cyan-300">■ Drawing</span>
              <span className="text-emerald-400">■ Sched Match</span>
              <span className="text-rose-400">■ Conflict</span>
            </div>
          </div>
          <svg ref={chartRef} className="w-full h-56" />
        </div>

        <div className="bg-[#0D1322] border border-slate-800 rounded-lg p-3 overflow-y-auto max-h-68">
          <span className="font-bold text-slate-200 block mb-2">Pre-Bid Contractual Risk & Liability Allocation</span>
          {riskArbitrage.length === 0 ? (
            <div className="text-slate-500 py-10 text-center">No active financial or code exposure under current tolerances.</div>
          ) : (
            <div className="space-y-2">
              {riskArbitrage.map((r) => (
                <div key={r.finding_id} className="bg-[#070A14] border border-slate-800 rounded p-2.5 flex items-center justify-between">
                  <div>
                    <div className="font-bold text-white">{r.subject} — <span className="text-amber-300">{r.risk_owner}</span></div>
                    <div className="text-[10px] text-slate-400">{r.contract_clause} · Likelihood {r.likelihood_pct}% · ~{r.schedule_delay_days}d delay</div>
                  </div>
                  <div className="text-rose-400 font-bold">${r.financial_impact_usd.toLocaleString()}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Live Extracted Member Takeoff Table */}
      {takeoffSummary?.components?.length ? (
        <div className="bg-[#0D1322] border border-slate-800 rounded-lg p-3 overflow-x-auto">
          <span className="font-bold text-slate-200 block mb-2">Structural Member Schedule, Physics & Carbon Ledger (Click Row to Focus Canvas)</span>
          <table className="w-full text-left text-[11px]">
            <thead className="text-slate-400 border-b border-slate-800">
              <tr>
                <th className="py-1.5 px-2">Mark</th>
                <th className="py-1.5 px-2">Drawing (mm)</th>
                <th className="py-1.5 px-2">Schedule (mm)</th>
                <th className="py-1.5 px-2">Ix (10⁶ mm⁴)</th>
                <th className="py-1.5 px-2">Vol (m³)</th>
                <th className="py-1.5 px-2">CO2e (kg)</th>
                <th className="py-1.5 px-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {takeoffSummary.components.map((c) => (
                <tr
                  key={c.component_id}
                  onClick={() => {
                    if (c.drawing_doc) setActiveDocId(c.drawing_doc);
                    if (c.drawing_bbox) focusBBox(c.drawing_bbox);
                    setViewMode('blueprint');
                  }}
                  className="hover:bg-slate-800/60 cursor-pointer"
                >
                  <td className="py-1.5 px-2 font-bold text-cyan-300 flex items-center space-x-1">
                    <span>{c.component_id}</span>
                    <ArrowUpRight className="w-3 h-3 opacity-60" />
                  </td>
                  <td className="py-1.5 px-2 text-white">{c.drawing_width_mm ?? '--'} × {c.drawing_depth_mm ?? '--'}</td>
                  <td className="py-1.5 px-2 text-slate-300">{c.schedule_width_mm ?? '--'} × {c.schedule_depth_mm ?? '--'}</td>
                  <td className="py-1.5 px-2 text-slate-400">{c.drawing_physics.ix_mm4_e6}</td>
                  <td className="py-1.5 px-2 text-slate-300">{c.drawing_volume_m3}</td>
                  <td className="py-1.5 px-2 text-emerald-300">{c.drawing_co2_kg}</td>
                  <td className="py-1.5 px-2">
                    <span className={`px-1.5 py-0.5 rounded text-[9px] uppercase font-bold ${
                      c.status === 'verified'
                        ? 'bg-emerald-950 text-emerald-300'
                        : c.status === 'mismatch'
                        ? 'bg-red-950 text-red-300'
                        : 'bg-amber-950 text-amber-300'
                    }`}>
                      {c.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
};
