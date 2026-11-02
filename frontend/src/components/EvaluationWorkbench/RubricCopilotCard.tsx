import React, { useState } from 'react';
import { AlertTriangle, Sparkles, BookOpen } from 'lucide-react';
import {
  Question,
  ExtractedSegment,
  HighlightTarget,
  BookletDetail,
  AssessmentSummary,
} from '../../types/evaluation';

interface RubricCopilotCardProps {
  booklet: BookletDetail;
  assessment: AssessmentSummary;
  questions: Question[];
  segments: ExtractedSegment[];
  onSelectHighlight: (target: HighlightTarget | null) => void;
  activeHighlight?: HighlightTarget | null;
}

export const RubricCopilotCard: React.FC<RubricCopilotCardProps> = ({
  booklet,
  assessment,
  questions,
  segments,
  onSelectHighlight,
  activeHighlight,
}) => {
  const [activeQuestionId, setActiveQuestionId] = useState<string>(
    questions[0]?.id || ''
  );

  const activeQuestion = questions.find((q) => q.id === activeQuestionId) || questions[0];

  // Find all segments and provisional judgments for the active question
  const questionSegments = segments.filter((s) => s.question_id === activeQuestion?.id);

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
            <span
              data-testid="badge-provisional-header"
              className="px-2 py-0.5 text-xs font-mono rounded-full bg-[#451A03] border border-dashed border-[#D97706] text-[#FBBF24]"
            >
              Provisional
            </span>
            <span className="text-xs font-mono text-[#94A3B8]">
              Roll: {booklet.roll_number_detected || 'Unknown'}
            </span>
          </div>
          <h2 className="text-sm font-semibold text-[#F8FAFC] mt-1 truncate">
            {assessment.title}
          </h2>
        </div>
        <div className="text-right">
          <div className="text-xs text-[#94A3B8]">Max Marks</div>
          <div className="text-sm font-mono font-bold text-[#38BDF8]">
            {assessment.total_marks} pts
          </div>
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
          return (
            <button
              key={q.id}
              type="button"
              role="tab"
              aria-selected={isSelected}
              data-testid={`tab-question-${q.question_number}`}
              onClick={() => {
                setActiveQuestionId(q.id);
                onSelectHighlight(null);
              }}
              className={`px-3 py-1.5 text-xs font-mono font-medium rounded transition-colors whitespace-nowrap ${
                isSelected
                  ? 'bg-[#2563EB] text-[#FFFFFF]'
                  : 'bg-[#1E293B] text-[#94A3B8] hover:text-[#F8FAFC]'
              }`}
            >
              Q{q.question_number} ({q.max_marks}m)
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
            // Locate any matching provisional judgment for this criterion across segments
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
              activeHighlight &&
              activeHighlight.criterion_id === criterion.id;

            const hasDiagram = matchedSegment?.diagram_detected || false;
            const requiresReview = matchedJudgment?.requires_manual_review || hasDiagram;

            return (
              <div
                key={criterion.id}
                data-testid={`criterion-card-${criterion.criterion_order}`}
                className={`p-3 rounded-lg border transition-all ${
                  isHighlighted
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

                  {/* AI Suggested Marks Badge */}
                  {matchedJudgment && (
                    <div className="text-right shrink-0">
                      <span
                        data-testid={`badge-provisional-${criterion.criterion_order}`}
                        className="inline-flex items-center px-2 py-0.5 rounded-full text-xs font-mono bg-[#451A03] border border-dashed border-[#D97706] text-[#FBBF24]"
                      >
                        <Sparkles size={11} className="mr-1 text-[#FBBF24]" />
                        {requiresReview
                          ? `Unassigned / ${criterion.marks}`
                          : `${matchedJudgment.suggested_marks} / ${criterion.marks}`}
                      </span>
                      <div className="text-[10px] font-mono text-[#94A3B8] mt-0.5">
                        {Number.isFinite(Number(matchedJudgment.confidence_score))
                          ? Math.round(Number(matchedJudgment.confidence_score) * 100)
                          : 0}% Conf
                      </div>
                    </div>
                  )}
                </div>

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
                      onClick={() => {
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
                    <strong className="text-[#64748B]">AI Rationale:</strong> {matchedJudgment.reasoning}
                  </p>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </aside>
  );
};
