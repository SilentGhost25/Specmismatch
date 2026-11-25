import React, { useState } from 'react';
import { Map, Minimize2 } from 'lucide-react';

interface MinimapProps {
  sheetUrl: string;
  sheetWidthPt: number;
  sheetHeightPt: number;
  zoom: number;
  pan: { x: number; y: number };
  containerWidth: number;
  containerHeight: number;
  onJumpTo: (pan: { x: number; y: number }) => void;
}

export const Minimap: React.FC<MinimapProps> = ({
  sheetUrl,
  sheetWidthPt,
  sheetHeightPt,
  zoom,
  pan,
  containerWidth,
  containerHeight,
  onJumpTo,
}) => {
  const [collapsed, setCollapsed] = useState(false);
  if (!sheetUrl) return null;

  const miniW = 160;
  const miniH = Math.round(miniW * (sheetHeightPt / Math.max(sheetWidthPt, 1)));
  const fullImgW = 1200;
  const fullImgH = 1200 * (sheetHeightPt / Math.max(sheetWidthPt, 1));

  const viewLeftPct = Math.max(0, Math.min(1, (-pan.x / zoom - 48) / fullImgW));
  const viewTopPct = Math.max(0, Math.min(1, (-pan.y / zoom - 48) / fullImgH));
  const viewWPct = Math.max(0.08, Math.min(1, containerWidth / (fullImgW * zoom)));
  const viewHPct = Math.max(0.08, Math.min(1, containerHeight / (fullImgH * zoom)));

  if (collapsed) {
    return (
      <button
        onClick={() => setCollapsed(false)}
        className="absolute bottom-3 right-3 z-30 bg-[#070A14]/90 border border-slate-700 hover:border-cyan-500 text-slate-300 px-2.5 py-1 rounded text-[10px] font-mono flex items-center space-x-1.5 shadow-xl"
      >
        <Map className="w-3.5 h-3.5 text-cyan-400" />
        <span>Minimap</span>
      </button>
    );
  }

  return (
    <div className="absolute bottom-3 right-3 z-30 bg-[#070A14]/95 border border-slate-700/80 rounded-md p-1.5 shadow-2xl">
      <div className="flex items-center justify-between text-[9px] font-mono text-slate-400 mb-1 px-0.5">
        <span className="flex items-center space-x-1">
          <Map className="w-3 h-3 text-cyan-400" />
          <span>BIRD&apos;S-EYE</span>
        </span>
        <button onClick={() => setCollapsed(true)} className="hover:text-white" title="Minimize">
          <Minimize2 className="w-3 h-3" />
        </button>
      </div>
      <div
        className="relative bg-white rounded-sm overflow-hidden cursor-crosshair border border-slate-700"
        style={{ width: miniW, height: miniH }}
        onClick={(e) => {
          const rect = e.currentTarget.getBoundingClientRect();
          const rx = (e.clientX - rect.left) / miniW;
          const ry = (e.clientY - rect.top) / miniH;
          const targetX = rx * fullImgW + 48;
          const targetY = ry * fullImgH + 48;
          onJumpTo({
            x: containerWidth / 2 - targetX * zoom,
            y: containerHeight / 2 - targetY * zoom,
          });
        }}
      >
        <img src={sheetUrl} alt="Sheet Minimap" className="w-full h-full object-cover opacity-85 pointer-events-none" />
        <div
          className="absolute border-2 border-cyan-400 bg-cyan-400/15 pointer-events-none"
          style={{
            left: `${viewLeftPct * 100}%`,
            top: `${viewTopPct * 100}%`,
            width: `${viewWPct * 100}%`,
            height: `${viewHPct * 100}%`,
          }}
        />
      </div>
    </div>
  );
};
