import React from 'react';
import { motion } from 'motion/react';
import { Finding } from '../../types/blueprint';
import { PolygonLoop, RegionDecision, TakeoffComponent } from '../../types/api';

interface CADAnnotationOverlayProps {
  sheetWidthPt: number;
  sheetHeightPt: number;
  activeDocId: string | null;
  activePage: number;
  findings: Finding[];
  selectedFindingId: string | null;
  verifiedComps: TakeoffComponent[];
  docLoops: PolygonLoop[];
  docDecisions: RegionDecision[];
  layers: {
    mismatches: boolean;
    verified: boolean;
    unsure: boolean;
    excluded: boolean;
    loops: boolean;
  };
  onSelectFinding: (id: string) => void;
  onSelectComp: (comp: TakeoffComponent | null) => void;
  onSelectDecision: (rd: RegionDecision | null) => void;
  onHoverBox: (bbox: { x1: number; y1: number; x2: number; y2: number } | null) => void;
}

function createScallopedCloudPath(x1: number, y1: number, x2: number, y2: number, r: number = 7): string {
  const pts = [
    { x: x1, y: y1 },
    { x: x2, y: y1 },
    { x: x2, y: y2 },
    { x: x1, y: y2 },
  ];
  let path = '';
  for (let i = 0; i < pts.length; i++) {
    const p1 = pts[i];
    const p2 = pts[(i + 1) % pts.length];
    const dx = p2.x - p1.x;
    const dy = p2.y - p1.y;
    const dist = Math.hypot(dx, dy);
    if (dist < 1) continue;
    const count = Math.max(2, Math.round(dist / (r * 1.5)));
    const stepX = dx / count;
    const stepY = dy / count;
    const nx = dy / dist;
    const ny = -dx / dist;
    const bulge = r * 0.65;
    if (i === 0) path += `M ${p1.x.toFixed(1)} ${p1.y.toFixed(1)} `;
    for (let j = 0; j < count; j++) {
      const sx = p1.x + stepX * j;
      const sy = p1.y + stepY * j;
      const ex = p1.x + stepX * (j + 1);
      const ey = p1.y + stepY * (j + 1);
      const mx = (sx + ex) / 2 + nx * bulge;
      const my = (sy + ey) / 2 + ny * bulge;
      path += `Q ${mx.toFixed(1)} ${my.toFixed(1)} ${ex.toFixed(1)} ${ey.toFixed(1)} `;
    }
  }
  return path + 'Z';
}

export const CADAnnotationOverlay: React.FC<CADAnnotationOverlayProps> = ({
  sheetWidthPt,
  sheetHeightPt,
  activeDocId,
  activePage,
  findings,
  selectedFindingId,
  verifiedComps,
  docLoops,
  docDecisions,
  layers,
  onSelectFinding,
  onSelectComp,
  onSelectDecision,
  onHoverBox,
}) => {
  const scaleFactor = Math.max(1, sheetWidthPt / 842);
  const strokeBase = 1.6 * scaleFactor;
  const cloudRadius = 7 * scaleFactor;
  const tagW = 128 * scaleFactor;
  const tagH = 20 * scaleFactor;
  const fontSize = 9.5 * scaleFactor;

  const activeItems = findings.flatMap((f) =>
    f.evidence
      .filter(
        (ev) =>
          ev.provenance?.doc_id === activeDocId &&
          ev.provenance?.bbox &&
          (ev.provenance?.page ?? 1) === activePage
      )
      .map((ev, idx) => ({ finding: f, ev, key: `${f.finding_id}-${idx}` }))
  );

  return (
    <svg
      viewBox={`0 0 ${sheetWidthPt} ${sheetHeightPt}`}
      className="absolute inset-0 w-full h-full pointer-events-none z-20 overflow-visible"
    >
      <defs>
        <pattern
          id="cad-hatch-purple"
          width={8 * scaleFactor}
          height={8 * scaleFactor}
          patternTransform="rotate(45)"
          patternUnits="userSpaceOnUse"
        >
          <line
            x1="0"
            y1="0"
            x2="0"
            y2={8 * scaleFactor}
            stroke="rgba(168, 85, 247, 0.35)"
            strokeWidth={1.2 * scaleFactor}
          />
        </pattern>
        <marker
          id="cad-arrow-red"
          viewBox="0 0 10 10"
          refX="8"
          refY="5"
          markerWidth="5"
          markerHeight="5"
          orient="auto-start-reverse"
        >
          <path d="M 0 1.5 L 10 5 L 0 8.5 Z" fill="#F43F5E" />
        </marker>
        <marker
          id="cad-arrow-amber"
          viewBox="0 0 10 10"
          refX="8"
          refY="5"
          markerWidth="5"
          markerHeight="5"
          orient="auto-start-reverse"
        >
          <path d="M 0 1.5 L 10 5 L 0 8.5 Z" fill="#F59E0B" />
        </marker>
        <marker
          id="cad-arrow-cyan"
          viewBox="0 0 10 10"
          refX="8"
          refY="5"
          markerWidth="5"
          markerHeight="5"
          orient="auto-start-reverse"
        >
          <path d="M 0 1.5 L 10 5 L 0 8.5 Z" fill="#22D3EE" />
        </marker>
      </defs>

      {/* Layer: Shapely Closed Polygons with Diagonal Hatching */}
      {layers.loops &&
        docLoops.map((lp) => (
          <g key={lp.loop_id}>
            <rect
              x={lp.bbox.x1}
              y={lp.bbox.y1}
              width={Math.max(4, lp.bbox.x2 - lp.bbox.x1)}
              height={Math.max(4, lp.bbox.y2 - lp.bbox.y1)}
              fill="url(#cad-hatch-purple)"
              stroke="#A855F7"
              strokeWidth={strokeBase * 0.8}
              strokeDasharray={`${4 * scaleFactor} ${2 * scaleFactor}`}
            />
          </g>
        ))}

      {/* Layer: Unsure & Excluded Explainability Regions */}
      {(layers.unsure || layers.excluded) &&
        docDecisions
          .filter(
            (rd) =>
              (layers.excluded && rd.status === 'intentionally_excluded') ||
              (layers.unsure && rd.status === 'unsure_abstained')
          )
          .map((rd) => {
            const isUnsure = rd.status === 'unsure_abstained';
            const w = Math.max(8 * scaleFactor, rd.bbox.x2 - rd.bbox.x1);
            const h = Math.max(8 * scaleFactor, rd.bbox.y2 - rd.bbox.y1);
            return (
              <rect
                key={rd.region_id}
                x={rd.bbox.x1}
                y={rd.bbox.y1}
                width={w}
                height={h}
                fill={isUnsure ? 'rgba(245, 158, 11, 0.14)' : 'rgba(148, 163, 184, 0.08)'}
                stroke={isUnsure ? '#F59E0B' : '#94A3B8'}
                strokeWidth={strokeBase * 0.7}
                strokeDasharray={isUnsure ? `${3 * scaleFactor} ${2 * scaleFactor}` : undefined}
                className="pointer-events-auto cursor-pointer"
                onClick={(e) => {
                  e.stopPropagation();
                  onSelectDecision(rd);
                }}
              />
            );
          })}

      {/* Layer: Verified Structural Members (Subtle CAD Witness Brackets) */}
      {layers.verified &&
        verifiedComps.map((c) => {
          const b = c.drawing_bbox!;
          const pad = 3 * scaleFactor;
          return (
            <g
              key={c.component_id}
              className="pointer-events-auto cursor-pointer"
              onClick={(e) => {
                e.stopPropagation();
                onSelectComp(c);
              }}
            >
              <rect
                x={b.x1 - pad}
                y={b.y1 - pad}
                width={Math.max(10 * scaleFactor, b.x2 - b.x1 + pad * 2)}
                height={Math.max(10 * scaleFactor, b.y2 - b.y1 + pad * 2)}
                rx={2 * scaleFactor}
                fill="rgba(16, 185, 129, 0.06)"
                stroke="rgba(16, 185, 129, 0.55)"
                strokeWidth={strokeBase * 0.75}
              />
            </g>
          );
        })}

      {/* Layer: Flagged Mismatches (Scalloped Cloud + Witness Ticks + Elbow Leader + Tag) */}
      {layers.mismatches &&
        activeItems.map(({ finding: f, ev, key }, idx) => {
          const b = ev.provenance.bbox!;
          const isSelected = selectedFindingId === f.finding_id;
          const isConflict = ['dimension_conflict', 'boq_scope_gap', 'ibc_egress_violation'].includes(f.type);
          const isUnsure = f.type === 'unreadable_callout' || f.low_confidence;
          const color = isSelected || isConflict ? '#F43F5E' : isUnsure ? '#F59E0B' : '#22D3EE';
          const arrowId = isSelected || isConflict ? 'cad-arrow-red' : isUnsure ? 'cad-arrow-amber' : 'cad-arrow-cyan';

          const pad = 5 * scaleFactor;
          const x1 = b.x1 - pad;
          const y1 = b.y1 - pad;
          const x2 = Math.max(x1 + 14 * scaleFactor, b.x2 + pad);
          const y2 = Math.max(y1 + 12 * scaleFactor, b.y2 + pad);
          const cx = (x1 + x2) / 2;
          const cy = (y1 + y2) / 2;

          // Quadrant-aware non-overlapping leader elbow placement
          const placeAbove = cy > sheetHeightPt * 0.25;
          const placeRight = cx < sheetWidthPt * 0.75;
          const elbowX = placeRight ? x2 + 16 * scaleFactor : x1 - 16 * scaleFactor;
          const elbowY = placeAbove ? y1 - (18 + (idx % 3) * 14) * scaleFactor : y2 + (18 + (idx % 3) * 14) * scaleFactor;
          const tagX = placeRight ? elbowX : elbowX - tagW;
          const tagY = elbowY - tagH / 2;

          const cloudPath = createScallopedCloudPath(x1, y1, x2, y2, cloudRadius);
          const leaderPath = `M ${placeRight ? x2 : x1} ${cy} L ${elbowX} ${elbowY}`;
          const tick = 4 * scaleFactor;

          return (
            <g
              key={key}
              className="pointer-events-auto cursor-pointer"
              onClick={(e) => {
                e.stopPropagation();
                onSelectFinding(f.finding_id);
              }}
              onMouseEnter={() => onHoverBox(b)}
              onMouseLeave={() => onHoverBox(null)}
            >
              {/* Scalloped CAD Revision Cloud */}
              <motion.path
                d={cloudPath}
                fill={isSelected ? 'rgba(244, 63, 94, 0.14)' : 'rgba(244, 63, 94, 0.05)'}
                stroke={color}
                strokeWidth={isSelected ? strokeBase * 1.4 : strokeBase}
                strokeLinejoin="round"
                initial={{ pathLength: 0.3, opacity: 0.6 }}
                animate={{ pathLength: 1, opacity: 1 }}
                transition={{ duration: 0.35, ease: 'easeOut' }}
              />

              {/* Dimension Witness Slash Ticks on corners */}
              <line x1={x1 - tick} y1={y1 + tick} x2={x1 + tick} y2={y1 - tick} stroke={color} strokeWidth={strokeBase * 0.9} />
              <line x1={x2 - tick} y1={y2 + tick} x2={x2 + tick} y2={y2 - tick} stroke={color} strokeWidth={strokeBase * 0.9} />

              {/* Elbow Leader Line with CAD Arrowhead */}
              <motion.path
                d={leaderPath}
                fill="none"
                stroke={color}
                strokeWidth={strokeBase * 0.95}
                markerStart={`url(#${arrowId})`}
                initial={{ pathLength: 0 }}
                animate={{ pathLength: 1 }}
                transition={{ duration: 0.25 }}
              />

              {/* Compact Non-Occluding Callout Pill */}
              <g transform={`translate(${tagX}, ${tagY})`}>
                <rect
                  width={tagW}
                  height={tagH}
                  rx={3 * scaleFactor}
                  fill="#070A14"
                  fillOpacity="0.94"
                  stroke={color}
                  strokeWidth={isSelected ? strokeBase * 1.2 : strokeBase * 0.8}
                />
                <text
                  x={6 * scaleFactor}
                  y={tagH * 0.68}
                  fill={isSelected ? '#FDA4AF' : '#E2E8F0'}
                  fontSize={fontSize}
                  fontFamily="JetBrains Mono, monospace"
                  fontWeight="700"
                >
                  {f.subject.slice(0, 18)}
                </text>
              </g>
            </g>
          );
        })}
    </svg>
  );
};
