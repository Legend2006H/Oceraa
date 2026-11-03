import React, { useState } from 'react';
import {
  ChevronDown,
  ChevronUp,
  CheckCircle,
  MessageSquare,
  HelpCircle,
  Send,
  AlertCircle,
  Clock,
  XCircle,
} from 'lucide-react';
import { StudentQuestionMark } from '../../types/studentMarksheet';
import { StudentInquirySummary } from '../../types/inquiry';

interface CollapsibleQuestionCardProps {
  question: StudentQuestionMark;
  isExpanded: boolean;
  onToggle: () => void;
  onSubmitInquiry?: (approvedMarkId: string, studentNote: string) => Promise<void>;
  isExpired?: boolean;
  assessmentPublishedAt?: string;
}

export const CollapsibleQuestionCard: React.FC<CollapsibleQuestionCardProps> = ({
  question,
  isExpanded,
  onToggle,
  onSubmitInquiry,
  isExpired: propIsExpired,
  assessmentPublishedAt,
}) => {
  const mark = question.approved_mark;
  const scoreFraction = `${mark ? mark.final_score : 0} / ${question.max_marks}`;
  const cardId = `question-card-${question.question_number}`;
  const contentId = `question-content-${question.question_number}`;

  // Local state for clarification inquiry
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [noteText, setNoteText] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [localInquiry, setLocalInquiry] = useState<StudentInquirySummary | null>(null);

  const activeInquiry = question.inquiry || localInquiry;

  // 5-day expiration check
  const isPeriodExpired = (): boolean => {
    if (propIsExpired !== undefined) return propIsExpired;
    const pubDateStr = assessmentPublishedAt || mark?.approved_at;
    if (!pubDateStr) return false;
    const pubDate = new Date(pubDateStr).getTime();
    const now = Date.now();
    const fiveDaysMs = 5 * 24 * 60 * 60 * 1000;
    return now - pubDate > fiveDaysMs;
  };

  const expired = isPeriodExpired();

  const handleFormSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!mark) return;
    const trimmed = noteText.trim();
    if (!trimmed) {
      setErrorMsg('Note cannot be empty');
      return;
    }
    if (trimmed.length > 300) {
      setErrorMsg('Note cannot exceed 300 characters');
      return;
    }

    setSubmitting(true);
    setErrorMsg(null);
    try {
      if (onSubmitInquiry) {
        await onSubmitInquiry(mark.id, trimmed);
      } else {
        const res = await fetch('/api/v1/student/inquiries', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            approved_mark_id: mark.id,
            student_note: trimmed,
          }),
        });
        if (!res.ok) {
          const errData = await res.json().catch(() => null);
          throw new Error(errData?.detail || 'Failed to submit inquiry');
        }
      }
      setLocalInquiry({
        id: 'local-inquiry-id',
        status: 'OPEN',
        student_note: trimmed,
        created_at: new Date().toISOString(),
      });
      setIsFormOpen(false);
    } catch (err: any) {
      setErrorMsg(err.message || 'Submission failed');
    } finally {
      setSubmitting(false);
    }
  };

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
            {/* Inquiry Status Badge in Header */}
            {activeInquiry && (
              <span
                data-testid={`inquiry-badge-header-q${question.question_number}`}
                className={`px-2 py-0.5 text-xs font-medium rounded ${
                  activeInquiry.status === 'OPEN'
                    ? 'bg-amber-950/80 border border-amber-600 text-amber-300'
                    : activeInquiry.status === 'RESOLVED'
                    ? 'bg-emerald-950/80 border border-emerald-600 text-emerald-300'
                    : 'bg-rose-950/80 border border-rose-600 text-rose-300'
                }`}
              >
                Inquiry: {activeInquiry.status}
              </span>
            )}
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

          {/* CLARIFICATION INQUIRY SECTION */}
          {mark && (
            <div
              data-testid={`inquiry-section-q${question.question_number}`}
              className="bg-[#0B0F19] rounded p-3 border border-[#1E293B] space-y-2.5"
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-xs font-medium text-[#94A3B8]">
                  <HelpCircle size={14} className="text-[#60A5FA]" />
                  <span className="text-[#E2E8F0]">Clarification Inquiry</span>
                </div>

                {activeInquiry && (
                  <span
                    data-testid={`inquiry-status-q${question.question_number}`}
                    className={`px-2 py-0.5 text-xs font-medium rounded ${
                      activeInquiry.status === 'OPEN'
                        ? 'bg-amber-950/80 border border-amber-600 text-amber-300'
                        : activeInquiry.status === 'RESOLVED'
                        ? 'bg-emerald-950/80 border border-emerald-600 text-emerald-300'
                        : 'bg-rose-950/80 border border-rose-600 text-rose-300'
                    }`}
                  >
                    {activeInquiry.status}
                  </span>
                )}
              </div>

              {/* Already submitted inquiry view */}
              {activeInquiry ? (
                <div className="space-y-2 pt-1">
                  <div className="bg-[#111827] p-2.5 rounded border border-[#1E293B]">
                    <span className="text-[11px] text-[#94A3B8] block mb-1">Your Note:</span>
                    <p
                      data-testid={`inquiry-note-q${question.question_number}`}
                      className="text-xs text-[#F8FAFC] whitespace-pre-wrap"
                    >
                      {activeInquiry.student_note}
                    </p>
                  </div>

                  {activeInquiry.teacher_response && (
                    <div
                      data-testid={`teacher-response-q${question.question_number}`}
                      className={`p-2.5 rounded border ${
                        activeInquiry.status === 'RESOLVED'
                          ? 'bg-[#064E3B]/20 border-[#059669]/40'
                          : 'bg-[#881337]/20 border-[#BE123C]/40'
                      }`}
                    >
                      <div className="flex items-center gap-1.5 text-xs font-medium mb-1">
                        {activeInquiry.status === 'RESOLVED' ? (
                          <CheckCircle size={13} className="text-[#34D399]" />
                        ) : (
                          <XCircle size={13} className="text-[#FB7185]" />
                        )}
                        <span
                          className={
                            activeInquiry.status === 'RESOLVED' ? 'text-[#34D399]' : 'text-[#FB7185]'
                          }
                        >
                          Teacher Response:
                        </span>
                      </div>
                      <p className="text-xs text-[#F8FAFC] whitespace-pre-wrap">
                        {activeInquiry.teacher_response}
                      </p>
                    </div>
                  )}

                  <div className="text-[11px] text-[#64748B] flex items-center gap-1">
                    <Clock size={12} />
                    <span>
                      Submitted: {new Date(activeInquiry.created_at).toLocaleDateString()}
                    </span>
                    {activeInquiry.resolved_at && (
                      <span className="ml-2">
                        • Resolved: {new Date(activeInquiry.resolved_at).toLocaleDateString()}
                      </span>
                    )}
                  </div>
                </div>
              ) : expired ? (
                /* Expired notice */
                <div
                  data-testid={`inquiry-expired-notice-q${question.question_number}`}
                  className="flex items-center gap-2 p-2 bg-[#1E293B]/50 border border-[#334155] rounded text-xs text-[#94A3B8]"
                >
                  <AlertCircle size={14} className="text-amber-400 shrink-0" />
                  <span>Clarification inquiry period has expired (limited to 5 calendar days from publication).</span>
                </div>
              ) : !isFormOpen ? (
                /* Button to open inquiry form */
                <div>
                  <button
                    type="button"
                    data-testid={`btn-request-inquiry-q${question.question_number}`}
                    onClick={() => setIsFormOpen(true)}
                    className="px-3 py-1.5 text-xs font-medium text-[#38BDF8] bg-[#0284C7]/10 hover:bg-[#0284C7]/20 border border-[#0284C7]/30 rounded transition-colors"
                  >
                    Request Clarification
                  </button>
                </div>
              ) : (
                /* Inquiry Submission Form */
                <form
                  onSubmit={handleFormSubmit}
                  data-testid={`inquiry-form-q${question.question_number}`}
                  className="space-y-2 pt-1"
                >
                  <div>
                    <label
                      htmlFor={`inquiry-textarea-q${question.question_number}`}
                      className="block text-[11px] text-[#94A3B8] mb-1"
                    >
                      Explain your clarification request (max 300 characters):
                    </label>
                    <textarea
                      id={`inquiry-textarea-q${question.question_number}`}
                      data-testid={`input-inquiry-note-q${question.question_number}`}
                      value={noteText}
                      onChange={(e) => setNoteText(e.target.value)}
                      maxLength={300}
                      rows={3}
                      placeholder="Specify the discrepancy or question step..."
                      className="w-full bg-[#111827] border border-[#334155] rounded p-2 text-xs text-[#F8FAFC] placeholder-[#64748B] focus:outline-none focus:ring-1 focus:ring-[#2563EB]"
                    />
                    <div className="flex justify-between items-center text-[10px] text-[#64748B] mt-0.5">
                      <span data-testid={`char-counter-q${question.question_number}`}>
                        {noteText.length} / 300
                      </span>
                      <span>5-day window active</span>
                    </div>
                  </div>

                  {errorMsg && (
                    <div
                      data-testid={`inquiry-error-q${question.question_number}`}
                      className="text-xs text-rose-400 bg-rose-950/40 p-1.5 rounded border border-rose-800"
                    >
                      {errorMsg}
                    </div>
                  )}

                  <div className="flex items-center gap-2 pt-1">
                    <button
                      type="submit"
                      data-testid={`btn-submit-inquiry-q${question.question_number}`}
                      disabled={submitting || !noteText.trim() || noteText.length > 300}
                      className="flex items-center gap-1.5 px-3 py-1.5 bg-[#2563EB] hover:bg-[#1D4ED8] disabled:opacity-50 text-white rounded text-xs font-medium transition-colors"
                    >
                      <Send size={12} />
                      <span>{submitting ? 'Submitting...' : 'Submit Inquiry'}</span>
                    </button>
                    <button
                      type="button"
                      data-testid={`btn-cancel-inquiry-q${question.question_number}`}
                      onClick={() => {
                        setIsFormOpen(false);
                        setErrorMsg(null);
                      }}
                      className="px-3 py-1.5 text-xs text-[#94A3B8] hover:text-[#CBD5E1] transition-colors"
                    >
                      Cancel
                    </button>
                  </div>
                </form>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
