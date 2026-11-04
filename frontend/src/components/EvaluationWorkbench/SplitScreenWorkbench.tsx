import React, { useState, useEffect } from 'react';
import { PdfViewport } from './PdfViewport';
import { RubricCopilotCard } from './RubricCopilotCard';
import {
  BookletEvaluationData,
  HighlightTarget,
  ApprovedMark,
} from '../../types/evaluation';
import { mockEvaluationData } from '../../data/mockBookletData';
import { Loader2, AlertCircle } from 'lucide-react';

interface SplitScreenWorkbenchProps {
  initialData?: BookletEvaluationData;
  assessmentId?: string;
  bookletId?: string;
  apiBaseUrl?: string;
  authToken?: string;
  onNavigateBooklet?: (direction: 'next' | 'prev') => void;
  onOverrideMark?: (questionId: string, score: number, criterionId?: string) => Promise<void> | void;
  onApproveBooklet?: () => Promise<void> | void;
}

export const SplitScreenWorkbench: React.FC<SplitScreenWorkbenchProps> = ({
  initialData,
  assessmentId: _assessmentId,
  bookletId,
  apiBaseUrl = '/api/v1',
  authToken,
  onNavigateBooklet,
  onOverrideMark,
  onApproveBooklet,
}) => {
  const [data, setData] = useState<BookletEvaluationData | null>(initialData || null);
  const [isLoading, setIsLoading] = useState<boolean>(!initialData && Boolean(bookletId));
  const [error, setError] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState<number>(1);
  const [activeHighlight, setActiveHighlight] = useState<HighlightTarget | null>(null);

  // Ergonomic evaluation state
  const [approvedMarks, setApprovedMarks] = useState<ApprovedMark[]>(
    initialData?.approved_marks || []
  );
  const [criterionScores, setCriterionScores] = useState<Record<string, number>>({});
  const [approvedCriterionIds, setApprovedCriterionIds] = useState<Set<string>>(new Set());
  const [isBookletApproved, setIsBookletApproved] = useState<boolean>(false);
  const [activeCriterionId, setActiveCriterionId] = useState<string | null>(
    initialData?.questions?.[0]?.rubric_criteria?.[0]?.id || null
  );
  const [activeQuestionId, setActiveQuestionId] = useState<string>(
    initialData?.questions?.[0]?.id || ''
  );

  // Initialize state from loaded or passed data
  useEffect(() => {
    if (data) {
      if (data.approved_marks && data.approved_marks.length > 0) {
        setApprovedMarks(data.approved_marks);
        const isAllApp =
          data.questions.length > 0 &&
          data.questions.every((q) =>
            data.approved_marks?.some((m) => m.question_id === q.id)
          );
        setIsBookletApproved(isAllApp);

        const initialCritScores: Record<string, number> = {};
        for (const appMark of data.approved_marks) {
          const q = data.questions.find((quest) => quest.id === appMark.question_id);
          if (q && q.rubric_criteria.length === 1) {
            initialCritScores[q.rubric_criteria[0].id] = Number(appMark.final_score);
          }
        }
        if (Object.keys(initialCritScores).length > 0) {
          setCriterionScores((prev) => ({ ...initialCritScores, ...prev }));
        }
      }
      if (data.questions.length > 0) {
        if (!activeQuestionId) {
          setActiveQuestionId(data.questions[0].id);
        }
        if (!activeCriterionId && data.questions[0].rubric_criteria.length > 0) {
          setActiveCriterionId(data.questions[0].rubric_criteria[0].id);
        }
      }
    }
  }, [data]);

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
          if (json.approved_marks) {
            setApprovedMarks(json.approved_marks);
          }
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

  const getProvisionalScore = (criterionId: string): number => {
    if (!data) return 0;
    for (const seg of data.segments) {
      const pj = seg.provisional_judgments?.find((j) => j.criterion_id === criterionId);
      if (pj && pj.suggested_marks !== undefined) {
        return Number(pj.suggested_marks);
      }
    }
    return 0;
  };

  const handleScoreOverride = (
    criterionId: string,
    questionId: string,
    newScore: number
  ) => {
    const updatedScores = { ...criterionScores, [criterionId]: newScore };
    setCriterionScores(updatedScores);
    setApprovedCriterionIds((prev) => new Set([...prev, criterionId]));

    const question = data?.questions.find((q) => q.id === questionId);
    let questionScore = newScore;
    if (question && question.rubric_criteria.length > 1) {
      let sum = 0;
      for (const c of question.rubric_criteria) {
        if (c.id === criterionId) {
          sum += newScore;
        } else {
          sum += updatedScores[c.id] ?? getProvisionalScore(c.id);
        }
      }
      questionScore = Math.min(sum, Number(question.max_marks));
    }

    const existingMarkIndex = approvedMarks.findIndex(
      (m) => m.question_id === questionId
    );
    const updatedMark: ApprovedMark = {
      id:
        existingMarkIndex >= 0
          ? approvedMarks[existingMarkIndex].id
          : `app-${Date.now()}`,
      booklet_id: data?.booklet.id || '',
      question_id: questionId,
      evaluator_id: 'teacher',
      final_score: questionScore,
      approved_at: new Date().toISOString(),
    };

    const newApprovedMarks =
      existingMarkIndex >= 0
        ? approvedMarks.map((m, idx) =>
            idx === existingMarkIndex ? updatedMark : m
          )
        : [...approvedMarks, updatedMark];

    setApprovedMarks(newApprovedMarks);

    onOverrideMark?.(questionId, questionScore, criterionId);

    const bId = bookletId || data?.booklet.id;
    if (bId) {
      const headers: Record<string, string> = {
        'Content-Type': 'application/json',
      };
      if (authToken) headers['Authorization'] = `Bearer ${authToken}`;
      fetch(`${apiBaseUrl}/booklets/${bId}/marks`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          question_id: questionId,
          score: questionScore,
          criterion_id: criterionId,
          change_reason: 'Single-key score override',
        }),
      })
        .then(async (res) => {
          if (!res.ok) {
            const errData = await res.json().catch(() => ({}));
            setError(errData.detail || 'Failed to persist mark override');
          }
        })
        .catch((err) => {
          setError(err?.message || 'Network error while persisting mark override');
        });
    }
  };

  const handleSelectQuestion = (qId: string) => {
    setActiveQuestionId(qId);
    const targetQ = data?.questions.find((q) => q.id === qId);
    if (targetQ && targetQ.rubric_criteria.length > 0) {
      setActiveCriterionId(targetQ.rubric_criteria[0].id);
    } else {
      setActiveCriterionId(null);
    }
  };

  const handleApproveBooklet = () => {
    if (!data) return;

    // Check if spatial verification or manual review is required
    const hasUnresolved = data.segments.some(
      (s) =>
        (s.diagram_detected ||
          s.provisional_judgments?.some((j) => j.requires_manual_review)) &&
        !approvedMarks.some((m) => m.question_id === s.question_id)
    );

    let forceApproval = false;
    if (hasUnresolved) {
      const confirmed = window.confirm(
        'Spatial verification required: Unresolved diagram or manual review detected. Confirm sign-off?'
      );
      if (!confirmed) return;
      forceApproval = true;
    }

    const allCritIds = new Set<string>();
    const newApprovedMarks: ApprovedMark[] = [];

    for (const q of data.questions) {
      let qScore = 0;
      for (const c of q.rubric_criteria) {
        allCritIds.add(c.id);
        qScore += criterionScores[c.id] ?? getProvisionalScore(c.id);
      }
      qScore = Math.round(Math.min(qScore, Number(q.max_marks)) * 100) / 100;

      const existing = approvedMarks.find((m) => m.question_id === q.id);
      newApprovedMarks.push({
        id: existing?.id || `app-${q.id}-${Date.now()}`,
        booklet_id: data.booklet.id,
        question_id: q.id,
        evaluator_id: 'teacher',
        final_score: existing ? existing.final_score : qScore,
        approved_at: new Date().toISOString(),
      });
    }

    setApprovedCriterionIds(allCritIds);
    setApprovedMarks(newApprovedMarks);
    setIsBookletApproved(true);

    onApproveBooklet?.();

    const bId = bookletId || data.booklet.id;
    if (bId) {
      const headers: Record<string, string> = {
        'Content-Type': 'application/json',
      };
      if (authToken) headers['Authorization'] = `Bearer ${authToken}`;
      fetch(`${apiBaseUrl}/booklets/${bId}/approve`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          change_reason: 'Single-key teacher booklet confirmation',
          force: forceApproval,
        }),
      })
        .then(async (res) => {
          if (!res.ok) {
            const errData = await res.json().catch(() => ({}));
            setError(errData.detail || 'Failed to approve booklet');
          }
        })
        .catch((err) => {
          setError(err?.message || 'Network error while approving booklet');
        });
    }
  };

  // Global Ergonomic Keyboard Shortcuts
  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      const isInput =
        target &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.isContentEditable);

      if (isInput) {
        if (event.key === 'Escape') {
          target.blur();
        }
        return;
      }

      // Ignore if modifier keys are active to protect browser shortcuts
      if (event.ctrlKey || event.metaKey || event.altKey) {
        return;
      }

      if (!data) return;

      // ArrowRight (→) / ArrowLeft (←) booklet navigation
      if (event.key === 'ArrowRight') {
        event.preventDefault();
        onNavigateBooklet?.('next');
        return;
      }
      if (event.key === 'ArrowLeft') {
        event.preventDefault();
        onNavigateBooklet?.('prev');
        return;
      }

      // Escape key clears active evidence highlight
      if (event.key === 'Escape') {
        setActiveHighlight(null);
        return;
      }

      // Spacebar approves booklet
      if (event.key === ' ' || event.code === 'Space') {
        event.preventDefault();
        handleApproveBooklet();
        return;
      }

      // Collect all criteria across questions in order
      const allCriteria = data.questions.flatMap((q) =>
        q.rubric_criteria.map((c) => ({
          ...c,
          questionId: q.id,
        }))
      );
      if (allCriteria.length === 0) return;

      // Tab / Shift+Tab cycles active rubric criteria
      if (event.key === 'Tab') {
        event.preventDefault();
        const currentIndex = allCriteria.findIndex((c) => c.id === activeCriterionId);
        let nextIndex = 0;
        if (event.shiftKey) {
          nextIndex = currentIndex <= 0 ? allCriteria.length - 1 : currentIndex - 1;
        } else {
          nextIndex = currentIndex >= allCriteria.length - 1 ? 0 : currentIndex + 1;
        }
        const nextCriterion = allCriteria[nextIndex];
        setActiveCriterionId(nextCriterion.id);
        setActiveQuestionId(nextCriterion.questionId);

        // Highlight evidence if available
        const seg = data.segments.find(
          (s) =>
            s.question_id === nextCriterion.questionId &&
            s.provisional_judgments?.some((j) => j.criterion_id === nextCriterion.id)
        );
        if (seg?.bounding_box) {
          const pj = seg.provisional_judgments.find((j) => j.criterion_id === nextCriterion.id);
          setActiveHighlight({
            page_number: seg.page_number,
            bounding_box: seg.bounding_box,
            evidence_text: pj?.evidence_text,
            criterion_id: nextCriterion.id,
            segment_id: seg.id,
          });
          if (seg.page_number !== currentPage) {
            setCurrentPage(seg.page_number);
          }
        } else {
          setActiveHighlight(null);
        }
        return;
      }

      // Locate active criterion
      const currentCrit =
        allCriteria.find((c) => c.id === activeCriterionId) || allCriteria[0];
      if (!currentCrit) return;

      // 0–9 directly sets numeric mark on active criterion
      if (/^[0-9]$/.test(event.key)) {
        event.preventDefault();
        const score = parseFloat(event.key);
        const clampedScore = Math.min(score, Number(currentCrit.marks));
        handleScoreOverride(currentCrit.id, currentCrit.questionId, clampedScore);
        return;
      }

      // + / = increments by 0.5
      if (event.key === '+' || event.key === '=') {
        event.preventDefault();
        const current = criterionScores[currentCrit.id] ?? getProvisionalScore(currentCrit.id);
        const next = Math.round(Math.min(Number(currentCrit.marks), current + 0.5) * 100) / 100;
        handleScoreOverride(currentCrit.id, currentCrit.questionId, next);
        return;
      }

      // - / _ decrements by 0.5
      if (event.key === '-' || event.key === '_') {
        event.preventDefault();
        const current = criterionScores[currentCrit.id] ?? getProvisionalScore(currentCrit.id);
        const next = Math.round(Math.max(0, current - 0.5) * 100) / 100;
        handleScoreOverride(currentCrit.id, currentCrit.questionId, next);
        return;
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [
    data,
    activeCriterionId,
    criterionScores,
    currentPage,
    onNavigateBooklet,
    approvedMarks,
  ]);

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
        <p className="text-sm text-[#94A3B8] max-w-md mt-1 mb-4">
          {error || 'No booklet data available.'}
        </p>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="px-4 py-2 bg-[#2563EB] text-white text-xs font-mono rounded hover:bg-[#1D4ED8] transition-colors"
          >
            Retry Connection
          </button>
          <button
            type="button"
            onClick={() => {
              setError(null);
              setData(mockEvaluationData);
            }}
            className="px-4 py-2 bg-[#1E293B] text-[#38BDF8] border border-[#38BDF8]/40 text-xs font-mono rounded hover:bg-[#334155] transition-colors"
          >
            Load Sample Booklet
          </button>
        </div>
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
          pageImages={(data.booklet as any).page_images}
          studentName={data.booklet.student_name || undefined}
          rollNumber={data.booklet.roll_number_detected || undefined}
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
          activeCriterionId={activeCriterionId}
          onSelectCriterion={setActiveCriterionId}
          activeQuestionId={activeQuestionId}
          onSelectQuestion={handleSelectQuestion}
          approvedMarks={approvedMarks}
          criterionScores={criterionScores}
          approvedCriterionIds={approvedCriterionIds}
          onScoreChange={handleScoreOverride}
          onApproveBooklet={handleApproveBooklet}
          isBookletApproved={isBookletApproved}
        />
      </div>
    </main>
  );
};
