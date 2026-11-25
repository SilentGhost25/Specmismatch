import React, { useState } from 'react';
import { useCanvasStore } from '../../store/useCanvasStore';

interface ScaleRulerCaliperProps {
  points: Array<{ x: number; y: number }>;
  scaleRatio?: number;
  zoom?: number;
  sheetWidthPt?: number;
  sheetHeightPt?: number;
}

export const ScaleRulerCaliper: React.FC<ScaleRulerCaliperProps> = ({
  points,
  scaleRatio = 100,
  zoom = 1.0,
  sheetWidthPt = 841.89,
}) => {
  const clearCaliper = useCanvasStore((s) => s.clearCaliper);
  const [knownMmInput, setKnownMmInput] = useState<string>('6000');
  const [calibratedMmPerSheetPx, setCalibratedMmPerSheetPx] = useState<number | null>(null);

  if (points.length === 0) {
    return (
      <div className="absolute top-28 left-1/2 -translate-x-1/2 z-30 bg-[#070A14]/90 border border-cyan-500/50 rounded px-3 py-1.5 text-[11px] font-mono text-cyan-200 shadow-lg pointer-events-none">
        Caliper Active: Click 2 points on a grid bay or beam to measure or calibrate scale
      </div>
    );
  }

  if (points.length < 2) {
    return (
      <svg className="absolute inset-0 w-full h-full pointer-events-none z-20">
        <circle cx={points[0].x} cy={points[0].y} r="4" fill="#00D2EE" />
      </svg>
    );
  }

  const [p1, p2] = points;
  const dx = p2.x - p1.x;
  const dy = p2.y - p1.y;
  const distScreenPx = Math.sqrt(dx * dx + dy * dy);
  const distSheetPx = distScreenPx / Math.max(zoom, 0.01);

  // Sheet image is rendered at 1200px wide for sheetWidthPt PDF points
  const defaultMmPerSheetPx = (sheetWidthPt / 1200) * 0.352778 * scaleRatio;
  const effectiveMmPerSheetPx = calibratedMmPerSheetPx ?? defaultMmPerSheetPx;
  const trueMm = Math.round(distSheetPx * effectiveMmPerSheetPx);

  const midX = (p1.x + p2.x) / 2;
  const midY = (p1.y + p2.y) / 2;

  const handleCalibrate = () => {
    const val = parseFloat(knownMmInput);
    if (!Number.isNaN(val) && val > 0 && distSheetPx > 1) {
      setCalibratedMmPerSheetPx(val / distSheetPx);
    }
  };

  return (
    <>
      <svg className="absolute inset-0 w-full h-full pointer-events-none z-20">
        <line
          x1={p1.x}
          y1={p1.y}
          x2={p2.x}
          y2={p2.y}
          stroke="#00D2EE"
          strokeWidth="1.5"
          strokeDasharray="4 2"
        />
        <circle cx={p1.x} cy={p1.y} r="3.5" fill="#00D2EE" />
        <circle cx={p2.x} cy={p2.y} r="3.5" fill="#00D2EE" />
        <foreignObject x={midX - 55} y={midY - 20} width="110" height="40">
          <div className="bg-[#070A14]/95 border border-cyan-400 text-cyan-300 text-[10px] font-mono px-1.5 py-0.5 rounded shadow-lg text-center font-bold">
            {trueMm.toLocaleString()} mm {calibratedMmPerSheetPx ? '(Cal)' : ''}
          </div>
        </foreignObject>
      </svg>

      <div className="absolute bottom-4 left-1/2 -translate-x-1/2 z-30 bg-[#070A14]/95 border border-cyan-500/60 rounded-lg px-3 py-2 flex items-center space-x-2 text-[11px] font-mono shadow-2xl">
        <span className="text-slate-300">Ref Length (mm):</span>
        <input
          type="number"
          value={knownMmInput}
          onChange={(e) => setKnownMmInput(e.target.value)}
          className="w-20 bg-slate-900 border border-slate-700 rounded px-1.5 py-0.5 text-white text-xs"
        />
        <button
          onClick={handleCalibrate}
          className="px-2 py-0.5 bg-cyan-700 hover:bg-cyan-600 text-white rounded font-semibold"
        >
          Calibrate
        </button>
        {calibratedMmPerSheetPx !== null && (
          <button
            onClick={() => setCalibratedMmPerSheetPx(null)}
            className="px-2 py-0.5 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded"
          >
            Reset
          </button>
        )}
        <button
          onClick={clearCaliper}
          className="px-2 py-0.5 bg-rose-950/70 hover:bg-rose-900 text-rose-200 rounded border border-rose-700/50"
        >
          Clear
        </button>
      </div>
    </>
  );
};
