import React, { useState, useEffect } from 'react';
import {
  FileText,
  Award,
  ChevronLeft,
  ChevronRight,
  ZoomIn,
  ZoomOut,
  RotateCcw,
  Maximize2,
  RefreshCw,
  AlertCircle,
  Eye,
  CheckCircle2,
} from 'lucide-react';
import { StudentMarksheetResponse } from '../../types/studentMarksheet';
import { CollapsibleQuestionCard } from './CollapsibleQuestionCard';

export interface StudentMarksheetViewerProps {
  assessmentId?: string;
  bookletId?: string;
  authToken?: string;
  initialData?: StudentMarksheetResponse;
}

export const StudentMarksheetViewer: React.FC<StudentMarksheetViewerProps> = ({
  assessmentId,
  bookletId,
  authToken,
  initialData,
}) => {
  const [data, setData] = useState<StudentMarksheetResponse | null>(initialData || null);
  const [loading, setLoading] = useState<boolean>(!initialData && Boolean(assessmentId || bookletId));
  const [error, setError] = useState<string | null>(null);

  // Active view on mobile: "questions" | "booklet"
  const [activeTab, setActiveTab] = useState<'questions' | 'booklet'>('questions');

  // Collapsible question card state: track expanded question numbers
  const [expandedCards, setExpandedCards] = useState<Record<number, boolean>>({});

  // Booklet viewport state
  const [currentPage, setCurrentPage] = useState<number>(1);
  const [scale, setScale] = useState<number>(1.0);

  // Initialize all question cards to expanded by default
  useEffect(() => {
    if (data?.questions) {
      const initialExpanded: Record<number, boolean> = {};
      data.questions.forEach((q) => {
        initialExpanded[q.question_number] = true;
      });
      setExpandedCards(initialExpanded);
    }
  }, [data]);

  const fetchMarksheet = async () => {
    if (!assessmentId && !bookletId) return;
    setLoading(true);
    setError(null);
    try {
      const endpoint = assessmentId
        ? `/api/v1/student/assessments/${assessmentId}/marksheet`
        : `/api/v1/student/booklets/${bookletId}/marksheet`;

      const headers: Record<string, string> = {
        'Content-Type': 'application/json',
      };
      if (authToken) {
        headers['Authorization'] = `Bearer ${authToken}`;
      }

      const response = await fetch(endpoint, { headers });
      if (!response.ok) {
        const errorData = await response.json().catch(() => null);
        let detailMsg = `Failed to fetch marksheet (HTTP ${response.status})`;
        if (typeof errorData?.detail === 'string') {
          detailMsg = errorData.detail;
        } else if (Array.isArray(errorData?.detail)) {
          detailMsg = errorData.detail.map((err: any) => err.msg || JSON.stringify(err)).join(', ');
        } else if (errorData?.detail) {
          detailMsg = JSON.stringify(errorData.detail);
        }
        throw new Error(detailMsg);
      }
      const responseData: StudentMarksheetResponse = await response.json();
      setData(responseData);
    } catch (err: any) {
      setError(err.message || 'An error occurred while loading marksheet.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!initialData && (assessmentId || bookletId)) {
      fetchMarksheet();
    }
  }, [assessmentId, bookletId, authToken]);

  const toggleCard = (qNum: number) => {
    setExpandedCards((prev) => ({
      ...prev,
      [qNum]: !prev[qNum],
    }));
  };

  const handleInquirySubmit = async (approvedMarkId: string, studentNote: string) => {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
    };
    if (authToken) {
      headers['Authorization'] = `Bearer ${authToken}`;
    }
    const res = await fetch('/api/v1/student/inquiries', {
      method: 'POST',
      headers,
      body: JSON.stringify({
        approved_mark_id: approvedMarkId,
        student_note: studentNote,
      }),
    });
    if (!res.ok) {
      const errData = await res.json().catch(() => null);
      throw new Error(errData?.detail || 'Failed to submit inquiry');
    }
    if (assessmentId || bookletId) {
      fetchMarksheet();
    }
  };

  const handleExpandAll = () => {
    if (!data?.questions) return;
    const allExpanded: Record<number, boolean> = {};
    data.questions.forEach((q) => {
      allExpanded[q.question_number] = true;
    });
    setExpandedCards(allExpanded);
  };

  const handleCollapseAll = () => {
    setExpandedCards({});
  };

  if (loading) {
    return (
      <div
        data-testid="marksheet-loading"
        className="min-h-screen bg-[#0B0F19] text-[#F8FAFC] flex flex-col items-center justify-center p-4"
      >
        <RefreshCw className="animate-spin text-[#38BDF8] mb-3" size={32} />
        <p className="text-sm text-[#94A3B8]">Loading your evaluated marksheet...</p>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div
        data-testid="marksheet-error"
        className="min-h-screen bg-[#0B0F19] text-[#F8FAFC] flex flex-col items-center justify-center p-6 text-center"
      >
        <div className="bg-[#450A0A] border border-[#DC2626] p-4 rounded-lg max-w-md w-full space-y-3">
          <div className="flex items-center justify-center gap-2 text-[#F87171]">
            <AlertCircle size={22} />
            <h3 className="font-semibold text-base">Marksheet Unavailable</h3>
          </div>
          <p className="text-xs sm:text-sm text-[#FCA5A5]">{error || 'No marksheet data available.'}</p>
          <button
            type="button"
            data-testid="btn-retry-fetch"
            onClick={fetchMarksheet}
            className="px-4 py-2 bg-[#DC2626] hover:bg-[#B91C1C] text-white text-xs font-medium rounded transition-colors inline-flex items-center gap-2"
          >
            <RefreshCw size={14} />
            <span>Retry</span>
          </button>
        </div>
      </div>
    );
  }

  const { assessment, student, booklet, questions } = data;
  const safePageCount = Math.max(1, booklet.page_count);

  return (
    <div
      data-testid="student-marksheet-viewer"
      className="min-h-screen bg-[#0B0F19] text-[#F8FAFC] flex flex-col font-sans"
    >
      {/* Top Navigation & Student Identity Bar */}
      <header
        data-testid="marksheet-header"
        className="bg-[#111827] border-b border-[#334155] px-4 py-3.5 sticky top-0 z-20 shadow-md"
      >
        <div className="max-w-4xl mx-auto flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
          {/* Assessment & Student Meta */}
          <div>
            <div className="flex items-center gap-2 text-xs font-mono text-[#38BDF8] mb-0.5">
              <span>{student.roll_number || 'Enrolled Student'}</span>
              <span>•</span>
              <span className="text-[#94A3B8]">{student.full_name}</span>
            </div>
            <h1
              data-testid="assessment-title"
              className="text-base sm:text-lg font-bold text-[#F8FAFC] truncate"
            >
              {assessment.title}
            </h1>
          </div>

          {/* Total Marks Banner */}
          <div
            data-testid="total-score-badge"
            className="flex items-center justify-between sm:justify-end gap-3 bg-[#0B0F19] border border-[#334155] rounded-lg p-2.5 sm:px-4 sm:py-2"
          >
            <div className="flex items-center gap-2">
              <Award size={20} className="text-[#34D399]" />
              <div>
                <span className="text-[10px] text-[#94A3B8] uppercase tracking-wider block">
                  Total Marks
                </span>
                <span
                  data-testid="total-score-fraction"
                  className="text-sm sm:text-base font-bold font-mono text-[#34D399]"
                >
                  {assessment.total_obtained_marks} / {assessment.total_marks}
                </span>
              </div>
            </div>

            <div className="flex items-center gap-2 pl-3 border-l border-[#334155]">
              <span
                data-testid="percentage-badge"
                className="px-2 py-0.5 rounded text-xs font-mono font-bold bg-[#064E3B] text-[#34D399] border border-[#059669]"
              >
                {assessment.percentage}%
              </span>
              <span className="text-[11px] text-[#94A3B8] hidden sm:inline">Approved</span>
            </div>
          </div>
        </div>

        {/* Mobile Tab Switcher (375px+) */}
        <div className="max-w-4xl mx-auto mt-3 flex items-center bg-[#0B0F19] p-1 rounded-lg border border-[#334155] sm:hidden">
          <button
            type="button"
            data-testid="tab-questions"
            onClick={() => setActiveTab('questions')}
            className={`flex-1 py-1.5 text-xs font-medium rounded transition-all text-center flex items-center justify-center gap-1.5 ${
              activeTab === 'questions'
                ? 'bg-[#2563EB] text-white shadow-sm'
                : 'text-[#94A3B8] hover:text-[#F8FAFC]'
            }`}
          >
            <CheckCircle2 size={14} />
            <span>Questions & Marks</span>
          </button>
          <button
            type="button"
            data-testid="tab-booklet"
            onClick={() => setActiveTab('booklet')}
            className={`flex-1 py-1.5 text-xs font-medium rounded transition-all text-center flex items-center justify-center gap-1.5 ${
              activeTab === 'booklet'
                ? 'bg-[#2563EB] text-white shadow-sm'
                : 'text-[#94A3B8] hover:text-[#F8FAFC]'
            }`}
          >
            <Eye size={14} />
            <span>Scanned Booklet</span>
          </button>
        </div>
      </header>

      {/* Main Content Area */}
      <main className="max-w-4xl mx-auto w-full p-4 flex-1">
        {/* QUESTIONS VIEW */}
        <div
          data-testid="questions-view-container"
          className={`${activeTab === 'questions' ? 'block' : 'hidden sm:block sm:mb-8'}`}
        >
          {/* Question List Header with Expand/Collapse All */}
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold text-[#F8FAFC] flex items-center gap-2">
              <FileText size={16} className="text-[#38BDF8]" />
              <span>Question-Wise Marks ({questions.length})</span>
            </h2>

            <div className="flex items-center gap-2 text-xs">
              <button
                type="button"
                data-testid="btn-expand-all"
                onClick={handleExpandAll}
                className="text-[#94A3B8] hover:text-[#38BDF8] transition-colors underline"
              >
                Expand All
              </button>
              <span className="text-[#475569]">•</span>
              <button
                type="button"
                data-testid="btn-collapse-all"
                onClick={handleCollapseAll}
                className="text-[#94A3B8] hover:text-[#38BDF8] transition-colors underline"
              >
                Collapse All
              </button>
            </div>
          </div>

          {/* Collapsible Question Cards */}
          <div className="space-y-3">
            {questions.map((q) => (
              <CollapsibleQuestionCard
                key={q.question_id}
                question={q}
                isExpanded={Boolean(expandedCards[q.question_number])}
                onToggle={() => toggleCard(q.question_number)}
                onSubmitInquiry={handleInquirySubmit}
                assessmentPublishedAt={assessment?.published_at || undefined}
              />
            ))}
          </div>
        </div>

        {/* SCANNED BOOKLET PDF VIEWPORT */}
        <div
          data-testid="booklet-view-container"
          className={`${activeTab === 'booklet' ? 'block' : 'hidden sm:block'} mt-4 sm:mt-6`}
        >
          <div className="bg-[#111827] border border-[#334155] rounded-lg overflow-hidden">
            {/* Viewport Toolbar */}
            <div
              data-testid="booklet-toolbar"
              className="px-4 py-2.5 bg-[#1E293B] border-b border-[#334155] flex flex-wrap items-center justify-between gap-2"
            >
              {/* Stepper */}
              <div className="flex items-center gap-2 text-xs font-mono text-[#F8FAFC]">
                <button
                  type="button"
                  data-testid="btn-prev-page"
                  onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                  disabled={currentPage <= 1}
                  className="p-1 rounded bg-[#0B0F19] hover:bg-[#334155] disabled:opacity-30 disabled:cursor-not-allowed text-[#94A3B8] hover:text-[#F8FAFC]"
                  aria-label="Previous Page"
                >
                  <ChevronLeft size={16} />
                </button>
                <span data-testid="page-indicator">
                  Page <strong className="text-[#38BDF8]">{currentPage}</strong> of {safePageCount}
                </span>
                <button
                  type="button"
                  data-testid="btn-next-page"
                  onClick={() => setCurrentPage((p) => Math.min(safePageCount, p + 1))}
                  disabled={currentPage >= safePageCount}
                  className="p-1 rounded bg-[#0B0F19] hover:bg-[#334155] disabled:opacity-30 disabled:cursor-not-allowed text-[#94A3B8] hover:text-[#F8FAFC]"
                  aria-label="Next Page"
                >
                  <ChevronRight size={16} />
                </button>
              </div>

              {/* Zoom Controls */}
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  data-testid="btn-zoom-out"
                  onClick={() => setScale((s) => Math.max(0.5, Math.round((s - 0.2) * 10) / 10))}
                  disabled={scale <= 0.5}
                  className="p-1.5 rounded bg-[#0B0F19] hover:bg-[#334155] disabled:opacity-30 text-[#94A3B8] hover:text-[#F8FAFC]"
                  title="Zoom Out"
                  aria-label="Zoom Out"
                >
                  <ZoomOut size={14} />
                </button>
                <span data-testid="zoom-indicator" className="text-xs font-mono text-[#94A3B8] min-w-[36px] text-center">
                  {Math.round(scale * 100)}%
                </span>
                <button
                  type="button"
                  data-testid="btn-zoom-in"
                  onClick={() => setScale((s) => Math.min(2.5, Math.round((s + 0.2) * 10) / 10))}
                  disabled={scale >= 2.5}
                  className="p-1.5 rounded bg-[#0B0F19] hover:bg-[#334155] disabled:opacity-30 text-[#94A3B8] hover:text-[#F8FAFC]"
                  title="Zoom In"
                  aria-label="Zoom In"
                >
                  <ZoomIn size={14} />
                </button>
                <button
                  type="button"
                  data-testid="btn-fit-width"
                  onClick={() => setScale(1.0)}
                  className="p-1.5 rounded bg-[#0B0F19] hover:bg-[#334155] text-[#94A3B8] hover:text-[#F8FAFC]"
                  title="Fit Width"
                  aria-label="Fit Width"
                >
                  <Maximize2 size={14} />
                </button>
                <button
                  type="button"
                  data-testid="btn-reset-zoom"
                  onClick={() => setScale(1.0)}
                  className="p-1.5 rounded bg-[#0B0F19] hover:bg-[#334155] text-[#94A3B8] hover:text-[#F8FAFC]"
                  title="Reset Zoom"
                  aria-label="Reset Zoom"
                >
                  <RotateCcw size={14} />
                </button>
              </div>
            </div>

            {/* Document Canvas Container */}
            <div
              data-testid="scanned-canvas-container"
              className="bg-[#0B0F19] p-4 flex items-center justify-center overflow-auto min-h-[380px]"
            >
              <div
                data-testid="scanned-paper-sheet"
                style={{
                  transform: `scale(${scale})`,
                  transformOrigin: 'top center',
                  transition: 'transform 75ms ease-out',
                }}
                className="w-full max-w-[480px] bg-[#FFFFFF] text-[#000000] rounded shadow-xl border border-[#475569]/30 p-5 font-serif min-h-[500px] flex flex-col justify-between"
              >
                <div>
                  <div className="border-b-2 border-[#1E293B] pb-2 mb-4 flex justify-between items-center text-xs text-[#334155] font-mono">
                    <span>EXAMINATION ANSWER BOOKLET</span>
                    <span>PAGE {currentPage} OF {safePageCount}</span>
                  </div>

                  <div className="p-2.5 mb-3 bg-amber-50 rounded border border-amber-200 text-xs text-amber-900 font-mono">
                    Scanned Document Evidence • Verified Evaluation
                  </div>

                  <div className="space-y-3 text-xs sm:text-sm text-[#1E293B] leading-relaxed">
                    <p className="font-semibold text-slate-800">
                      Answer Submission - Page {currentPage}
                    </p>
                    <p>
                      Evaluated answer sheet with digital stamps and verified instructor marks.
                    </p>
                    {data.booklet.presigned_pdf_url ? (
                      <div className="relative rounded overflow-hidden border border-slate-300 bg-slate-50 min-h-[220px]">
                        <iframe
                          data-testid="scanned-booklet-iframe"
                          title="Scanned Answer Booklet PDF"
                          src={`${data.booklet.presigned_pdf_url}#page=${currentPage}`}
                          className="w-full h-56 sm:h-64 border-0"
                        />
                        <div className="p-2 bg-slate-100 border-t border-slate-200 text-center">
                          <a
                            href={data.booklet.presigned_pdf_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            data-testid="scanned-pdf-link"
                            className="inline-flex items-center gap-1.5 text-xs text-[#2563EB] hover:underline font-sans font-medium"
                          >
                            Open Original Booklet PDF
                          </a>
                        </div>
                      </div>
                    ) : (
                      <div className="h-40 border-2 border-dashed border-slate-300 rounded flex items-center justify-center text-xs text-slate-400 font-mono">
                        [Scanned Answer Script Viewport]
                      </div>
                    )}
                  </div>
                </div>

                <div className="pt-3 border-t border-slate-200 text-[10px] text-slate-500 font-mono flex justify-between items-center">
                  <span>S3 Secure Pre-Signed Access</span>
                  <span>Expires in 15 mins</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
};
