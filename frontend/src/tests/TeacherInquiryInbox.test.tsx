import { describe, it, expect, beforeEach, vi } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { TeacherInquiryInbox } from '../components/TeacherInbox/TeacherInquiryInbox';
import { InquiryRead } from '../types/inquiry';

const mockInquiries: InquiryRead[] = [
  {
    id: 'inq-1',
    approved_mark_id: 'mark-1',
    student_id: 'student-1',
    student_name: 'Alice Student',
    student_roll_number: 'CS-2026-001',
    student_email: 'alice@apex.edu',
    question_id: 'q-1',
    question_number: 1,
    max_marks: '20.0',
    current_score: '14.0',
    student_note: 'I included the LR rotation proof on page 2.',
    status: 'OPEN',
    teacher_response: null,
    resolved_at: null,
    created_at: '2026-11-03T11:00:00Z',
  },
  {
    id: 'inq-2',
    approved_mark_id: 'mark-2',
    student_id: 'student-2',
    student_name: 'Bob Student',
    student_roll_number: 'CS-2026-002',
    student_email: 'bob@apex.edu',
    question_id: 'q-2',
    question_number: 2,
    max_marks: '15.0',
    current_score: '10.0',
    student_note: 'Recurrence tree was solved correctly.',
    status: 'RESOLVED',
    teacher_response: 'Found recurrence step in appendix. Updated score to 14.0.',
    resolved_at: '2026-11-03T12:00:00Z',
    created_at: '2026-11-03T10:30:00Z',
  },
  {
    id: 'inq-3',
    approved_mark_id: 'mark-3',
    student_id: 'student-3',
    student_name: 'Charlie Student',
    student_roll_number: 'CS-2026-003',
    student_email: 'charlie@apex.edu',
    question_id: 'q-3',
    question_number: 3,
    max_marks: '15.0',
    current_score: '8.0',
    student_note: 'Check Bellman-Ford negative cycle discussion.',
    status: 'DISMISSED',
    teacher_response: 'Negative cycles were not discussed in the answer booklet.',
    resolved_at: '2026-11-03T13:00:00Z',
    created_at: '2026-11-03T09:00:00Z',
  },
];

describe('TeacherInquiryInbox Component', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders teacher inbox header, filter tabs, and inquiry cards', () => {
    render(<TeacherInquiryInbox initialInquiries={mockInquiries} />);

    expect(screen.getByTestId('inbox-title')).toHaveTextContent('Clarification Inquiry Resolution Inbox (T-8)');
    expect(screen.getByTestId('badge-count-all')).toHaveTextContent('3');
    expect(screen.getByTestId('badge-count-open')).toHaveTextContent('1');
    expect(screen.getByTestId('badge-count-resolved')).toHaveTextContent('1');
    expect(screen.getByTestId('badge-count-dismissed')).toHaveTextContent('1');

    // Check inquiry cards
    expect(screen.getByTestId('student-name-inq-1')).toHaveTextContent('Alice Student');
    expect(screen.getByTestId('student-roll-inq-1')).toHaveTextContent('CS-2026-001');
    expect(screen.getByTestId('student-note-inq-1')).toHaveTextContent('I included the LR rotation proof on page 2.');
    expect(screen.getByTestId('inquiry-status-badge-inq-1')).toHaveTextContent('OPEN');

    // OPEN card has action buttons
    expect(screen.getByTestId('btn-accept-inquiry-inq-1')).toBeInTheDocument();
    expect(screen.getByTestId('btn-dismiss-inquiry-inq-1')).toBeInTheDocument();
  });

  it('filters inquiries by status tab', async () => {
    const user = userEvent.setup();
    render(<TeacherInquiryInbox initialInquiries={mockInquiries} />);

    // Click OPEN tab
    await user.click(screen.getByTestId('filter-tab-open'));
    expect(screen.getByTestId('inquiry-card-inq-1')).toBeInTheDocument();
    expect(screen.queryByTestId('inquiry-card-inq-2')).not.toBeInTheDocument();
    expect(screen.queryByTestId('inquiry-card-inq-3')).not.toBeInTheDocument();

    // Click RESOLVED tab
    await user.click(screen.getByTestId('filter-tab-resolved'));
    expect(screen.queryByTestId('inquiry-card-inq-1')).not.toBeInTheDocument();
    expect(screen.getByTestId('inquiry-card-inq-2')).toBeInTheDocument();

    // Click DISMISSED tab
    await user.click(screen.getByTestId('filter-tab-dismissed'));
    expect(screen.queryByTestId('inquiry-card-inq-1')).not.toBeInTheDocument();
    expect(screen.getByTestId('inquiry-card-inq-3')).toBeInTheDocument();

    // Click ALL tab
    await user.click(screen.getByTestId('filter-tab-all'));
    expect(screen.getByTestId('inquiry-card-inq-1')).toBeInTheDocument();
    expect(screen.getByTestId('inquiry-card-inq-2')).toBeInTheDocument();
    expect(screen.getByTestId('inquiry-card-inq-3')).toBeInTheDocument();
  });

  it('renders empty state when no inquiries match filter', async () => {
    const user = userEvent.setup();
    // Only OPEN inquiries
    render(<TeacherInquiryInbox initialInquiries={[mockInquiries[0]]} />);

    await user.click(screen.getByTestId('filter-tab-resolved'));
    expect(screen.getByTestId('inbox-empty')).toHaveTextContent('No inquiries found');
  });

  it('opens accept modal, validates score clamping, and accepts inquiry', async () => {
    const user = userEvent.setup();
    const handleAccept = vi.fn().mockResolvedValue(undefined);

    render(
      <TeacherInquiryInbox
        initialInquiries={mockInquiries}
        onAcceptInquiry={handleAccept}
      />
    );

    // Click Accept button on inq-1
    await user.click(screen.getByTestId('btn-accept-inquiry-inq-1'));
    expect(screen.getByTestId('modal-accept-inquiry')).toBeInTheDocument();

    const scoreInput = screen.getByTestId('input-new-score');
    expect(scoreInput).toHaveAttribute('step', 'any');
    const noteInput = screen.getByTestId('input-accept-note');

    // Test score clamping (> max_marks 20.0)
    await user.clear(scoreInput);
    await user.type(scoreInput, '25');
    await user.click(screen.getByTestId('btn-confirm-accept'));

    expect(screen.getByTestId('modal-error')).toHaveTextContent(
      'New score must be between 0 and question maximum marks (20)'
    );
    expect(handleAccept).not.toHaveBeenCalled();

    // Test valid score (18.0)
    await user.clear(scoreInput);
    await user.type(scoreInput, '18');
    await user.type(noteInput, 'LR rotation verified.');
    await user.click(screen.getByTestId('btn-confirm-accept'));

    await waitFor(() => {
      expect(handleAccept).toHaveBeenCalledWith('inq-1', 18, 'LR rotation verified.');
    });

    // Modal should close and card should transition to RESOLVED
    expect(screen.queryByTestId('modal-accept-inquiry')).not.toBeInTheDocument();
    expect(screen.getByTestId('inquiry-status-badge-inq-1')).toHaveTextContent('RESOLVED');
    expect(screen.getByTestId('current-score-inq-1')).toHaveTextContent('18 / 20.0');
  });

  it('opens dismiss modal, requires explanation note, and dismisses inquiry', async () => {
    const user = userEvent.setup();
    const handleDismiss = vi.fn().mockResolvedValue(undefined);

    render(
      <TeacherInquiryInbox
        initialInquiries={mockInquiries}
        onDismissInquiry={handleDismiss}
      />
    );

    // Click Dismiss button on inq-1
    await user.click(screen.getByTestId('btn-dismiss-inquiry-inq-1'));
    expect(screen.getByTestId('modal-dismiss-inquiry')).toBeInTheDocument();

    const noteInput = screen.getByTestId('input-dismiss-note');

    // Type valid rationale
    await user.type(noteInput, 'The rotation diagram lacks step 3.');
    await user.click(screen.getByTestId('btn-confirm-dismiss'));

    await waitFor(() => {
      expect(handleDismiss).toHaveBeenCalledWith('inq-1', 'The rotation diagram lacks step 3.');
    });

    // Modal should close and card should transition to DISMISSED
    expect(screen.queryByTestId('modal-dismiss-inquiry')).not.toBeInTheDocument();
    expect(screen.getByTestId('inquiry-status-badge-inq-1')).toHaveTextContent('DISMISSED');
    // Score remains 14.0
    expect(screen.getByTestId('current-score-inq-1')).toHaveTextContent('14.0 / 20.0');
  });

  it('fetches inquiries from API when initialInquiries is not passed', async () => {
    const fetchSpy = vi.spyOn(global, 'fetch').mockResolvedValueOnce({
      ok: true,
      json: async () => mockInquiries,
    } as any);

    render(<TeacherInquiryInbox assessmentId="assessment-123" authToken="test-jwt" />);

    expect(fetchSpy).toHaveBeenCalledWith('/api/v1/assessments/assessment-123/inquiries', {
      headers: {
        'Content-Type': 'application/json',
        Authorization: 'Bearer test-jwt',
      },
    });

    await waitFor(() => {
      expect(screen.getByTestId('student-name-inq-1')).toHaveTextContent('Alice Student');
    });
  });
});
