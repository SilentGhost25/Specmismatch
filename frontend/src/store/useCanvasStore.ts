import { create } from 'zustand';
import { subscribeWithSelector } from 'zustand/middleware';
import { BBox } from '../types/blueprint';

export type CanvasTool = 'pan' | 'loupe' | 'caliper' | 'select';

interface CanvasState {
  zoom: number;
  pan: { x: number; y: number };
  activeTool: CanvasTool;
  hoveredBox: BBox | null;
  activeBBox: BBox | null;
  caliperPoints: Array<{ x: number; y: number }>;

  setZoom: (zoom: number) => void;
  setPan: (pan: { x: number; y: number }) => void;
  setActiveTool: (tool: CanvasTool) => void;
  setHoveredBox: (box: BBox | null) => void;
  focusBBox: (
    bbox: BBox,
    containerWidth?: number,
    containerHeight?: number,
    sheetWidthPt?: number,
    sheetHeightPt?: number
  ) => void;
  addCaliperPoint: (pt: { x: number; y: number }) => void;
  clearCaliper: () => void;
}

export const useCanvasStore = create<CanvasState>()(
  subscribeWithSelector((set) => ({
    zoom: 1.0,
    pan: { x: 0, y: 0 },
    activeTool: 'pan',
    hoveredBox: null,
    activeBBox: null,
    caliperPoints: [],

    setZoom: (zoom) => set({ zoom: Math.min(Math.max(zoom, 0.2), 8.0) }),
    setPan: (pan) => set({ pan }),
    setActiveTool: (activeTool) => set({ activeTool, caliperPoints: [] }),
    setHoveredBox: (hoveredBox) => set({ hoveredBox }),
    focusBBox: (
      bbox: BBox,
      containerWidth?: number,
      containerHeight?: number,
      sheetWidthPt: number = 841.89,
      sheetHeightPt: number = 595.28
    ) => {
      const W = containerWidth && containerWidth > 100 ? containerWidth : 900;
      const H = containerHeight && containerHeight > 100 ? containerHeight : 600;
      const Z = 1.35;
      const cx_pt = (bbox.x1 + bbox.x2) / 2;
      const cy_pt = (bbox.y1 + bbox.y2) / 2;
      const imgW = 1200;
      const imgH = 1200 * (sheetHeightPt / Math.max(sheetWidthPt, 1));
      const sheetX = (cx_pt / Math.max(sheetWidthPt, 1)) * imgW + 48;
      const sheetY = (cy_pt / Math.max(sheetHeightPt, 1)) * imgH + 48;
      const panX = W / 2 - sheetX * Z;
      const panY = H / 2 - sheetY * Z;
      set({
        activeBBox: bbox,
        zoom: Z,
        pan: { x: panX, y: panY },
      });
    },
    addCaliperPoint: (pt) =>
      set((state) => ({
        caliperPoints: state.caliperPoints.length >= 2 ? [pt] : [...state.caliperPoints, pt],
      })),
    clearCaliper: () => set({ caliperPoints: [] }),
  }))
);
