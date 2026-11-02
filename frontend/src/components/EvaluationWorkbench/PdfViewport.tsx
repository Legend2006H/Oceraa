import React, { useState, useRef, useEffect, useCallback } from 'react';
import { ZoomIn, ZoomOut, RotateCcw, ChevronLeft, ChevronRight, Maximize2 } from 'lucide-react';
import { BoundingBoxOverlay } from './BoundingBoxOverlay';
import { HighlightTarget } from '../../types/evaluation';

interface PdfViewportProps {
  pdfUrl?: string;
  pageCount: number;
  currentPage: number;
  onPageChange: (page: number) => void;
  activeHighlight?: HighlightTarget | null;
  pageImages?: Record<number, string>; // Optional scanned page image crops
}

export const PdfViewport: React.FC<PdfViewportProps> = ({
  pdfUrl,
  pageCount,
  currentPage,
  onPageChange,
  activeHighlight,
  pageImages = {},
}) => {
  const [scale, setScale] = useState<number>(1.0);
  const [translate, setTranslate] = useState<{ x: number; y: number }>({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState<boolean>(false);
  const dragStartRef = useRef<{ x: number; y: number }>({ x: 0, y: 0 });
  const viewportRef = useRef<HTMLDivElement>(null);

  const safePageCount = Math.max(1, pageCount);

  // Auto-switch page when highlight changes to a different page
  useEffect(() => {
    if (activeHighlight && Number.isFinite(activeHighlight.page_number)) {
      const targetPage = Math.max(1, Math.min(safePageCount, activeHighlight.page_number));
      if (targetPage !== currentPage) {
        onPageChange(targetPage);
      }
    }
  }, [activeHighlight, currentPage, onPageChange, safePageCount]);

  const handleZoomIn = useCallback(() => {
    setScale((prev) => Math.min(3.0, Math.round((prev + 0.2) * 10) / 10));
  }, []);

  const handleZoomOut = useCallback(() => {
    setScale((prev) => Math.max(0.5, Math.round((prev - 0.2) * 10) / 10));
  }, []);

  const handleResetZoom = useCallback(() => {
    setScale(1.0);
    setTranslate({ x: 0, y: 0 });
  }, []);

  const handleFitToWidth = useCallback(() => {
    setScale(1.25);
    setTranslate({ x: 0, y: 0 });
  }, []);

  // Mouse drag pan handlers for sub-100ms hardware pan
  const handleMouseDown = (e: React.MouseEvent) => {
    // Left mouse button click
    if (e.button !== 0) return;
    setIsDragging(true);
    dragStartRef.current = {
      x: e.clientX - translate.x,
      y: e.clientY - translate.y,
    };
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isDragging) return;
    setTranslate({
      x: e.clientX - dragStartRef.current.x,
      y: e.clientY - dragStartRef.current.y,
    });
  };

  const handleMouseUp = () => {
    setIsDragging(false);
  };

  const handleTouchStart = (e: React.TouchEvent) => {
    if (e.touches.length === 1) {
      setIsDragging(true);
      dragStartRef.current = {
        x: e.touches[0].clientX - translate.x,
        y: e.touches[0].clientY - translate.y,
      };
    }
  };

  const handleTouchMove = (e: React.TouchEvent) => {
    if (!isDragging || e.touches.length !== 1) return;
    setTranslate({
      x: e.touches[0].clientX - dragStartRef.current.x,
      y: e.touches[0].clientY - dragStartRef.current.y,
    });
  };

  const handleWheel = (e: React.WheelEvent) => {
    if (e.ctrlKey || e.metaKey) {
      e.preventDefault();
      const delta = e.deltaY > 0 ? -0.1 : 0.1;
      setScale((prev) => Math.min(3.0, Math.max(0.5, Math.round((prev + delta) * 10) / 10)));
    }
  };

  const handlePrevPage = () => {
    if (currentPage > 1) {
      onPageChange(currentPage - 1);
    }
  };

  const handleNextPage = () => {
    if (currentPage < pageCount) {
      onPageChange(currentPage + 1);
    }
  };

  // Check if current page has active highlight
  const showHighlight = activeHighlight && activeHighlight.page_number === currentPage;

  return (
    <section
      role="region"
      aria-label="Student Answer Sheet Viewport"
      data-testid="pdf-viewport"
      className="flex flex-col h-full bg-[#0B0F19] border-r border-[#334155] select-none overflow-hidden relative"
      onMouseUp={handleMouseUp}
      onMouseLeave={handleMouseUp}
    >
      {/* Viewport Control Bar */}
      <div
        data-testid="viewport-toolbar"
        className="h-12 bg-[#111827] border-b border-[#334155] px-4 flex items-center justify-between z-10"
      >
        {/* Page Stepper */}
        <div className="flex items-center space-x-2 text-xs font-mono text-[#F8FAFC]">
          <button
            type="button"
            data-testid="btn-prev-page"
            onClick={handlePrevPage}
            disabled={currentPage <= 1}
            className="p-1 rounded hover:bg-[#1E293B] disabled:opacity-30 disabled:cursor-not-allowed text-[#94A3B8] hover:text-[#F8FAFC]"
            aria-label="Previous page"
          >
            <ChevronLeft size={16} />
          </button>
          <span data-testid="page-indicator">
            Page <strong className="text-[#38BDF8]">{currentPage}</strong> of {safePageCount}
          </span>
          <button
            type="button"
            data-testid="btn-next-page"
            onClick={handleNextPage}
            disabled={currentPage >= safePageCount}
            className="p-1 rounded hover:bg-[#1E293B] disabled:opacity-30 disabled:cursor-not-allowed text-[#94A3B8] hover:text-[#F8FAFC]"
            aria-label="Next page"
          >
            <ChevronRight size={16} />
          </button>
        </div>

        {/* Zoom Controls */}
        <div className="flex items-center space-x-1.5">
          <button
            type="button"
            data-testid="btn-zoom-out"
            onClick={handleZoomOut}
            disabled={scale <= 0.5}
            className="p-1.5 rounded hover:bg-[#1E293B] disabled:opacity-30 text-[#94A3B8] hover:text-[#F8FAFC] transition-colors"
            title="Zoom Out (-)"
            aria-label="Zoom Out"
          >
            <ZoomOut size={16} />
          </button>
          <span
            data-testid="zoom-level-indicator"
            className="text-xs font-mono text-[#94A3B8] min-w-[48px] text-center"
          >
            {Math.round(scale * 100)}%
          </span>
          <button
            type="button"
            data-testid="btn-zoom-in"
            onClick={handleZoomIn}
            disabled={scale >= 3.0}
            className="p-1.5 rounded hover:bg-[#1E293B] disabled:opacity-30 text-[#94A3B8] hover:text-[#F8FAFC] transition-colors"
            title="Zoom In (+)"
            aria-label="Zoom In"
          >
            <ZoomIn size={16} />
          </button>
          <div className="h-4 w-[1px] bg-[#334155] mx-1" />
          <button
            type="button"
            data-testid="btn-fit-width"
            onClick={handleFitToWidth}
            className="p-1.5 rounded hover:bg-[#1E293B] text-[#94A3B8] hover:text-[#F8FAFC] transition-colors"
            title="Fit to Width"
            aria-label="Fit to Width"
          >
            <Maximize2 size={16} />
          </button>
          <button
            type="button"
            data-testid="btn-reset-zoom"
            onClick={handleResetZoom}
            className="p-1.5 rounded hover:bg-[#1E293B] text-[#94A3B8] hover:text-[#F8FAFC] transition-colors"
            title="Reset Zoom"
            aria-label="Reset Zoom"
          >
            <RotateCcw size={16} />
          </button>
        </div>
      </div>

      {/* Canvas Viewport Area */}
      <div
        ref={viewportRef}
        data-testid="canvas-container"
        className={`flex-1 relative overflow-hidden flex items-center justify-center p-4 bg-[#0B0F19] ${
          isDragging ? 'cursor-grabbing' : 'cursor-grab'
        }`}
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onTouchStart={handleTouchStart}
        onTouchMove={handleTouchMove}
        onTouchEnd={handleMouseUp}
        onWheel={handleWheel}
      >
        <div
          data-testid="transform-layer"
          className="relative transition-transform duration-75 ease-out shadow-2xl"
          style={{
            transform: `translate3d(${translate.x}px, ${translate.y}px, 0px) scale(${scale})`,
            transformOrigin: 'center center',
            willChange: 'transform',
          }}
        >
          {/* Simulated or rendered scanned page sheet */}
          <div
            data-testid="scanned-page-sheet"
            className="w-[560px] h-[780px] bg-[#FFFFFF] text-[#000000] relative rounded shadow-xl border border-[#475569]/30 overflow-hidden"
          >
            {pageImages[currentPage] ? (
              <img
                src={pageImages[currentPage]}
                alt={`Scanned booklet page ${currentPage}`}
                className="w-full h-full object-contain pointer-events-none select-none"
              />
            ) : pdfUrl ? (
              <div
                data-testid="pdf-sheet-container"
                className="w-full h-full relative bg-[#F8FAFC] flex flex-col p-6"
              >
                {/* Header of scanned paper */}
                <div className="border-b-2 border-[#1E293B] pb-3 mb-4 flex justify-between items-center text-xs text-[#334155] font-mono">
                  <span>EXAMINATION ANSWER BOOKLET</span>
                  <span>PAGE {currentPage} OF {pageCount}</span>
                </div>

                {/* Rendered answer handwriting emulation lines */}
                <div className="space-y-4 flex-1 text-sm text-[#1E293B] font-serif leading-relaxed">
                  <div className="p-3 bg-amber-50/50 rounded border border-amber-200/50 text-xs text-amber-900 font-mono">
                    Scanned Document Preview • Page {currentPage}
                  </div>
                  <p className="indent-4">
                    Balance factor is defined as the height of the left subtree minus the height of the right subtree:
                    <span className="font-mono bg-slate-100 px-1 ml-1">BF = height(left) - height(right)</span>.
                  </p>
                  <p>
                    For an AVL tree to maintain balance, the balance factor for every node must be strictly within the set {'{-1, 0, +1}'}.
                  </p>
                  <div className="h-32 border-2 border-dashed border-slate-300 rounded flex items-center justify-center text-xs text-slate-400">
                    [Diagram / Formula Region]
                  </div>
                </div>
              </div>
            ) : (
              <div className="w-full h-full flex items-center justify-center text-slate-400">
                Loading scanned booklet...
              </div>
            )}

            {/* Bounding box synchronized highlight */}
            {showHighlight && (
              <BoundingBoxOverlay
                boundingBox={activeHighlight.bounding_box}
                evidenceText={activeHighlight.evidence_text}
                isActive={true}
              />
            )}
          </div>
        </div>
      </div>
    </section>
  );
};
