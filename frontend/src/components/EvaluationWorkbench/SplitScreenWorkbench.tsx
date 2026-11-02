import React, { useState, useEffect } from 'react';
import { PdfViewport } from './PdfViewport';
import { RubricCopilotCard } from './RubricCopilotCard';
import { BookletEvaluationData, HighlightTarget } from '../../types/evaluation';
import { Loader2, AlertCircle } from 'lucide-react';

interface SplitScreenWorkbenchProps {
  initialData?: BookletEvaluationData;
  assessmentId?: string;
  bookletId?: string;
  apiBaseUrl?: string;
  authToken?: string;
}

export const SplitScreenWorkbench: React.FC<SplitScreenWorkbenchProps> = ({
  initialData,
  assessmentId: _assessmentId,
  bookletId,
  apiBaseUrl = '/api/v1',
  authToken,
}) => {
  const [data, setData] = useState<BookletEvaluationData | null>(initialData || null);
  const [isLoading, setIsLoading] = useState<boolean>(!initialData && Boolean(bookletId));
  const [error, setError] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState<number>(1);
  const [activeHighlight, setActiveHighlight] = useState<HighlightTarget | null>(null);

  // Fetch evaluation data if not passed in as initialData
  useEffect(() => {
    if (initialData) {
      setData(initialData);
      return;
    }

    if (!bookletId) return;

    let isMounted = true;
    const controller = new AbortController();
    setIsLoading(true);
    setError(null);

    const headers: Record<string, string> = {};
    if (authToken) {
      headers['Authorization'] = `Bearer ${authToken}`;
    }

    fetch(`${apiBaseUrl}/booklets/${bookletId}/evaluation`, {
      headers,
      signal: controller.signal,
    })
      .then(async (res) => {
        if (!res.ok) {
          const errData = await res.json().catch(() => ({}));
          throw new Error(errData.detail || `Failed to load booklet (${res.status})`);
        }
        return res.json();
      })
      .then((json: BookletEvaluationData) => {
        if (isMounted) {
          setData(json);
          setIsLoading(false);
        }
      })
      .catch((err) => {
        if (err.name === 'AbortError') return;
        if (isMounted) {
          setError(err.message || 'An error occurred loading evaluation data.');
          setIsLoading(false);
        }
      });

    return () => {
      isMounted = false;
      controller.abort();
    };
  }, [bookletId, initialData, apiBaseUrl, authToken]);

  if (isLoading) {
    return (
      <div
        data-testid="workbench-loading"
        className="flex items-center justify-center w-full h-screen bg-[#0B0F19] text-[#94A3B8]"
      >
        <Loader2 className="animate-spin mr-2 text-[#38BDF8]" size={24} />
        <span className="font-mono text-sm">Loading Evaluation Workbench...</span>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div
        data-testid="workbench-error"
        className="flex flex-col items-center justify-center w-full h-screen bg-[#0B0F19] text-[#F8FAFC] p-6 text-center"
      >
        <AlertCircle size={36} className="text-[#DC2626] mb-3" />
        <h2 className="text-lg font-semibold">Unable to load evaluation session</h2>
        <p className="text-sm text-[#94A3B8] max-w-md mt-1 mb-4">{error || 'No booklet data available.'}</p>
        <button
          type="button"
          onClick={() => window.location.reload()}
          className="px-4 py-2 bg-[#2563EB] text-white text-xs font-mono rounded hover:bg-[#1D4ED8] transition-colors"
        >
          Retry Connection
        </button>
      </div>
    );
  }

  return (
    <main
      data-testid="split-screen-workbench"
      className="flex w-full h-screen bg-[#0B0F19] overflow-hidden"
    >
      {/* Left Pane: 55% Scanned PDF Viewport */}
      <div
        data-testid="pdf-pane-55"
        className="w-[55%] h-full shrink-0 flex flex-col overflow-hidden"
        style={{ width: '55%' }}
      >
        <PdfViewport
          pdfUrl={data.booklet.presigned_pdf_url}
          pageCount={data.booklet.page_count}
          currentPage={currentPage}
          onPageChange={setCurrentPage}
          activeHighlight={activeHighlight}
        />
      </div>

      {/* Right Pane: 45% Interactive Rubric Copilot Card */}
      <div
        data-testid="rubric-pane-45"
        className="w-[45%] h-full shrink-0 flex flex-col overflow-hidden"
        style={{ width: '45%' }}
      >
        <RubricCopilotCard
          booklet={data.booklet}
          assessment={data.assessment}
          questions={data.questions}
          segments={data.segments}
          onSelectHighlight={setActiveHighlight}
          activeHighlight={activeHighlight}
        />
      </div>
    </main>
  );
};
