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

                {/* Rendered answer handwriting emulation lines matching booklet segments */}
                <div className="flex-1 text-sm text-[#1E293B] font-serif leading-relaxed flex flex-col justify-between">
                  <div>
                    <div className="p-2.5 bg-sky-50/70 rounded border border-sky-200/70 text-xs text-sky-900 font-mono flex items-center justify-between mb-3">
                      <span>Scanned Document Preview • Page {currentPage}</span>
                      <span className="text-[10px] text-sky-700">OCR Engine: Preflight Passed (95% conf)</span>
                    </div>

                    {currentPage === 1 && (
                      <div className="space-y-3">
                        <div className="font-sans font-bold text-sm text-slate-800 border-b pb-1">
                          Q1. Explain Dijkstra algorithm with pseudo-code and analysis.
                        </div>
                        <p className="text-xs text-slate-700 italic">
                          Ans 1: Dijkstra's algorithm computes the single-source shortest path for a directed/undirected graph with non-negative edge weights.
                        </p>
                        <div className="p-3 bg-amber-50/60 rounded border border-amber-300/60 font-mono text-xs text-slate-900 leading-normal">
                          <p className="font-bold text-amber-900 mb-1">// Initialization Step:</p>
                          <p className="font-semibold text-sky-950">
                            Distance array initialized to infinity and source to 0.
                          </p>
                          <p className="text-slate-600 mt-1">for each v in V: dist[v] = ∞</p>
                          <p className="text-slate-600">dist[src] = 0</p>
                          <p className="text-slate-600">min_pq.insertAll(V, dist)</p>
                        </div>
                        <p className="text-xs text-slate-700">
                          We maintain a min-priority queue storing all unvisited vertices keyed by their shortest tentative distance from the source.
                        </p>
                      </div>
                    )}

                    {currentPage === 2 && (
                      <div className="space-y-3">
                        <div className="font-sans font-bold text-sm text-slate-800 border-b pb-1">
                          Q1. (Continued) — Priority Queue & Relaxation
                        </div>
                        <p className="text-xs text-slate-700 italic">
                          In each step, extract vertex with minimum distance and relax adjacent edges:
                        </p>
                        <div className="p-3 bg-amber-50/60 rounded border border-amber-300/60 font-mono text-xs text-slate-900 leading-normal">
                          <p className="font-bold text-amber-900 mb-1">// Relaxation Loop:</p>
                          <p className="font-semibold text-sky-950">
                            While priority queue is not empty, pop u and relax all neighbors (u, v).
                          </p>
                          <p className="text-slate-600 mt-1">while (!Q.isEmpty()):</p>
                          <p className="text-slate-600">&nbsp;&nbsp;u = Q.extractMin()</p>
                          <p className="text-slate-600">&nbsp;&nbsp;for each neighbor v of u:</p>
                          <p className="text-slate-600">&nbsp;&nbsp;&nbsp;&nbsp;if dist[v] &gt; dist[u] + weight(u, v):</p>
                          <p className="text-slate-600">&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;dist[v] = dist[u] + weight(u, v)</p>
                          <p className="text-slate-600">&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Q.decreaseKey(v, dist[v])</p>
                        </div>
                        <p className="text-xs text-slate-700">
                          Complexity: Binary heap provides O((V + E) log V) total running time.
                        </p>
                      </div>
                    )}

                    {currentPage === 3 && (
                      <div className="space-y-3">
                        <div className="font-sans font-bold text-sm text-slate-800 border-b pb-1">
                          Q2. Draw circuit diagram and calculate total impedance.
                        </div>
                        <div className="h-44 border-2 border-dashed border-sky-400 bg-sky-50/30 rounded flex flex-col items-center justify-center p-3 text-center">
                          <span className="font-mono text-xs font-bold text-sky-900 mb-2">
                            [Hand drawn RLC circuit schematic diagram]
                          </span>
                          <div className="font-mono text-xs text-slate-700 bg-white/80 p-2 rounded border border-slate-200">
                            +---[ AC Source ~ ]---/\/\/\(R)---UUUU(L)---| |(C)---+<br />
                            |&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;| <br />
                            +-------------------------- GND -------------------------+
                          </div>
                          <span className="text-[10px] text-slate-500 mt-1">Spatial Vector Diagram Detected (Confidence: 0.65)</span>
                        </div>
                        <p className="text-xs font-mono text-slate-800">
                          Total Impedance: Z = R + j(ωL - 1/ωC)<br />
                          Magnitude: |Z| = √( R² + (X_L - X_C)² )
                        </p>
                      </div>
                    )}

                    {currentPage >= 4 && (
                      <div className="space-y-3">
                        <div className="font-sans font-bold text-sm text-slate-800 border-b pb-1">
                          Calculations & Verification
                        </div>
                        <p className="text-xs text-slate-700">
                          Resonant frequency condition occurs when X_L = X_C:
                        </p>
                        <div className="p-2.5 bg-slate-100 rounded font-mono text-xs text-slate-800">
                          ω_0 = 1 / √(LC) &nbsp;=&gt;&nbsp; f_0 = 1 / (2π√(LC))
                        </div>
                        <p className="text-xs text-slate-600 mt-4">
                          All steps verified. End of student booklet.
                        </p>
                      </div>
                    )}
                  </div>

                  <div className="border-t border-slate-200 pt-2 flex justify-between items-center text-[11px] text-slate-500 font-mono">
                    <span>Student: Amit Patel (21CS042)</span>
                    <span>Triage: READY</span>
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
