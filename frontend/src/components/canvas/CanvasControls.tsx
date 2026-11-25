import React from 'react';
import { ZoomIn, ZoomOut, Maximize2, Move, Search, Compass, MousePointer } from 'lucide-react';
import { CanvasTool, useCanvasStore } from '../../store/useCanvasStore';

export const CanvasControls: React.FC = () => {
  const zoom = useCanvasStore((s) => s.zoom);
  const setZoom = useCanvasStore((s) => s.setZoom);
  const activeTool = useCanvasStore((s) => s.activeTool);
  const setActiveTool = useCanvasStore((s) => s.setActiveTool);

  const tools: Array<{ id: CanvasTool; label: string; icon: React.ReactNode }> = [
    { id: 'pan', label: 'Pan (Space)', icon: <Move className="w-4 h-4" /> },
    { id: 'loupe', label: 'Loupe 2.5x (L)', icon: <Search className="w-4 h-4" /> },
    { id: 'caliper', label: 'Caliper Ruler (R)', icon: <Compass className="w-4 h-4" /> },
  ];

  return (
    <div className="absolute top-4 left-4 z-10 flex items-center space-x-2 bg-[#070A14]/90 backdrop-blur border border-slate-800 rounded p-1 shadow-2xl">
      {/* Tool Selector */}
      <div className="flex items-center space-x-1 border-r border-slate-800 pr-1.5">
        {tools.map((t) => (
          <button
            key={t.id}
            onClick={() => setActiveTool(t.id)}
            className={`p-1.5 rounded transition-all text-xs flex items-center space-x-1.5 font-mono ${
              activeTool === t.id
                ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40 shadow-sm shadow-cyan-950'
                : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/80 border border-transparent'
            }`}
            title={t.label}
          >
            {t.icon}
          </button>
        ))}
      </div>

      {/* Zoom Controls */}
      <div className="flex items-center space-x-1 pl-0.5">
        <button
          onClick={() => setZoom(zoom * 1.25)}
          className="p-1.5 text-slate-400 hover:text-slate-200 hover:bg-slate-800 rounded"
          title="Zoom In"
        >
          <ZoomIn className="w-4 h-4" />
        </button>
        <span className="text-[11px] font-mono text-slate-300 w-12 text-center">
          {Math.round(zoom * 100)}%
        </span>
        <button
          onClick={() => setZoom(zoom / 1.25)}
          className="p-1.5 text-slate-400 hover:text-slate-200 hover:bg-slate-800 rounded"
          title="Zoom Out"
        >
          <ZoomOut className="w-4 h-4" />
        </button>
        <button
          onClick={() => setZoom(1.0)}
          className="p-1.5 text-slate-400 hover:text-slate-200 hover:bg-slate-800 rounded"
          title="Reset Zoom (100%)"
        >
          <Maximize2 className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};
