import React from 'react';

interface BezierConnectorProps {
  start: { x: number; y: number };
  end: { x: number; y: number };
}

export const BezierConnector: React.FC<BezierConnectorProps> = ({ start, end }) => {
  const dx = end.x - start.x;
  const cp1x = start.x + dx * 0.5;
  const cp1y = start.y;
  const cp2x = start.x + dx * 0.5;
  const cp2y = end.y;

  const pathD = `M ${start.x} ${start.y} C ${cp1x} ${cp1y}, ${cp2x} ${cp2y}, ${end.x} ${end.y}`;

  return (
    <svg className="absolute inset-0 w-full h-full pointer-events-none z-20">
      <defs>
        <linearGradient id="cyanGlow" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#00D2EE" stopOpacity="0.8" />
          <stop offset="100%" stopColor="#EF4444" stopOpacity="0.9" />
        </linearGradient>
      </defs>

      {/* Animated Glowing Bézier Spline */}
      <path
        d={pathD}
        fill="none"
        stroke="url(#cyanGlow)"
        strokeWidth="2.5"
        strokeDasharray="6 3"
        className="animate-pulse"
      />
      <circle cx={start.x} cy={start.y} r="4" fill="#00D2EE" />
      <circle cx={end.x} cy={end.y} r="4" fill="#EF4444" />
    </svg>
  );
};
