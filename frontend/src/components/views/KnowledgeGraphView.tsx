import React, { useEffect, useRef, useState } from 'react';
import * as d3 from 'd3';
import { Network, ArrowUpRight, AlertTriangle, CheckCircle2 } from 'lucide-react';
import { useProjectStore } from '../../store/useProjectStore';
import { useAuditStore } from '../../store/useAuditStore';
import { useSimulationStore } from '../../store/useSimulationStore';
import { useCanvasStore } from '../../store/useCanvasStore';

interface GraphNode extends d3.SimulationNodeDatum {
  id: string;
  label: string;
  kind: 'document' | 'component' | 'finding';
  status: 'verified' | 'mismatch' | 'revision_drift' | 'unresolved' | 'doc';
  radius: number;
  meta?: string;
}

interface GraphLink extends d3.SimulationLinkDatum<GraphNode> {
  status: 'verified' | 'mismatch' | 'unresolved';
  label: string;
}

export const KnowledgeGraphView: React.FC = () => {
  const svgRef = useRef<SVGSVGElement>(null);
  const takeoffSummary = useProjectStore((s) => s.takeoffSummary);
  const documents = useProjectStore((s) => s.documents);
  const findings = useAuditStore((s) => s.findings);
  const selectFinding = useAuditStore((s) => s.selectFinding);
  const setActiveDocId = useProjectStore((s) => s.setActiveDocId);
  const setViewMode = useSimulationStore((s) => s.setViewMode);
  const focusBBox = useCanvasStore((s) => s.focusBBox);

  const [hoveredInfo, setHoveredInfo] = useState<GraphNode | null>(null);

  useEffect(() => {
    const svgEl = svgRef.current;
    if (!svgEl) return;

    const width = svgEl.clientWidth || 860;
    const height = svgEl.clientHeight || 560;
    const svg = d3.select(svgEl);
    svg.selectAll('*').remove();

    const comps = takeoffSummary?.components || [];
    if (comps.length === 0 && documents.length === 0) return;

    const nodes: GraphNode[] = [];
    const links: GraphLink[] = [];
    const seenIds = new Set<string>();

    // Document nodes
    for (const d of documents) {
      const nid = `doc:${d.doc_id}`;
      seenIds.add(nid);
      nodes.push({
        id: nid,
        label: d.doc_id,
        kind: 'document',
        status: 'doc',
        radius: 22,
        meta: 'Source Sheet',
      });
    }

    // Component nodes built purely from live takeoff & findings
    for (const c of comps) {
      const nid = `comp:${c.component_id}`;
      seenIds.add(nid);
      const areaScale = Math.min(20, Math.max(11, Math.sqrt((c.drawing_physics?.area_mm2 || 90000) / 1400)));
      nodes.push({
        id: nid,
        label: c.component_id,
        kind: 'component',
        status: c.status,
        radius: areaScale,
        meta: `${c.drawing_width_mm ?? '?'}×${c.drawing_depth_mm ?? '?'} mm · $${c.drawing_cost_usd.toLocaleString()} · ${c.drawing_co2_kg}kg CO2e`,
      });

      if (c.drawing_doc && seenIds.has(`doc:${c.drawing_doc}`)) {
        links.push({
          source: `doc:${c.drawing_doc}`,
          target: nid,
          status: c.status === 'mismatch' ? 'mismatch' : 'verified',
          label: 'Drawing Spec',
        });
      }
      if (c.schedule_doc && seenIds.has(`doc:${c.schedule_doc}`)) {
        links.push({
          source: `doc:${c.schedule_doc}`,
          target: nid,
          status: c.status === 'mismatch' ? 'mismatch' : c.status === 'unresolved' ? 'unresolved' : 'verified',
          label: 'Schedule Row',
        });
      }
    }

    // Attach document-level or special findings (revision inconsistency, IBC, etc.)
    for (const fd of findings) {
      if (!comps.some((c) => c.finding_ids.includes(fd.finding_id))) {
        const fid = `find:${fd.finding_id}`;
        nodes.push({
          id: fid,
          label: fd.subject,
          kind: 'finding',
          status: 'mismatch',
          radius: 15,
          meta: fd.message,
        });
        for (const ev of fd.evidence) {
          const did = `doc:${ev.provenance.doc_id}`;
          if (seenIds.has(did)) {
            links.push({ source: did, target: fid, status: 'mismatch', label: fd.type });
          }
        }
      }
    }

    const g = svg.append('g');
    svg.call(
      d3.zoom<SVGSVGElement, unknown>()
        .scaleExtent([0.4, 4])
        .on('zoom', (e) => g.attr('transform', e.transform))
    );

    const sim = d3.forceSimulation<GraphNode>(nodes)
      .force('link', d3.forceLink<GraphNode, GraphLink>(links).id((d) => d.id).distance(125))
      .force('charge', d3.forceManyBody().strength(-260))
      .force('center', d3.forceCenter(width / 2, height / 2))
      .force('collision', d3.forceCollide<GraphNode>().radius((d) => d.radius + 14));

    const link = g.append('g')
      .selectAll('line')
      .data(links)
      .enter()
      .append('line')
      .attr('stroke', (d) =>
        d.status === 'mismatch' ? '#ef4444' : d.status === 'unresolved' ? '#f59e0b' : '#10b981'
      )
      .attr('stroke-width', (d) => (d.status === 'verified' ? 1.5 : 2.6))
      .attr('stroke-dasharray', (d) => (d.status === 'verified' ? 'none' : '5,3'))
      .attr('stroke-opacity', (d) => (d.status === 'verified' ? 0.55 : 0.95));

    const node = g.append('g')
      .selectAll('g')
      .data(nodes)
      .enter()
      .append('g')
      .style('cursor', 'pointer')
      .on('mouseenter', (_, d) => setHoveredInfo(d))
      .on('click', (_, d) => {
        if (d.kind === 'component') {
          const comp = comps.find((c) => c.component_id === d.label);
          if (comp?.finding_ids?.[0]) selectFinding(comp.finding_ids[0]);
          if (comp?.drawing_doc) setActiveDocId(comp.drawing_doc);
          if (comp?.drawing_bbox) focusBBox(comp.drawing_bbox);
          setViewMode('blueprint');
        } else if (d.kind === 'document') {
          setActiveDocId(d.label);
          setViewMode('blueprint');
        }
      });

    node.append('circle')
      .attr('r', (d) => d.radius)
      .attr('fill', (d) =>
        d.kind === 'document'
          ? '#0e7490'
          : d.status === 'mismatch'
          ? '#991b1b'
          : d.status === 'revision_drift'
          ? '#9a3412'
          : d.status === 'unresolved'
          ? '#92400e'
          : '#065f46'
      )
      .attr('stroke', (d) =>
        d.kind === 'document'
          ? '#22d3ee'
          : d.status === 'mismatch'
          ? '#f87171'
          : d.status === 'unresolved'
          ? '#fbbf24'
          : '#34d399'
      )
      .attr('stroke-width', 2);

    node.append('text')
      .text((d) => d.label)
      .attr('text-anchor', 'middle')
      .attr('dy', (d) => d.radius + 12)
      .attr('fill', '#e2e8f0')
      .style('font-size', '10px')
      .style('font-family', 'monospace')
      .style('font-weight', 'bold');

    sim.on('tick', () => {
      link
        .attr('x1', (d) => (d.source as GraphNode).x || 0)
        .attr('y1', (d) => (d.source as GraphNode).y || 0)
        .attr('x2', (d) => (d.target as GraphNode).x || 0)
        .attr('y2', (d) => (d.target as GraphNode).y || 0);
      node.attr('transform', (d) => `translate(${d.x || 0},${d.y || 0})`);
    });

    return () => {
      sim.stop();
    };
  }, [takeoffSummary, documents, findings]);

  return (
    <div className="relative w-full h-full bg-[#050811] flex flex-col font-mono select-none">
      {/* Legend & Instructions */}
      <div className="px-4 py-2 border-b border-slate-800 bg-[#070A14] flex items-center justify-between text-[11px]">
        <div className="flex items-center space-x-2 text-cyan-300 font-bold">
          <Network className="w-4 h-4" />
          <span>Cross-Document Entity & Constraint Topology (D3 Force Graph)</span>
        </div>
        <div className="flex items-center space-x-4 text-[10px]">
          <span className="flex items-center space-x-1 text-cyan-300"><span className="w-2.5 h-2.5 rounded-full bg-cyan-600 inline-block" /> Document</span>
          <span className="flex items-center space-x-1 text-emerald-300"><span className="w-2.5 h-2.5 rounded-full bg-emerald-600 inline-block" /> Verified Spec</span>
          <span className="flex items-center space-x-1 text-rose-400"><span className="w-2.5 h-2.5 rounded-full bg-red-600 inline-block" /> Conflict / Broken Constraint</span>
          <span className="flex items-center space-x-1 text-amber-300"><span className="w-2.5 h-2.5 rounded-full bg-amber-600 inline-block" /> Unresolved / Missing</span>
        </div>
      </div>

      {documents.length === 0 ? (
        <div className="flex-1 flex items-center justify-center text-slate-500 text-xs">
          Load a Demo, Golden Holdout, Custom Scenario, or upload PDFs to render the live constraint graph.
        </div>
      ) : (
        <svg ref={svgRef} className="flex-1 w-full h-full" />
      )}

      {/* Live Hovered Node Inspector Card */}
      {hoveredInfo && (
        <div className="absolute bottom-4 left-4 bg-[#0D1322]/95 border border-cyan-500/50 rounded-lg p-3 max-w-sm shadow-2xl text-xs">
          <div className="flex items-center justify-between mb-1">
            <span className="font-bold text-white flex items-center space-x-1.5">
              {hoveredInfo.status === 'mismatch' ? (
                <AlertTriangle className="w-3.5 h-3.5 text-red-400" />
              ) : (
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
              )}
              <span>{hoveredInfo.label}</span>
            </span>
            <span className="text-[10px] text-cyan-300 flex items-center">
              Click node to focus canvas <ArrowUpRight className="w-3 h-3 ml-0.5" />
            </span>
          </div>
          <p className="text-[11px] text-slate-300">{hoveredInfo.meta}</p>
        </div>
      )}
    </div>
  );
};
