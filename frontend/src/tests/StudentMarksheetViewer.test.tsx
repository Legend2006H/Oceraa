import { describe, it, expect, beforeEach, vi } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { StudentMarksheetViewer } from '../components/StudentMarksheet/StudentMarksheetViewer';
import { StudentMarksheetResponse } from '../types/studentMarksheet';

const mockMarksheetData: StudentMarksheetResponse = {
  booklet: {
    id: 'booklet-uuid-1',
    assessment_id: 'assessment-uuid-1',
    page_count: 6,
    presigned_pdf_url: 'https://s3.apex.edu/bucket/booklet.pdf?X-Amz-Signature=fake123&Expires=900',
    triage_status: 'EVALUATED',
    created_at: '2026-11-03T10:00:00Z',
  },
  assessment: {
    id: 'assessment-uuid-1',
    course_id: 'course-uuid-1',
    title: 'Mid-Term Examination: Algorithms',
    total_marks: '50.0',
    status: 'REVIEW_READY',
    total_obtained_marks: '44.5',
    percentage: '89.0',
  },
  student: {
    id: 'student-uuid-1',
    full_name: 'Alice Student',
    roll_number: 'CS-2026-001',
    email: 'alice@apex.edu',
  },
  questions: [
    {
      question_id: 'q-uuid-1',
      question_number: 1,
      max_marks: '20.0',
      co_tag: 'CO1',
      blooms_level: 'L3',
      text_prompt: 'Explain AVL Tree rotations with balance factor derivations.',
      approved_mark: {
        id: 'mark-uuid-1',
        booklet_id: 'booklet-uuid-1',
        question_id: 'q-uuid-1',
        final_score: '18.5',
        teacher_feedback: 'Excellent explanation and accurate rotation diagrams.',
        approved_at: '2026-11-03T14:30:00Z',
        evaluator_name: 'Prof. Alan Turing',
      },
    },
    {
      question_id: 'q-uuid-2',
      question_number: 2,
      max_marks: '30.0',
      co_tag: 'CO2',
      blooms_level: 'L4',
      text_prompt: 'Analyze QuickSort recurrence relation for worst-case partition.',
      approved_mark: {
        id: 'mark-uuid-2',
        booklet_id: 'booklet-uuid-1',
        question_id: 'q-uuid-2',
        final_score: '26.0',
        teacher_feedback: null,
        approved_at: '2026-11-03T14:32:00Z',
        evaluator_name: 'Prof. Alan Turing',
      },
    },
  ],
};

describe('StudentMarksheetViewer Component', () => {
  beforeEach(() => {
    // Emulate 375px mobile viewport
    window.innerWidth = 375;
    window.innerHeight = 667;
    window.dispatchEvent(new Event('resize'));
    vi.restoreAllMocks();
  });

  it('renders mobile-first (375px) marksheet with student identity and total score fraction', () => {
    render(<StudentMarksheetViewer initialData={mockMarksheetData} />);

    // Check student meta
    expect(screen.getByText('CS-2026-001')).toBeInTheDocument();
    expect(screen.getByText('Alice Student')).toBeInTheDocument();
    expect(screen.getByTestId('assessment-title')).toHaveTextContent('Mid-Term Examination: Algorithms');

    // Check total score fraction and percentage badge
    expect(screen.getByTestId('total-score-fraction')).toHaveTextContent('44.5 / 50.0');
    expect(screen.getByTestId('percentage-badge')).toHaveTextContent('89.0%');
  });

  it('renders question cards with approved score fractions and Blooms/CO badges', () => {
    render(<StudentMarksheetViewer initialData={mockMarksheetData} />);

    // Question 1
    expect(screen.getByText('Question 1')).toBeInTheDocument();
    expect(screen.getByText('CO1')).toBeInTheDocument();
    expect(screen.getByText('L3')).toBeInTheDocument();
    expect(screen.getByTestId('score-fraction-q1')).toHaveTextContent('18.5 / 20.0');

    // Question 2
    expect(screen.getByText('Question 2')).toBeInTheDocument();
    expect(screen.getByText('CO2')).toBeInTheDocument();
    expect(screen.getByText('L4')).toBeInTheDocument();
    expect(screen.getByTestId('score-fraction-q2')).toHaveTextContent('26.0 / 30.0');
  });

  it('toggles question card collapse and expand on header click', async () => {
    const user = userEvent.setup();
    render(<StudentMarksheetViewer initialData={mockMarksheetData} />);

    // Initially expanded
    expect(screen.getByTestId('question-details-q1')).toBeInTheDocument();
    expect(screen.getByTestId('teacher-feedback-q1')).toHaveTextContent(
      'Excellent explanation and accurate rotation diagrams.'
    );

    // Click to collapse
    const toggleBtnQ1 = screen.getByTestId('btn-toggle-q1');
    await user.click(toggleBtnQ1);

    expect(screen.queryByTestId('question-details-q1')).not.toBeInTheDocument();

    // Click again to re-expand
    await user.click(toggleBtnQ1);
    expect(screen.getByTestId('question-details-q1')).toBeInTheDocument();
  });

  it('supports Expand All and Collapse All actions across all question cards', async () => {
    const user = userEvent.setup();
    render(<StudentMarksheetViewer initialData={mockMarksheetData} />);

    const collapseAllBtn = screen.getByTestId('btn-collapse-all');
    await user.click(collapseAllBtn);

    expect(screen.queryByTestId('question-details-q1')).not.toBeInTheDocument();
    expect(screen.queryByTestId('question-details-q2')).not.toBeInTheDocument();

    const expandAllBtn = screen.getByTestId('btn-expand-all');
    await user.click(expandAllBtn);

    expect(screen.getByTestId('question-details-q1')).toBeInTheDocument();
    expect(screen.getByTestId('question-details-q2')).toBeInTheDocument();
  });

  it('renders teacher feedback when present and handles missing remarks gracefully', () => {
    render(<StudentMarksheetViewer initialData={mockMarksheetData} />);

    // Question 1 has teacher remarks
    expect(screen.getByTestId('teacher-feedback-q1')).toHaveTextContent(
      'Excellent explanation and accurate rotation diagrams.'
    );

    // Question 2 has no remarks
    expect(
      screen.getByText('No teacher remarks entered for this question.')
    ).toBeInTheDocument();
  });

  it('renders scanned booklet viewport with page stepper and zoom controls', async () => {
    const user = userEvent.setup();
    render(<StudentMarksheetViewer initialData={mockMarksheetData} />);

    expect(screen.getByTestId('page-indicator')).toHaveTextContent('Page 1 of 6');
    expect(screen.getByTestId('btn-prev-page')).toBeDisabled();

    // Next page
    const nextBtn = screen.getByTestId('btn-next-page');
    await user.click(nextBtn);
    expect(screen.getByTestId('page-indicator')).toHaveTextContent('Page 2 of 6');

    // Prev page
    const prevBtn = screen.getByTestId('btn-prev-page');
    await user.click(prevBtn);
    expect(screen.getByTestId('page-indicator')).toHaveTextContent('Page 1 of 6');

    // Zoom controls
    const zoomInBtn = screen.getByTestId('btn-zoom-in');
    await user.click(zoomInBtn);
    expect(screen.getByTestId('zoom-indicator')).toHaveTextContent('120%');

    const zoomOutBtn = screen.getByTestId('btn-zoom-out');
    await user.click(zoomOutBtn);
    expect(screen.getByTestId('zoom-indicator')).toHaveTextContent('100%');

    // Scanned booklet iframe and link bind presigned S3 URL
    const iframe = screen.getByTestId('scanned-booklet-iframe');
    expect(iframe).toHaveAttribute(
      'src',
      expect.stringContaining(mockMarksheetData.booklet.presigned_pdf_url)
    );
    const pdfLink = screen.getByTestId('scanned-pdf-link');
    expect(pdfLink).toHaveAttribute(
      'href',
      mockMarksheetData.booklet.presigned_pdf_url
    );
  });

  it('renders pending status instead of approved badge when question has no approved mark', () => {
    const unapprovedData: StudentMarksheetResponse = {
      ...mockMarksheetData,
      questions: [
        {
          ...mockMarksheetData.questions[0],
          approved_mark: null,
        },
      ],
    };
    render(<StudentMarksheetViewer initialData={unapprovedData} />);
    expect(screen.getByText('(Pending)')).toBeInTheDocument();
    expect(screen.queryByText('(Approved)')).not.toBeInTheDocument();
  });

  it('switches between Questions & Marks and Scanned Booklet tabs on mobile', async () => {
    const user = userEvent.setup();
    render(<StudentMarksheetViewer initialData={mockMarksheetData} />);

    const questionsContainer = screen.getByTestId('questions-view-container');
    const bookletContainer = screen.getByTestId('booklet-view-container');

    // Initially activeTab is questions
    expect(questionsContainer).toHaveClass('block');
    expect(bookletContainer).toHaveClass('hidden');

    // Switch to booklet
    const tabBooklet = screen.getByTestId('tab-booklet');
    await user.click(tabBooklet);

    expect(questionsContainer).toHaveClass('hidden');
    expect(bookletContainer).toHaveClass('block');

    // Switch back to questions
    const tabQuestions = screen.getByTestId('tab-questions');
    await user.click(tabQuestions);

    expect(questionsContainer).toHaveClass('block');
    expect(bookletContainer).toHaveClass('hidden');
  });

  it('RIGOROUS AUDIT: guarantees provisional AI tags, confidence scores, and suggestions are completely scrubbed from DOM', () => {
    const { container } = render(<StudentMarksheetViewer initialData={mockMarksheetData} />);

    const textContent = container.textContent || '';
    const lowerText = textContent.toLowerCase();

    // Check for absence of provisional / AI terminology
    expect(lowerText).not.toContain('provisional');
    expect(lowerText).not.toContain('confidence');
    expect(lowerText).not.toContain('suggested marks');
    expect(lowerText).not.toContain('internal ai reasoning');
    expect(lowerText).not.toContain('evidence quote');
    expect(lowerText).not.toContain('diagram uncertainty');
    expect(lowerText).not.toContain('copilot');

    // Query for any badges or classes containing "provisional"
    const provisionalElements = container.querySelectorAll(
      '[data-status="provisional"], [class*="provisional"], [data-testid*="provisional"]'
    );
    expect(provisionalElements.length).toBe(0);
  });

  it('fetches marksheet from API over network and renders successfully', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => mockMarksheetData,
    });
    global.fetch = fetchMock;

    render(
      <StudentMarksheetViewer
        assessmentId="assessment-uuid-1"
        authToken="test-token"
      />
    );

    await waitFor(() => {
      expect(screen.getByTestId('assessment-title')).toHaveTextContent('Mid-Term Examination: Algorithms');
    });

    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/student/assessments/assessment-uuid-1/marksheet',
      expect.objectContaining({
        headers: expect.objectContaining({
          Authorization: 'Bearer test-token',
        }),
      })
    );
  });

  it('renders error state on API failure with retry mechanism', async () => {
    const user = userEvent.setup();
    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      status: 404,
      json: async () => ({ detail: 'No marksheet found for this assessment' }),
    });
    global.fetch = fetchMock;

    render(
      <StudentMarksheetViewer
        assessmentId="nonexistent-assessment"
        authToken="test-token"
      />
    );

    await waitFor(() => {
      expect(screen.getByTestId('marksheet-error')).toBeInTheDocument();
      expect(screen.getByText('No marksheet found for this assessment')).toBeInTheDocument();
    });

    // Mock recovery on retry
    fetchMock.mockResolvedValueOnce({
      ok: true,
      json: async () => mockMarksheetData,
    });

    const retryBtn = screen.getByTestId('btn-retry-fetch');
    await user.click(retryBtn);

    await waitFor(() => {
      expect(screen.getByTestId('assessment-title')).toHaveTextContent('Mid-Term Examination: Algorithms');
    });
  });
});
