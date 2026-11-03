import React, { useState, useEffect } from 'react';
import {
  Inbox,
  CheckCircle,
  XCircle,
  Clock,
  User,
  Filter,
  RefreshCw,
  AlertCircle,
  HelpCircle,
  Award,
} from 'lucide-react';
import { InquiryRead, InquiryStatus } from '../../types/inquiry';

export interface TeacherInquiryInboxProps {
  assessmentId?: string;
  initialInquiries?: InquiryRead[];
  authToken?: string;
  onAcceptInquiry?: (inquiryId: string, newScore: number, teacherResponse?: string) => Promise<void>;
  onDismissInquiry?: (inquiryId: string, teacherResponse: string) => Promise<void>;
}

export const TeacherInquiryInbox: React.FC<TeacherInquiryInboxProps> = ({
  assessmentId,
  initialInquiries,
  authToken,
  onAcceptInquiry,
  onDismissInquiry,
}) => {
  const [inquiries, setInquiries] = useState<InquiryRead[]>(initialInquiries || []);
  const [loading, setLoading] = useState<boolean>(!initialInquiries && Boolean(assessmentId));
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<'ALL' | InquiryStatus>('ALL');

  // Modal states
  const [selectedInquiry, setSelectedInquiry] = useState<InquiryRead | null>(null);
  const [modalType, setModalType] = useState<'ACCEPT' | 'DISMISS' | null>(null);

  // Form states
  const [newScoreInput, setNewScoreInput] = useState<string>('');
  const [responseInput, setResponseInput] = useState<string>('');
  const [modalError, setModalError] = useState<string | null>(null);
  const [modalSubmitting, setModalSubmitting] = useState<boolean>(false);

  const fetchInquiries = async () => {
    if (!assessmentId) return;
    setLoading(true);
    setError(null);
    try {
      const headers: Record<string, string> = {
        'Content-Type': 'application/json',
      };
      if (authToken) {
        headers['Authorization'] = `Bearer ${authToken}`;
      }
      const res = await fetch(`/api/v1/assessments/${assessmentId}/inquiries`, { headers });
      if (!res.ok) {
        const errData = await res.json().catch(() => null);
        throw new Error(errData?.detail || `Failed to fetch inquiries (${res.status})`);
      }
      const data: InquiryRead[] = await res.json();
      setInquiries(data);
    } catch (err: any) {
      setError(err.message || 'Error loading inquiries');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!initialInquiries && assessmentId) {
      fetchInquiries();
    }
  }, [assessmentId, authToken]);

  // Open Accept Modal
  const openAcceptModal = (inq: InquiryRead) => {
    setSelectedInquiry(inq);
    setNewScoreInput(String(inq.current_score ?? ''));
    setResponseInput('');
    setModalError(null);
    setModalType('ACCEPT');
  };

  // Open Dismiss Modal
  const openDismissModal = (inq: InquiryRead) => {
    setSelectedInquiry(inq);
    setResponseInput('');
    setModalError(null);
    setModalType('DISMISS');
  };

  const closeModal = () => {
    setSelectedInquiry(null);
    setModalType(null);
    setModalError(null);
  };

  // Submit Accept
  const handleAcceptSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedInquiry) return;

    const parsedScore = parseFloat(newScoreInput);
    if (isNaN(parsedScore)) {
      setModalError('Please enter a valid numeric score');
      return;
    }

    const maxM = Number(selectedInquiry.max_marks ?? 0);
    if (parsedScore < 0 || parsedScore > maxM) {
      setModalError(`New score must be between 0 and question maximum marks (${maxM})`);
      return;
    }

    setModalSubmitting(true);
    setModalError(null);
    try {
      if (onAcceptInquiry) {
        await onAcceptInquiry(selectedInquiry.id, parsedScore, responseInput.trim() || undefined);
      } else if (assessmentId) {
        const headers: Record<string, string> = {
          'Content-Type': 'application/json',
        };
        if (authToken) {
          headers['Authorization'] = `Bearer ${authToken}`;
        }
        const res = await fetch(
          `/api/v1/assessments/${assessmentId}/inquiries/${selectedInquiry.id}/accept`,
          {
            method: 'POST',
            headers,
            body: JSON.stringify({
              new_score: parsedScore,
              teacher_response: responseInput.trim() || undefined,
            }),
          }
        );
        if (!res.ok) {
          const errData = await res.json().catch(() => null);
          throw new Error(errData?.detail || 'Failed to accept inquiry');
        }
      }

      // Update in-memory inquiries
      setInquiries((prev) =>
        prev.map((item) =>
          item.id === selectedInquiry.id
            ? {
                ...item,
                status: 'RESOLVED',
                current_score: parsedScore,
                teacher_response: responseInput.trim() || 'Inquiry accepted',
                resolved_at: new Date().toISOString(),
              }
            : item
        )
      );
      closeModal();
    } catch (err: any) {
      setModalError(err.message || 'Failed to accept inquiry');
    } finally {
      setModalSubmitting(false);
    }
  };

  // Submit Dismiss
  const handleDismissSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedInquiry) return;

    const trimmedResponse = responseInput.trim();
    if (!trimmedResponse) {
      setModalError('Explanation is required to dismiss an inquiry');
      return;
    }

    setModalSubmitting(true);
    setModalError(null);
    try {
      if (onDismissInquiry) {
        await onDismissInquiry(selectedInquiry.id, trimmedResponse);
      } else if (assessmentId) {
        const headers: Record<string, string> = {
          'Content-Type': 'application/json',
        };
        if (authToken) {
          headers['Authorization'] = `Bearer ${authToken}`;
        }
        const res = await fetch(
          `/api/v1/assessments/${assessmentId}/inquiries/${selectedInquiry.id}/dismiss`,
          {
            method: 'POST',
            headers,
            body: JSON.stringify({
              teacher_response: trimmedResponse,
            }),
          }
        );
        if (!res.ok) {
          const errData = await res.json().catch(() => null);
          throw new Error(errData?.detail || 'Failed to dismiss inquiry');
        }
      }

      // Update in-memory inquiries
      setInquiries((prev) =>
        prev.map((item) =>
          item.id === selectedInquiry.id
            ? {
                ...item,
                status: 'DISMISSED',
                teacher_response: trimmedResponse,
                resolved_at: new Date().toISOString(),
              }
            : item
        )
      );
      closeModal();
    } catch (err: any) {
      setModalError(err.message || 'Failed to dismiss inquiry');
    } finally {
      setModalSubmitting(false);
    }
  };

  const filteredInquiries = inquiries.filter((inq) => {
    if (statusFilter === 'ALL') return true;
    return inq.status === statusFilter;
  });

  const countByStatus = {
    ALL: inquiries.length,
    OPEN: inquiries.filter((i) => i.status === 'OPEN').length,
    RESOLVED: inquiries.filter((i) => i.status === 'RESOLVED').length,
    DISMISSED: inquiries.filter((i) => i.status === 'DISMISSED').length,
  };

  if (loading) {
    return (
      <div
        data-testid="inbox-loading"
        className="p-8 flex flex-col items-center justify-center text-[#94A3B8]"
      >
        <RefreshCw className="animate-spin text-[#38BDF8] mb-2" size={24} />
        <p className="text-xs">Loading inquiry inbox...</p>
      </div>
    );
  }

  return (
    <div data-testid="teacher-inquiry-inbox" className="w-full max-w-5xl mx-auto p-4 sm:p-6 space-y-4">
      {/* Inbox Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-[#334155] pb-4">
        <div>
          <div className="flex items-center gap-2">
            <Inbox className="text-[#38BDF8]" size={22} />
            <h1 data-testid="inbox-title" className="text-lg sm:text-xl font-bold text-[#F8FAFC]">
              Clarification Inquiry Resolution Inbox (T-8)
            </h1>
          </div>
          <p className="text-xs text-[#94A3B8] mt-1">
            Review student-submitted inquiries within 5 days of publication, adjust marks, or provide dismissal rationales.
          </p>
        </div>

        {assessmentId && (
          <button
            type="button"
            data-testid="btn-refresh-inbox"
            onClick={fetchInquiries}
            className="self-start sm:self-center flex items-center gap-1.5 px-3 py-1.5 text-xs text-[#94A3B8] hover:text-[#F8FAFC] bg-[#1E293B] border border-[#334155] rounded hover:border-[#475569] transition-colors"
          >
            <RefreshCw size={12} />
            <span>Refresh</span>
          </button>
        )}
      </div>

      {/* Filter Tabs */}
      <div data-testid="filter-tabs" className="flex items-center gap-2 overflow-x-auto pb-1">
        {(['ALL', 'OPEN', 'RESOLVED', 'DISMISSED'] as const).map((tab) => (
          <button
            key={tab}
            type="button"
            data-testid={`filter-tab-${tab.toLowerCase()}`}
            onClick={() => setStatusFilter(tab)}
            className={`px-3 py-1.5 rounded text-xs font-medium transition-all flex items-center gap-1.5 ${
              statusFilter === tab
                ? 'bg-[#2563EB] text-white shadow'
                : 'bg-[#1E293B] text-[#94A3B8] hover:text-[#F8FAFC] border border-[#334155]'
            }`}
          >
            <span>{tab === 'ALL' ? 'All Inquiries' : tab.charAt(0) + tab.slice(1).toLowerCase()}</span>
            <span
              data-testid={`badge-count-${tab.toLowerCase()}`}
              className={`px-1.5 py-0.2 rounded-full text-[10px] font-mono ${
                statusFilter === tab ? 'bg-white/20 text-white' : 'bg-[#0B0F19] text-[#94A3B8]'
              }`}
            >
              {countByStatus[tab]}
            </span>
          </button>
        ))}
      </div>

      {/* Error state */}
      {error && (
        <div
          data-testid="inbox-error"
          className="p-3 bg-rose-950/40 border border-rose-800 text-rose-300 rounded text-xs flex items-center gap-2"
        >
          <AlertCircle size={16} className="shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Inquiries List */}
      {filteredInquiries.length === 0 ? (
        <div
          data-testid="inbox-empty"
          className="p-8 text-center bg-[#111827] border border-[#334155] rounded-lg text-[#94A3B8] space-y-2"
        >
          <HelpCircle size={28} className="mx-auto text-[#64748B]" />
          <p className="text-sm font-medium text-[#CBD5E1]">No inquiries found</p>
          <p className="text-xs text-[#64748B]">
            There are currently no inquiries matching the "{statusFilter}" filter.
          </p>
        </div>
      ) : (
        <div data-testid="inquiries-list" className="space-y-3">
          {filteredInquiries.map((inq) => (
            <div
              key={inq.id}
              data-testid={`inquiry-card-${inq.id}`}
              className="bg-[#111827] border border-[#334155] rounded-lg p-4 space-y-3 hover:border-[#475569] transition-colors"
            >
              {/* Card Header: Student & Question Meta + Status Badge */}
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-[#1E293B] pb-2.5">
                <div className="flex items-center gap-2.5">
                  <div className="w-8 h-8 rounded-full bg-[#1E293B] border border-[#334155] flex items-center justify-center text-[#38BDF8]">
                    <User size={16} />
                  </div>
                  <div>
                    <div className="flex items-center gap-2">
                      <span
                        data-testid={`student-name-${inq.id}`}
                        className="text-sm font-semibold text-[#F8FAFC]"
                      >
                        {inq.student_name || 'Student'}
                      </span>
                      {inq.student_roll_number && (
                        <span
                          data-testid={`student-roll-${inq.id}`}
                          className="text-xs font-mono px-1.5 py-0.5 rounded bg-[#1E293B] text-[#94A3B8] border border-[#334155]"
                        >
                          {inq.student_roll_number}
                        </span>
                      )}
                    </div>
                    {inq.student_email && (
                      <span className="text-[11px] text-[#64748B] block">{inq.student_email}</span>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <span
                    data-testid={`inquiry-status-badge-${inq.id}`}
                    className={`px-2.5 py-1 text-xs font-semibold rounded ${
                      inq.status === 'OPEN'
                        ? 'bg-amber-950/80 border border-amber-600 text-amber-300'
                        : inq.status === 'RESOLVED'
                        ? 'bg-emerald-950/80 border border-emerald-600 text-emerald-300'
                        : 'bg-rose-950/80 border border-rose-600 text-rose-300'
                    }`}
                  >
                    {inq.status}
                  </span>
                </div>
              </div>

              {/* Question & Score Info */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs bg-[#0B0F19] p-2.5 rounded border border-[#1E293B]">
                <div>
                  <span className="text-[#94A3B8] block text-[10px] uppercase">Question:</span>
                  <span className="font-semibold text-[#F8FAFC]">
                    Question {inq.question_number ?? '—'} (Max: {inq.max_marks ?? '—'} marks)
                  </span>
                </div>
                <div>
                  <span className="text-[#94A3B8] block text-[10px] uppercase">Current Mark:</span>
                  <span
                    data-testid={`current-score-${inq.id}`}
                    className="font-mono font-bold text-[#34D399]"
                  >
                    {inq.current_score ?? '0'} / {inq.max_marks ?? '—'}
                  </span>
                </div>
              </div>

              {/* Student Note */}
              <div className="space-y-1">
                <span className="text-[11px] font-medium text-[#94A3B8] uppercase tracking-wider block">
                  Student Inquiry Note:
                </span>
                <p
                  data-testid={`student-note-${inq.id}`}
                  className="text-xs text-[#F8FAFC] bg-[#0B0F19] p-3 rounded border border-[#1E293B] whitespace-pre-wrap leading-relaxed"
                >
                  "{inq.student_note}"
                </p>
              </div>

              {/* Resolution details if already resolved or dismissed */}
              {inq.teacher_response && (
                <div
                  data-testid={`resolution-box-${inq.id}`}
                  className={`p-3 rounded border text-xs space-y-1 ${
                    inq.status === 'RESOLVED'
                      ? 'bg-[#064E3B]/20 border-[#059669]/40'
                      : 'bg-[#881337]/20 border-[#BE123C]/40'
                  }`}
                >
                  <div className="flex items-center gap-1.5 font-medium">
                    {inq.status === 'RESOLVED' ? (
                      <CheckCircle size={14} className="text-[#34D399]" />
                    ) : (
                      <XCircle size={14} className="text-[#FB7185]" />
                    )}
                    <span
                      className={
                        inq.status === 'RESOLVED' ? 'text-[#34D399]' : 'text-[#FB7185]'
                      }
                    >
                      Teacher Explanation ({inq.status}):
                    </span>
                  </div>
                  <p className="text-[#F8FAFC] whitespace-pre-wrap pl-5">{inq.teacher_response}</p>
                </div>
              )}

              {/* Card Footer: Timestamp and Action Buttons */}
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pt-1 border-t border-[#1E293B] text-[11px] text-[#64748B]">
                <div className="flex items-center gap-1">
                  <Clock size={12} />
                  <span>Submitted: {new Date(inq.created_at).toLocaleString()}</span>
                  {inq.resolved_at && (
                    <span className="ml-2">
                      • Resolved: {new Date(inq.resolved_at).toLocaleString()}
                    </span>
                  )}
                </div>

                {/* Actions for OPEN inquiries */}
                {inq.status === 'OPEN' && (
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      data-testid={`btn-accept-inquiry-${inq.id}`}
                      onClick={() => openAcceptModal(inq)}
                      className="px-3 py-1.5 bg-[#059669] hover:bg-[#047857] text-white rounded text-xs font-medium transition-colors flex items-center gap-1"
                    >
                      <CheckCircle size={13} />
                      <span>Accept & Adjust Score</span>
                    </button>
                    <button
                      type="button"
                      data-testid={`btn-dismiss-inquiry-${inq.id}`}
                      onClick={() => openDismissModal(inq)}
                      className="px-3 py-1.5 bg-[#DC2626] hover:bg-[#B91C1C] text-white rounded text-xs font-medium transition-colors flex items-center gap-1"
                    >
                      <XCircle size={13} />
                      <span>Dismiss</span>
                    </button>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* ACCEPT MODAL */}
      {modalType === 'ACCEPT' && selectedInquiry && (
        <div
          data-testid="modal-accept-inquiry"
          className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4"
        >
          <div className="bg-[#111827] border border-[#334155] rounded-xl max-w-lg w-full p-5 space-y-4 shadow-2xl">
            <div className="flex items-center justify-between border-b border-[#1E293B] pb-3">
              <h2 className="text-base font-bold text-[#F8FAFC] flex items-center gap-2">
                <CheckCircle size={18} className="text-[#34D399]" />
                <span>Accept Inquiry & Update Score</span>
              </h2>
              <button
                type="button"
                data-testid="btn-close-modal"
                onClick={closeModal}
                className="text-[#94A3B8] hover:text-[#F8FAFC]"
              >
                ✕
              </button>
            </div>

            <div className="bg-[#0B0F19] p-3 rounded border border-[#1E293B] text-xs space-y-1">
              <p className="text-[#CBD5E1]">
                <strong className="text-[#F8FAFC]">Student:</strong> {selectedInquiry.student_name} (
                {selectedInquiry.student_roll_number})
              </p>
              <p className="text-[#CBD5E1]">
                <strong className="text-[#F8FAFC]">Question {selectedInquiry.question_number}:</strong> Max{' '}
                {selectedInquiry.max_marks} marks • Current score:{' '}
                <strong className="text-[#34D399]">{selectedInquiry.current_score}</strong>
              </p>
            </div>

            <form onSubmit={handleAcceptSubmit} className="space-y-3">
              <div>
                <label
                  htmlFor="input-new-score"
                  className="block text-xs font-medium text-[#CBD5E1] mb-1"
                >
                  New Final Score (0 - {selectedInquiry.max_marks}):
                </label>
                <input
                  id="input-new-score"
                  type="number"
                  step="any"
                  data-testid="input-new-score"
                  value={newScoreInput}
                  onChange={(e) => setNewScoreInput(e.target.value)}
                  className="w-full bg-[#0B0F19] border border-[#334155] rounded p-2 text-xs text-[#F8FAFC] focus:outline-none focus:ring-1 focus:ring-[#2563EB]"
                  required
                />
              </div>

              <div>
                <label
                  htmlFor="input-accept-note"
                  className="block text-xs font-medium text-[#CBD5E1] mb-1"
                >
                  Explanation / Revision Rationale (Appended to Audit Trail):
                </label>
                <textarea
                  id="input-accept-note"
                  data-testid="input-accept-note"
                  value={responseInput}
                  onChange={(e) => setResponseInput(e.target.value)}
                  rows={3}
                  placeholder="Explain why the score was revised..."
                  className="w-full bg-[#0B0F19] border border-[#334155] rounded p-2 text-xs text-[#F8FAFC] placeholder-[#64748B] focus:outline-none focus:ring-1 focus:ring-[#2563EB]"
                />
              </div>

              {modalError && (
                <div
                  data-testid="modal-error"
                  className="text-xs text-rose-400 bg-rose-950/40 p-2 rounded border border-rose-800"
                >
                  {modalError}
                </div>
              )}

              <div className="flex items-center justify-end gap-2 pt-2 border-t border-[#1E293B]">
                <button
                  type="button"
                  data-testid="btn-cancel-modal"
                  onClick={closeModal}
                  className="px-3 py-1.5 text-xs text-[#94A3B8] hover:text-[#F8FAFC] transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  data-testid="btn-confirm-accept"
                  disabled={modalSubmitting}
                  className="px-4 py-1.5 bg-[#059669] hover:bg-[#047857] text-white rounded text-xs font-medium transition-colors disabled:opacity-50"
                >
                  {modalSubmitting ? 'Saving...' : 'Confirm Accept & Update Mark'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* DISMISS MODAL */}
      {modalType === 'DISMISS' && selectedInquiry && (
        <div
          data-testid="modal-dismiss-inquiry"
          className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4"
        >
          <div className="bg-[#111827] border border-[#334155] rounded-xl max-w-lg w-full p-5 space-y-4 shadow-2xl">
            <div className="flex items-center justify-between border-b border-[#1E293B] pb-3">
              <h2 className="text-base font-bold text-[#F8FAFC] flex items-center gap-2">
                <XCircle size={18} className="text-[#FB7185]" />
                <span>Dismiss Clarification Inquiry</span>
              </h2>
              <button
                type="button"
                data-testid="btn-close-modal"
                onClick={closeModal}
                className="text-[#94A3B8] hover:text-[#F8FAFC]"
              >
                ✕
              </button>
            </div>

            <div className="bg-[#0B0F19] p-3 rounded border border-[#1E293B] text-xs space-y-1">
              <p className="text-[#CBD5E1]">
                <strong className="text-[#F8FAFC]">Student:</strong> {selectedInquiry.student_name}
              </p>
              <p className="text-[#CBD5E1]">
                <strong className="text-[#F8FAFC]">Question {selectedInquiry.question_number}:</strong> Score{' '}
                {selectedInquiry.current_score} / {selectedInquiry.max_marks} will remain unchanged.
              </p>
            </div>

            <form onSubmit={handleDismissSubmit} className="space-y-3">
              <div>
                <label
                  htmlFor="input-dismiss-note"
                  className="block text-xs font-medium text-[#CBD5E1] mb-1"
                >
                  Required Explanation Note:
                </label>
                <textarea
                  id="input-dismiss-note"
                  data-testid="input-dismiss-note"
                  value={responseInput}
                  onChange={(e) => setResponseInput(e.target.value)}
                  rows={3}
                  placeholder="Provide rationale why the original evaluation stands..."
                  className="w-full bg-[#0B0F19] border border-[#334155] rounded p-2 text-xs text-[#F8FAFC] placeholder-[#64748B] focus:outline-none focus:ring-1 focus:ring-[#2563EB]"
                  required
                />
              </div>

              {modalError && (
                <div
                  data-testid="modal-error"
                  className="text-xs text-rose-400 bg-rose-950/40 p-2 rounded border border-rose-800"
                >
                  {modalError}
                </div>
              )}

              <div className="flex items-center justify-end gap-2 pt-2 border-t border-[#1E293B]">
                <button
                  type="button"
                  data-testid="btn-cancel-modal"
                  onClick={closeModal}
                  className="px-3 py-1.5 text-xs text-[#94A3B8] hover:text-[#F8FAFC] transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  data-testid="btn-confirm-dismiss"
                  disabled={modalSubmitting || !responseInput.trim()}
                  className="px-4 py-1.5 bg-[#DC2626] hover:bg-[#B91C1C] text-white rounded text-xs font-medium transition-colors disabled:opacity-50"
                >
                  {modalSubmitting ? 'Dismissing...' : 'Confirm Dismiss Inquiry'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
