import React from 'react';

interface InteractiveLoupeProps {
  x: number;
  y: number;
  sheetLocalX?: number;
  sheetLocalY?: number;
  sheetWidthPt?: number;
  sheetHeightPt?: number;
  imageUrl: string;
}

export const InteractiveLoupe: React.FC<InteractiveLoupeProps> = ({
  x,
  y,
  sheetLocalX = 0,
  sheetLocalY = 0,
  sheetWidthPt = 841.89,
  sheetHeightPt = 595.28,
  imageUrl,
}) => {
  const LOUPE_SIZE = 200;
  const ZOOM_FACTOR = 2.5;
  const BASE_IMAGE_WIDTH = 1200;
  const BASE_IMAGE_HEIGHT = (1200 * sheetHeightPt) / Math.max(sheetWidthPt, 1);

  // Clamp target coordinates so the loupe never wanders into empty black space
  const clampedX = Math.max(0, Math.min(BASE_IMAGE_WIDTH, sheetLocalX));
  const clampedY = Math.max(0, Math.min(BASE_IMAGE_HEIGHT, sheetLocalY));

  // Compute image offset inside the circular clipping loupe
  const imgLeft = LOUPE_SIZE / 2 - clampedX * ZOOM_FACTOR;
  const imgTop = LOUPE_SIZE / 2 - clampedY * ZOOM_FACTOR;

  return (
    <div
      style={{
        position: 'absolute',
        left: x - LOUPE_SIZE / 2,
        top: y - LOUPE_SIZE / 2,
        width: LOUPE_SIZE,
        height: LOUPE_SIZE,
        pointerEvents: 'none',
      }}
      className="rounded-full border-2 border-cyan-400 shadow-2xl overflow-hidden z-30 bg-[#070A14] ring-4 ring-cyan-500/30"
    >
      {/* Magnified Image */}
      <img
        src={imageUrl}
        alt="Magnified Blueprint"
        style={{
          position: 'absolute',
          left: `${imgLeft}px`,
          top: `${imgTop}px`,
          width: `${BASE_IMAGE_WIDTH * ZOOM_FACTOR}px`,
          maxWidth: 'none',
          pointerEvents: 'none',
        }}
        className="block select-none"
      />

      {/* Reticle / Crosshair */}
      <div className="absolute inset-0 flex items-center justify-center pointer-events-none opacity-40">
        <div className="w-full h-px bg-cyan-400" />
        <div className="h-full w-px bg-cyan-400 absolute" />
      </div>

      {/* Loupe Reticle Ring */}
      <div className="absolute inset-4 rounded-full border border-cyan-400/30 pointer-events-none" />

      {/* Loupe Badge & Coordinates Readout */}
      <div className="absolute bottom-2 left-1/2 -translate-x-1/2 flex items-center space-x-1 text-[9px] font-mono text-cyan-300 bg-[#070A14]/95 px-2 py-0.5 rounded border border-cyan-500/50 shadow-md whitespace-nowrap">
        <span className="font-bold text-white">2.5x</span>
        <span className="text-slate-500">|</span>
        <span>{Math.round(clampedX * (841.89 / 1200))}pt, {Math.round(clampedY * (595.28 / 848.5))}pt</span>
      </div>
    </div>
  );
};
