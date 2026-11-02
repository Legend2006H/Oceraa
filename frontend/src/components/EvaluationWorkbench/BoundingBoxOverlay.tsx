import React from 'react';
import { BoundingBox } from '../../types/evaluation';

interface BoundingBoxOverlayProps {
  boundingBox: BoundingBox;
  evidenceText?: string;
  isActive?: boolean;
}

export const BoundingBoxOverlay: React.FC<BoundingBoxOverlayProps> = ({
  boundingBox,
  evidenceText,
  isActive = true,
}) => {
  if (!boundingBox) return null;

  // Defensive sanitization: ensure coordinates are finite numbers
  const rawX = Number.isFinite(Number(boundingBox.x)) ? Number(boundingBox.x) : 0;
  const rawY = Number.isFinite(Number(boundingBox.y)) ? Number(boundingBox.y) : 0;
  const rawW = Number.isFinite(Number(boundingBox.width)) ? Number(boundingBox.width) : 0;
  const rawH = Number.isFinite(Number(boundingBox.height)) ? Number(boundingBox.height) : 0;

  // Clamping normalized coordinates to [0, 1]
  const safeX = Math.max(0, Math.min(1, rawX));
  const safeY = Math.max(0, Math.min(1, rawY));
  const left = safeX * 100;
  const top = safeY * 100;
  const width = Math.max(0, Math.min(1 - safeX, Math.max(0, rawW))) * 100;
  const height = Math.max(0, Math.min(1 - safeY, Math.max(0, rawH))) * 100;

  return (
    <div
      role="region"
      aria-label="Evidence highlight box"
      data-testid="bounding-box-highlight"
      className={`absolute transition-all duration-75 pointer-events-none rounded-sm ${
        isActive ? 'ring-2 ring-[#38BDF8] ring-offset-1 ring-offset-transparent' : ''
      }`}
      style={{
        left: `${left}%`,
        top: `${top}%`,
        width: `${width}%`,
        height: `${height}%`,
        backgroundColor: 'rgba(56, 189, 248, 0.25)',
        border: '1px solid #38BDF8',
      }}
    >
      {evidenceText && (
        <div
          data-testid="evidence-text-tag"
          className="absolute -top-6 left-0 bg-[#0B0F19]/90 text-[#38BDF8] text-[10px] font-mono px-1.5 py-0.5 rounded border border-[#38BDF8]/40 truncate max-w-xs shadow-md"
        >
          AI Match: "{evidenceText}"
        </div>
      )}
    </div>
  );
};
