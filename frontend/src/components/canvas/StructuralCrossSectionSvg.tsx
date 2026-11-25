import React from 'react';

interface StructuralCrossSectionSvgProps {
  componentId: string;
  drawW: number;
  drawD: number;
  schedW?: number | null;
  schedD?: number | null;
}

export const StructuralCrossSectionSvg: React.FC<StructuralCrossSectionSvgProps> = ({
  componentId,
  drawW,
  drawD,
  schedW,
  schedD,
}) => {
  const sw = schedW ?? drawW;
  const sd = schedD ?? drawD;
  const hasDiff = Math.abs(drawW - sw) > 0.5 || Math.abs(drawD - sd) > 0.5;

  const maxW = Math.max(drawW, sw, 200);
  const maxD = Math.max(drawD, sd, 300);
  const scale = Math.min(110 / maxW, 130 / maxD);

  const dwPx = drawW * scale;
  const ddPx = drawD * scale;
  const swPx = sw * scale;
  const sdPx = sd * scale;

  const cx = 110;
  const topY = 20;

  const drawIx = ((drawW * Math.pow(drawD, 3)) / 12 / 1e6).toFixed(1);
  const schedIx = ((sw * Math.pow(sd, 3)) / 12 / 1e6).toFixed(1);
  const areaDeltaPct = sw * sd > 0 ? (((drawW * drawD - sw * sd) / (sw * sd)) * 100).toFixed(1) : '0.0';

  return (
    <div className="bg-[#050811] border border-slate-800 rounded p-2.5 text-[10px] font-mono">
      <div className="flex items-center justify-between mb-1.5">
        <span className="text-cyan-300 font-bold">Cross-Section ({componentId})</span>
        {hasDiff ? (
          <span className="text-rose-400 font-semibold">Δ Area: {Number(areaDeltaPct) >= 0 ? '+' : ''}{areaDeltaPct}%</span>
        ) : (
          <span className="text-emerald-400">Matched Profile</span>
        )}
      </div>

      <svg viewBox="0 0 220 175" className="w-full h-36 bg-[#070A14] rounded border border-slate-800/70">
        {/* Background CAD grid */}
        <defs>
          <pattern id="secGrid" width="15" height="15" patternUnits="userSpaceOnUse">
            <path d="M 15 0 L 0 0 0 15" fill="none" stroke="#1e293b" strokeWidth="0.5" />
          </pattern>
        </defs>
        <rect width="220" height="175" fill="url(#secGrid)" />

        {/* Schedule Baseline Section (Crimson if mismatch, Emerald if matched) */}
        <rect
          x={cx - swPx / 2}
          y={topY}
          width={swPx}
          height={sdPx}
          fill={hasDiff ? 'rgba(239, 68, 68, 0.14)' : 'rgba(16, 185, 129, 0.16)'}
          stroke={hasDiff ? '#ef4444' : '#10b981'}
          strokeWidth={1.8}
        />

        {/* Drawing Section (Cyan Dashed if differs) */}
        {hasDiff && (
          <rect
            x={cx - dwPx / 2}
            y={topY}
            width={dwPx}
            height={ddPx}
            fill="rgba(6, 182, 212, 0.14)"
            stroke="#22d3ee"
            strokeWidth={1.8}
            strokeDasharray="4 2"
          />
        )}

        {/* Rebar cage corner circles inside primary section */}
        {[
          [cx - dwPx / 2 + 8, topY + 8],
          [cx + dwPx / 2 - 8, topY + 8],
          [cx - dwPx / 2 + 8, topY + ddPx - 8],
          [cx + dwPx / 2 - 8, topY + ddPx - 8],
        ].map(([bx, by], idx) => (
          <circle key={idx} cx={bx} cy={by} r={2.4} fill="#94a3b8" />
        ))}

        {/* Dimension Annotations */}
        <text x={cx} y={13} textAnchor="middle" fill="#22d3ee" fontSize="9">
          B = {drawW}mm {hasDiff && sw !== drawW ? `(Sched ${sw})` : ''}
        </text>
        <text x={cx} y={topY + Math.max(ddPx, sdPx) + 14} textAnchor="middle" fill={hasDiff ? '#fda4af' : '#6ee7b7'} fontSize="9">
          D = {drawD}mm {hasDiff ? `vs Sched ${sd}mm` : ''}
        </text>
      </svg>

      <div className="grid grid-cols-2 gap-2 mt-1.5 text-[9px] text-slate-400">
        <div>
          Plan Ix: <span className="text-cyan-300 font-semibold">{drawIx}×10⁶ mm⁴</span>
        </div>
        <div>
          Sched Ix: <span className={hasDiff ? 'text-rose-300 font-semibold' : 'text-emerald-300'}>{schedIx}×10⁶ mm⁴</span>
        </div>
      </div>
    </div>
  );
};
