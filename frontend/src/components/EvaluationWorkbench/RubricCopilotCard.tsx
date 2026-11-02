import React, { useState, useEffect } from 'react';
import { AlertTriangle, Sparkles, BookOpen, Check } from 'lucide-react';
import {
  Question,
  ExtractedSegment,
  HighlightTarget,
  BookletDetail,
  AssessmentSummary,
  ApprovedMark,
} from '../../types/evaluation';

interface RubricCopilotCardProps {
  booklet: BookletDetail;
  assessment: AssessmentSummary;
  questions: Question[];
  segments: ExtractedSegment[];
  onSelectHighlight: (target: HighlightTarget | null) => void;
  activeHighlight?: HighlightTarget | null;
  activeCriterionId?: string | null;
  onSelectCriterion?: (criterionId: string) => void;
  activeQuestionId?: string;
  onSelectQuestion?: (questionId: string) => void;
  approvedMarks?: ApprovedMark[];
  criterionScores?: Record<string, number>;
  approvedCriterionIds?: Set<string>;
  onScoreChange?: (criterionId: string, questionId: string, score: number) => void;
  onApproveBooklet?: () => void;
  isBookletApproved?: boolean;
}

export const RubricCopilotCard: React.FC<RubricCopilotCardProps> = ({
  booklet,
  assessment,
  questions,
  segments,
  onSelectHighlight,
  activeHighlight,
  activeCriterionId: controlledActiveCriterionId,
  onSelectCriterion,
  activeQuestionId: controlledActiveQuestionId,
  onSelectQuestion,
  approvedMarks = [],
  criterionScores = {},
  approvedCriterionIds = new Set<string>(),
  onScoreChange,
  onApproveBooklet,
  isBookletApproved = false,
}) => {
  const [internalActiveQuestionId, setInternalActiveQuestionId] = useState<string>(
    questions[0]?.id || ''
  );
  const [inputErrors, setInputErrors] = useState<Record<string, string>>({});
  const [draftScores, setDraftScores] = useState<Record<string, string>>({});

  const activeQuestionId = controlledActiveQuestionId || internalActiveQuestionId;
  const activeQuestion = questions.find((q) => q.id === activeQuestionId) || questions[0];

  useEffect(() => {
    setInputErrors({});
    setDraftScores({});
  }, [activeQuestionId]);

  const handleQuestionChange = (qId: string) => {
    setInputErrors({});
    setDraftScores({});
    if (onSelectQuestion) {
      onSelectQuestion(qId);
    } else {
      setInternalActiveQuestionId(qId);
    }
    onSelectHighlight(null);
  };

  // Find all segments for the active question
  const questionSegments = segments.filter((s) => s.question_id === activeQuestion?.id);

  const getProvisionalScore = (criterionId: string): number => {
    for (const seg of segments) {
      const pj = seg.provisional_judgments?.find((j) => j.criterion_id === criterionId);
      if (pj && pj.suggested_marks !== undefined) {
        return Number(pj.suggested_marks);
      }
    }
    return 0;
  };

  // Deterministic total score calculation
  const calculateTotalAwarded = (): number => {
    let total = 0;
    for (const q of questions) {
      const appMark = approvedMarks.find((m) => m.question_id === q.id);
      if (appMark && appMark.final_score !== undefined && appMark.final_score !== null) {
        total += Number(appMark.final_score);
      } else {
        let qTotal = 0;
        for (const c of q.rubric_criteria) {
          if (criterionScores[c.id] !== undefined) {
            qTotal += criterionScores[c.id];
          } else {
            qTotal += getProvisionalScore(c.id);
          }
        }
        total += Math.min(qTotal, Number(q.max_marks));
      }
    }
    return Math.round(total * 100) / 100;
  };

  const totalAwarded = calculateTotalAwarded();
  const allApproved =
    isBookletApproved ||
    (questions.length > 0 &&
      questions.every((q) => approvedMarks.some((m) => m.question_id === q.id)));

  return (
    <aside
      role="form"
      aria-label="Evaluation Rubric Scoring"
      data-testid="rubric-copilot-card"
      className="flex flex-col h-full bg-[#111827] text-[#F8FAFC] border-l border-[#334155] overflow-hidden"
    >
      {/* Sticky Header / Booklet Summary */}
      <div
        data-testid="copilot-header"
        className="p-4 border-b border-[#334155] bg-[#111827] flex items-center justify-between"
      >
        <div>
          <div className="flex items-center space-x-2">
            {allApproved ? (
              <span
                data-testid="badge-approved-header"
                className="px-2 py-0.5 text-xs font-mono rounded-full bg-[#064E3B] border border-solid border-[#059669] text-[#34D399]"
              >
                Approved
              </span>
            ) : (
              <span
                data-testid="badge-provisional-header"
                className="px-2 py-0.5 text-xs font-mono rounded-full bg-[#451A03] border border-dashed border-[#D97706] text-[#FBBF24]"
              >
                Provisional
              </span>
            )}
            <span className="text-xs font-mono text-[#94A3B8]">
              Roll: {booklet.roll_number_detected || 'Unknown'}
            </span>
          </div>
          <h2 className="text-sm font-semibold text-[#F8FAFC] mt-1 truncate">
            {assessment.title}
          </h2>
        </div>

        <div className="flex items-center space-x-4">
          {/* Real-time Deterministic Arithmetic Summary */}
          <div data-testid="total-score-summary" className="text-right">
            <div className="text-xs text-[#94A3B8]">Total Awarded</div>
            <div
              data-testid="total-awarded-score"
              className="text-sm font-mono font-bold text-[#34D399]"
            >
              {totalAwarded} / {assessment.total_marks} pts
            </div>
          </div>

          {/* Approve Booklet Action Button */}
          {onApproveBooklet && (
            <button
              type="button"
              data-testid="btn-approve-booklet"
              onClick={onApproveBooklet}
              className="px-3 py-1.5 text-xs font-mono font-semibold rounded bg-[#064E3B] border border-[#059669] text-[#34D399] hover:bg-[#059669] hover:text-white transition-colors flex items-center space-x-1.5"
            >
              <Check size={13} />
              <span>Approve Booklet</span>
              <kbd className="text-[10px] bg-[#0B0F19] px-1 py-0.5 rounded border border-[#059669] text-[#34D399]">
                Space
              </kbd>
            </button>
          )}
        </div>
      </div>

      {/* Question Selector Tabs */}
      <nav
        data-testid="question-tabs"
        role="tablist"
        aria-label="Questions"
        className="flex items-center space-x-1 p-2 bg-[#0B0F19] border-b border-[#334155] overflow-x-auto"
      >
        {questions.map((q) => {
          const isSelected = q.id === activeQuestion?.id;
          const isQApproved = approvedMarks.some((m) => m.question_id === q.id) || isBookletApproved;
          return (
            <button
              key={q.id}
              type="button"
              role="tab"
              aria-selected={isSelected}
              data-testid={`tab-question-${q.question_number}`}
              onClick={() => handleQuestionChange(q.id)}
              className={`px-3 py-1.5 text-xs font-mono font-medium rounded transition-colors whitespace-nowrap flex items-center space-x-1 ${
                isSelected
                  ? 'bg-[#2563EB] text-[#FFFFFF]'
                  : 'bg-[#1E293B] text-[#94A3B8] hover:text-[#F8FAFC]'
              }`}
            >
              <span>
                Q{q.question_number} ({q.max_marks}m)
              </span>
              {isQApproved && (
                <span className="w-1.5 h-1.5 rounded-full bg-[#34D399]" title="Question Approved" />
              )}
            </button>
          );
        })}
      </nav>

      {/* Question Content & Criteria List */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {activeQuestion && (
          <div className="bg-[#1E293B]/40 p-3 rounded border border-[#334155] space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-mono font-semibold text-[#38BDF8]">
                Question {activeQuestion.question_number}
              </span>
              <div className="flex items-center space-x-2 text-[11px] font-mono text-[#94A3B8]">
                <span className="bg-[#1E293B] px-1.5 py-0.5 rounded border border-[#334155]">
                  {activeQuestion.co_tag}
                </span>
                <span className="bg-[#1E293B] px-1.5 py-0.5 rounded border border-[#334155]">
                  {activeQuestion.blooms_level}
                </span>
              </div>
            </div>
            {activeQuestion.text_prompt && (
              <p className="text-xs text-[#94A3B8] leading-relaxed">
                {activeQuestion.text_prompt}
              </p>
            )}
          </div>
        )}

        {/* Rubric Criteria Accordion / List */}
        <div className="space-y-3">
          <h3 className="text-xs font-mono uppercase tracking-wider text-[#94A3B8]">
            Rubric Criteria & AI Judgments
          </h3>

          {activeQuestion?.rubric_criteria?.map((criterion) => {
            let matchedJudgment: any = null;
            let matchedSegment: ExtractedSegment | null = null;

            for (const seg of questionSegments) {
              const pj = seg.provisional_judgments?.find(
                (j) => j.criterion_id === criterion.id
              );
              if (pj) {
                matchedJudgment = pj;
                matchedSegment = seg;
                break;
              }
            }

            const isHighlighted =
              activeHighlight && activeHighlight.criterion_id === criterion.id;

            const isActiveCriterion = controlledActiveCriterionId === criterion.id;

            const hasDiagram = matchedSegment?.diagram_detected || false;
            const requiresReview = matchedJudgment?.requires_manual_review || hasDiagram;

            const approvedMark = approvedMarks.find((m) => m.question_id === activeQuestion.id);

            // Score resolution
            const currentScore =
              criterionScores[criterion.id] !== undefined
                ? criterionScores[criterion.id]
                : activeQuestion.rubric_criteria.length === 1 && approvedMark !== undefined
                ? Number(approvedMark.final_score)
                : matchedJudgment?.suggested_marks !== undefined
                ? Number(matchedJudgment.suggested_marks)
                : 0;

            // Approval state
            const isCriterionApproved =
              approvedCriterionIds.has(criterion.id) ||
              isBookletApproved ||
              (activeQuestion.rubric_criteria.length === 1 &&
                approvedMarks.some((m) => m.question_id === activeQuestion.id));

            return (
              <div
                key={criterion.id}
                data-testid={`criterion-card-${criterion.criterion_order}`}
                onClick={() => onSelectCriterion?.(criterion.id)}
                className={`p-3 rounded-lg border transition-all cursor-pointer ${
                  isActiveCriterion
                    ? 'ring-2 ring-[#2563EB] border-[#2563EB] bg-[#1E293B]/90 shadow-md'
                    : isHighlighted
                    ? 'border-[#38BDF8] bg-[#1E293B]/80 shadow-lg ring-1 ring-[#38BDF8]/50'
                    : 'border-[#334155] bg-[#111827] hover:border-[#475569]'
                }`}
              >
                {/* Criterion Header */}
                <div className="flex items-start justify-between gap-2">
                  <div className="space-y-1">
                    <div className="flex items-center space-x-2">
                      <span className="text-xs font-mono font-bold text-[#F8FAFC]">
                        Criterion {criterion.criterion_order}
                      </span>
                      <span className="text-xs font-mono text-[#94A3B8]">
                        Max: {criterion.marks} pts
                      </span>
                    </div>
                    <p className="text-xs text-[#F8FAFC]">
                      {criterion.description}
                    </p>
                  </div>

                  {/* Badge: Solid Emerald Approved or Amber Dashed Provisional */}
                  <div className="text-right shrink-0">
                    {isCriterionApproved ? (
                      <span
                        data-testid={`badge-approved-${criterion.criterion_order}`}
                        data-badge="approved"
                        className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-mono bg-[#064E3B] border border-solid border-[#059669] text-[#34D399]"
                      >
                        <Check size={11} className="mr-1 text-[#34D399]" />
                        Approved: {currentScore} / {criterion.marks}
                      </span>
                    ) : (
                      matchedJudgment && (
                        <span
                          data-testid={`badge-provisional-${criterion.criterion_order}`}
                          data-badge="provisional"
                          className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-mono bg-[#451A03] border border-dashed border-[#D97706] text-[#FBBF24]"
                        >
                          <Sparkles size={11} className="mr-1 text-[#FBBF24]" />
                          {requiresReview
                            ? `Unassigned / ${criterion.marks}`
                            : `Provisional: ${currentScore} / ${criterion.marks}`}
                        </span>
                      )
                    )}
                    {matchedJudgment && (
                      <div className="text-[10px] font-mono text-[#94A3B8] mt-0.5">
                        {Number.isFinite(Number(matchedJudgment.confidence_score))
                          ? Math.round(Number(matchedJudgment.confidence_score) * 100)
                          : 0}
                        % Conf
                      </div>
                    )}
                  </div>
                </div>

                {/* Direct Score Override Stepper */}
                <div
                  data-testid={`score-stepper-${criterion.criterion_order}`}
                  className="flex items-center space-x-2 mt-2.5 pt-2 border-t border-[#334155]/60"
                  onClick={(e) => e.stopPropagation()}
                >
                  <button
                    type="button"
                    data-testid={`btn-decrement-${criterion.criterion_order}`}
                    onClick={() => {
                      const next = Math.round(Math.max(0, currentScore - 0.5) * 100) / 100;
                      setInputErrors((prev) => {
                        const copy = { ...prev };
                        delete copy[criterion.id];
                        return copy;
                      });
                      setDraftScores((prev) => {
                        const copy = { ...prev };
                        delete copy[criterion.id];
                        return copy;
                      });
                      onScoreChange?.(criterion.id, activeQuestion.id, next);
                    }}
                    className="px-2 py-0.5 text-xs font-mono rounded bg-[#1E293B] border border-[#334155] text-[#94A3B8] hover:text-[#F8FAFC] hover:border-[#475569] transition-colors"
                  >
                    -0.5
                  </button>
                  <input
                    type="number"
                    step="0.5"
                    min="0"
                    max={Number(criterion.marks)}
                    value={draftScores[criterion.id] !== undefined ? draftScores[criterion.id] : currentScore}
                    data-testid={`input-criterion-score-${criterion.criterion_order}`}
                    onBlur={() => {
                      setDraftScores((prev) => {
                        const copy = { ...prev };
                        delete copy[criterion.id];
                        return copy;
                      });
                    }}
                    onChange={(e) => {
                      const text = e.target.value;
                      setDraftScores((prev) => ({ ...prev, [criterion.id]: text }));
                      if (text === '') {
                        setInputErrors((prev) => ({
                          ...prev,
                          [criterion.id]: 'Score is required',
                        }));
                        return;
                      }
                      const val = parseFloat(text);
                      if (!isNaN(val)) {
                        const rounded = Math.round(val * 100) / 100;
                        if (rounded < 0 || rounded > Number(criterion.marks)) {
                          setInputErrors((prev) => ({
                            ...prev,
                            [criterion.id]: `Score must be between 0 and ${criterion.marks}`,
                          }));
                        } else {
                          setInputErrors((prev) => {
                            const copy = { ...prev };
                            delete copy[criterion.id];
                            return copy;
                          });
                          onScoreChange?.(criterion.id, activeQuestion.id, rounded);
                        }
                      }
                    }}
                    className={`w-16 px-2 py-0.5 text-xs font-mono text-center rounded bg-[#0B0F19] text-[#F8FAFC] border ${
                      inputErrors[criterion.id]
                        ? 'border-[#DC2626] ring-1 ring-[#DC2626]'
                        : 'border-[#334155] focus:border-[#2563EB] focus:ring-1 focus:ring-[#2563EB]'
                    }`}
                  />
                  <button
                    type="button"
                    data-testid={`btn-increment-${criterion.criterion_order}`}
                    onClick={() => {
                      const next =
                        Math.round(Math.min(Number(criterion.marks), currentScore + 0.5) * 100) / 100;
                      setInputErrors((prev) => {
                        const copy = { ...prev };
                        delete copy[criterion.id];
                        return copy;
                      });
                      setDraftScores((prev) => {
                        const copy = { ...prev };
                        delete copy[criterion.id];
                        return copy;
                      });
                      onScoreChange?.(criterion.id, activeQuestion.id, next);
                    }}
                    className="px-2 py-0.5 text-xs font-mono rounded bg-[#1E293B] border border-[#334155] text-[#94A3B8] hover:text-[#F8FAFC] hover:border-[#475569] transition-colors"
                  >
                    +0.5
                  </button>
                  <span className="text-[11px] font-mono text-[#94A3B8]">
                    / {criterion.marks} pts
                  </span>
                </div>
                {inputErrors[criterion.id] && (
                  <div
                    data-testid={`input-error-${criterion.criterion_order}`}
                    className="text-[10px] text-[#F87171] font-mono mt-1"
                  >
                    {inputErrors[criterion.id]}
                  </div>
                )}

                {/* Spatial / Diagram Uncertainty Caution Badge */}
                {requiresReview && (
                  <div
                    data-testid="diagram-uncertainty-pill"
                    className="mt-2.5 flex items-center space-x-1.5 px-2.5 py-1 rounded bg-[#450A0A] border border-[#DC2626] text-[#F87171] text-xs font-mono"
                  >
                    <AlertTriangle size={13} className="shrink-0 text-[#F87171]" />
                    <span>[Spatial Verification Required] - Diagram Detected</span>
                  </div>
                )}

                {/* AI Evidence Quote snippet (Click to Highlight) */}
                {matchedJudgment?.evidence_text && (
                  <div className="mt-3 pt-2.5 border-t border-[#334155]/60">
                    <button
                      type="button"
                      data-testid={`btn-highlight-evidence-${criterion.criterion_order}`}
                      onClick={(e) => {
                        e.stopPropagation();
                        if (matchedSegment?.bounding_box) {
                          onSelectHighlight({
                            page_number: matchedSegment.page_number,
                            bounding_box: matchedSegment.bounding_box,
                            evidence_text: matchedJudgment.evidence_text,
                            criterion_id: criterion.id,
                            segment_id: matchedSegment.id,
                          });
                        } else {
                          onSelectHighlight(null);
                        }
                      }}
                      className="w-full text-left p-2 rounded bg-[#1E293B] border-l-2 border-[#2563EB] hover:bg-[#1E293B]/80 hover:border-[#38BDF8] transition-all group"
                      title="Click to jump and highlight matching evidence on scanned PDF"
                    >
                      <div className="flex items-center justify-between text-[11px] font-mono text-[#94A3B8] mb-1">
                        <span className="flex items-center text-[#38BDF8]">
                          <BookOpen size={12} className="mr-1" />
                          Evidence Match (Page {matchedSegment?.page_number || 1})
                        </span>
                        <span className="text-[10px] text-[#94A3B8] group-hover:text-[#F8FAFC]">
                          Click to highlight →
                        </span>
                      </div>
                      <p className="text-xs text-[#F8FAFC] italic line-clamp-2">
                        "{matchedJudgment.evidence_text}"
                      </p>
                    </button>
                    {!matchedSegment?.bounding_box && (
                      <div
                        data-testid="no-bounding-box-note"
                        className="mt-1 text-[11px] font-mono text-[#94A3B8] italic"
                      >
                        Note: Spatial coordinates unavailable for this evidence quote
                      </div>
                    )}
                  </div>
                )}

                {/* AI Reasoning notes */}
                {matchedJudgment?.reasoning && (
                  <p className="mt-2 text-[11px] text-[#94A3B8] leading-tight">
                    <strong className="text-[#64748B]">AI Rationale:</strong>{' '}
                    {matchedJudgment.reasoning}
                  </p>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* Shortcut Ergonomics Footer Bar */}
      <div
        data-testid="shortcut-hints"
        className="p-2.5 bg-[#0B0F19] border-t border-[#334155] text-[11px] font-mono text-[#94A3B8] flex items-center justify-between overflow-x-auto"
      >
        <span>
          <kbd className="bg-[#1E293B] px-1 py-0.5 rounded text-[#F8FAFC] border border-[#334155]">
            Space
          </kbd>{' '}
          Approve
        </span>
        <span>
          <kbd className="bg-[#1E293B] px-1 py-0.5 rounded text-[#F8FAFC] border border-[#334155]">
            Tab
          </kbd>{' '}
          Cycle Criteria
        </span>
        <span>
          <kbd className="bg-[#1E293B] px-1 py-0.5 rounded text-[#F8FAFC] border border-[#334155]">
            0–9
          </kbd>{' '}
          Set Mark
        </span>
        <span>
          <kbd className="bg-[#1E293B] px-1 py-0.5 rounded text-[#F8FAFC] border border-[#334155]">
            +/-
          </kbd>{' '}
          Step 0.5
        </span>
        <span>
          <kbd className="bg-[#1E293B] px-1 py-0.5 rounded text-[#F8FAFC] border border-[#334155]">
            ← / →
          </kbd>{' '}
          Booklet
        </span>
      </div>
    </aside>
  );
};
