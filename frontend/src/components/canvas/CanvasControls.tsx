import React from 'react';
import { ZoomIn, ZoomOut, Maximize2, Move, Search, Compass } from 'lucide-react';
import { CanvasTool, useCanvasStore } from '../../store/useCanvasStore';

export const CanvasControls: React.FC = () => {
  const zoom = useCanvasStore((s) => s.zoom);
  const setZoom = useCanvasStore((s) => s.setZoom);
  const activeTool = useCanvasStore((s) => s.activeTool);
  const setActiveTool = useCanvasStore((s) => s.setActiveTool);

  const tools: Array<{ id: CanvasTool; label: string; icon: React.ReactNode }> = [
    { id: 'pan', label: 'Pan (Space)', icon: <Move className="w-3.5 h-3.5" /> },
    { id: 'loupe', label: 'Loupe 2.5x (L)', icon: <Search className="w-3.5 h-3.5" /> },
    { id: 'caliper', label: 'Caliper Ruler (R)', icon: <Compass className="w-3.5 h-3.5" /> },
  ];

  return (
    <div className="absolute top-4 left-4 z-10 flex items-center space-x-2 liquid-glass-elevated rounded-2xl p-1.5 shadow-2xl select-none">
      {/* Tool Selector */}
      <div className="flex items-center space-x-1 border-r border-white/[0.08] pr-2">
        {tools.map((t) => (
          <button
            key={t.id}
            onClick={() => setActiveTool(t.id)}
            className={`p-2 rounded-xl transition-all duration-180 text-xs flex items-center space-x-1.5 font-mono ${
              activeTool === t.id
                ? 'bg-cyan-500/20 text-cyan-200 border border-cyan-400/40 shadow-[0_2px_10px_rgba(0,210,238,0.2),inset_0_1px_0_0_rgba(255,255,255,0.25)] font-bold'
                : 'text-slate-400 hover:text-white hover:bg-white/[0.06] border border-transparent'
            }`}
            title={t.label}
          >
            {t.icon}
          </button>
        ))}
      </div>

      {/* Zoom Controls */}
      <div className="flex items-center space-x-1 pl-1">
        <button
          onClick={() => setZoom(zoom * 1.25)}
          className="p-1.5 text-slate-400 hover:text-white hover:bg-white/[0.08] rounded-xl transition-all"
          title="Zoom In"
        >
          <ZoomIn className="w-3.5 h-3.5" />
        </button>
        <span className="text-[11px] font-mono text-cyan-300 font-semibold w-12 text-center">
          {Math.round(zoom * 100)}%
        </span>
        <button
          onClick={() => setZoom(zoom / 1.25)}
          className="p-1.5 text-slate-400 hover:text-white hover:bg-white/[0.08] rounded-xl transition-all"
          title="Zoom Out"
        >
          <ZoomOut className="w-3.5 h-3.5" />
        </button>
        <button
          onClick={() => setZoom(1.0)}
          className="p-1.5 text-slate-400 hover:text-white hover:bg-white/[0.08] rounded-xl transition-all"
          title="Reset Zoom (100%)"
        >
          <Maximize2 className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
};
