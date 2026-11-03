import React from 'react';
import { ChevronDown, ChevronUp, CheckCircle, MessageSquare } from 'lucide-react';
import { StudentQuestionMark } from '../../types/studentMarksheet';

interface CollapsibleQuestionCardProps {
  question: StudentQuestionMark;
  isExpanded: boolean;
  onToggle: () => void;
}

export const CollapsibleQuestionCard: React.FC<CollapsibleQuestionCardProps> = ({
  question,
  isExpanded,
  onToggle,
}) => {
  const mark = question.approved_mark;
  const scoreFraction = `${mark ? mark.final_score : 0} / ${question.max_marks}`;
  const cardId = `question-card-${question.question_number}`;
  const contentId = `question-content-${question.question_number}`;

  return (
    <div
      data-testid={cardId}
      className="bg-[#111827] border border-[#334155] rounded-lg overflow-hidden transition-colors hover:border-[#475569]"
    >
      {/* Card Header (Clickable toggle button) */}
      <button
        type="button"
        data-testid={`btn-toggle-q${question.question_number}`}
        onClick={onToggle}
        aria-expanded={isExpanded}
        aria-controls={contentId}
        className="w-full px-4 py-3.5 flex items-center justify-between text-left focus:outline-none focus:ring-2 focus:ring-[#2563EB] focus:ring-inset"
      >
        <div className="flex flex-col sm:flex-row sm:items-center gap-1 sm:gap-3">
          <div className="flex items-center gap-2">
            <span className="font-semibold text-sm sm:text-base text-[#F8FAFC]">
              Question {question.question_number}
            </span>
            <span className="px-2 py-0.5 text-xs font-mono rounded bg-[#1E293B] text-[#94A3B8] border border-[#334155]">
              {question.co_tag}
            </span>
            <span className="px-2 py-0.5 text-xs font-mono rounded bg-[#1E293B] text-[#94A3B8] border border-[#334155]">
              {question.blooms_level}
            </span>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {/* Score fraction with Approved or Pending badge */}
          {mark ? (
            <div className="flex items-center gap-1.5 bg-[#064E3B] border border-[#059669] text-[#34D399] px-2.5 py-1 rounded text-xs sm:text-sm font-mono font-medium">
              <CheckCircle size={14} className="text-[#34D399] shrink-0" />
              <span data-testid={`score-fraction-q${question.question_number}`}>
                {scoreFraction}
              </span>
              <span className="hidden sm:inline text-xs opacity-80">(Approved)</span>
            </div>
          ) : (
            <div className="flex items-center gap-1.5 bg-[#1E293B] border border-[#334155] text-[#94A3B8] px-2.5 py-1 rounded text-xs sm:text-sm font-mono font-medium">
              <span data-testid={`score-fraction-q${question.question_number}`}>
                {scoreFraction}
              </span>
              <span className="hidden sm:inline text-xs text-amber-400">(Pending)</span>
            </div>
          )}

          <div className="text-[#94A3B8]">
            {isExpanded ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
          </div>
        </div>
      </button>

      {/* Card Content (Collapsible) */}
      {isExpanded && (
        <div
          id={contentId}
          data-testid={`question-details-q${question.question_number}`}
          className="px-4 pb-4 pt-1 border-t border-[#1E293B] space-y-3"
        >
          {/* Question Prompt */}
          {question.text_prompt && (
            <div className="text-xs sm:text-sm text-[#CBD5E1] bg-[#0B0F19] p-3 rounded border border-[#1E293B]">
              <span className="font-medium text-[#94A3B8] block mb-1 text-xs uppercase tracking-wider">
                Question Prompt:
              </span>
              <p className="leading-relaxed whitespace-pre-wrap">{question.text_prompt}</p>
            </div>
          )}

          {/* Teacher Remarks & Approved Marks */}
          <div className="bg-[#0B0F19] rounded p-3 border border-[#1E293B] space-y-2">
            <div className="flex items-center gap-2 text-xs font-medium text-[#38BDF8]">
              <MessageSquare size={14} />
              <span>Teacher Feedback & Approved Assessment</span>
            </div>

            {mark?.teacher_feedback ? (
              <p
                data-testid={`teacher-feedback-q${question.question_number}`}
                className="text-xs sm:text-sm text-[#F8FAFC] italic pl-2 border-l-2 border-[#38BDF8]"
              >
                "{mark.teacher_feedback}"
              </p>
            ) : (
              <p className="text-xs text-[#64748B] italic pl-2 border-l-2 border-[#334155]">
                No teacher remarks entered for this question.
              </p>
            )}

            <div className="flex flex-wrap items-center justify-between text-[11px] text-[#94A3B8] pt-1">
              <span>
                Evaluator: <strong className="text-[#CBD5E1]">{mark?.evaluator_name || 'Assigned Instructor'}</strong>
              </span>
              {mark?.approved_at && (
                <span>
                  Approved: {new Date(mark.approved_at).toLocaleDateString()}
                </span>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
