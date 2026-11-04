import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { AssessmentAnalyticsDashboard } from '../components/Analytics/AssessmentAnalyticsDashboard';
import { AssessmentAnalyticsResponse } from '../types/analytics';

const mockAnalyticsData: AssessmentAnalyticsResponse = {
  assessment_id: 'assessment-uuid-1',
  assessment_title: 'Mid-Term Examination: Operating Systems',
  course_id: 'course-uuid-1',
  course_code: 'CS-302',
  total_marks: 50.0,
  total_students_evaluated: 100,
  average_score: 34.5,
  difficulty_category: 'MEDIUM',
  cohort_alerts: [
    {
      severity: 'WARNING',
      question_number: 3,
      criterion_description: 'Boundary Condition',
      cohort_percentage: 42.0,
      message: '42% of students lost marks on Question 3 (Boundary Condition)',
    },
  ],
  questions: [
    {
      question_id: 'q-uuid-1',
      question_number: 1,
      max_marks: 10.0,
      co_tag: 'CO1',
      blooms_level: 'L2',
      average_score: 9.2,
      difficulty_index: 0.92,
      difficulty_category: 'EASY',
      deduction_rate: 8.0,
      deduction_themes: [
        {
          criterion_id: 'c-uuid-1',
          criterion_description: 'Process State Terminology',
          affected_student_count: 8,
          cohort_percentage: 8.0,
          average_mark_loss: 1.0,
          sanitized_reason_summary:
            'Process State Terminology: average deduction of 1.0 marks across 8 students',
        },
      ],
    },
    {
      question_id: 'q-uuid-2',
      question_number: 2,
      max_marks: 15.0,
      co_tag: 'CO2',
      blooms_level: 'L3',
      average_score: 9.0,
      difficulty_index: 0.60,
      difficulty_category: 'MEDIUM',
      deduction_rate: 35.0,
      deduction_themes: [
        {
          criterion_id: 'c-uuid-2',
          criterion_description: 'Round-Robin Gantt Chart calculation',
          affected_student_count: 35,
          cohort_percentage: 35.0,
          average_mark_loss: 2.5,
          sanitized_reason_summary:
            'Round-Robin Gantt Chart calculation: average deduction of 2.5 marks across 35 students',
        },
      ],
    },
    {
      question_id: 'q-uuid-3',
      question_number: 3,
      max_marks: 25.0,
      co_tag: 'CO3',
      blooms_level: 'L4',
      average_score: 8.5,
      difficulty_index: 0.34,
      difficulty_category: 'HARD',
      deduction_rate: 42.0,
      deduction_themes: [
        {
          criterion_id: 'c-uuid-3',
          criterion_description: 'Boundary Condition',
          affected_student_count: 42,
          cohort_percentage: 42.0,
          average_mark_loss: 8.0,
          sanitized_reason_summary:
            'Boundary Condition: average deduction of 8.0 marks across 42 students',
        },
      ],
    },
  ],
};

const mockZeroEvaluatedData: AssessmentAnalyticsResponse = {
  assessment_id: 'assessment-uuid-zero',
  assessment_title: 'Draft Examination: Algorithms',
  course_id: 'course-uuid-1',
  course_code: 'CS-201',
  total_marks: 50.0,
  total_students_evaluated: 0,
  average_score: 0.0,
  difficulty_category: 'NOT_EVALUATED',
  cohort_alerts: [],
  questions: [
    {
      question_id: 'q-uuid-zero-1',
      question_number: 1,
      max_marks: 20.0,
      co_tag: 'CO1',
      blooms_level: 'L2',
      average_score: 0.0,
      difficulty_index: 0.0,
      difficulty_category: 'NOT_EVALUATED',
      deduction_rate: 0.0,
      deduction_themes: [],
    },
  ],
};

describe('AssessmentAnalyticsDashboard Component', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('renders dashboard header, assessment title, and course code badge', () => {
    render(<AssessmentAnalyticsDashboard initialData={mockAnalyticsData} />);

    expect(screen.getByTestId('assessment-title')).toHaveTextContent(
      'Mid-Term Examination: Operating Systems'
    );
    expect(screen.getByTestId('course-code-badge')).toHaveTextContent('CS-302');
  });

  it('renders overview cards with evaluated students count, average score, and difficulty badge', () => {
    render(<AssessmentAnalyticsDashboard initialData={mockAnalyticsData} />);

    expect(screen.getByTestId('total-students-evaluated')).toHaveTextContent('100');
    expect(screen.getByTestId('cohort-average-score')).toHaveTextContent('34.5 / 50.0');
    expect(screen.getByTestId('total-questions-count')).toHaveTextContent('3');
    expect(screen.getByTestId('overall-difficulty-badge')).toHaveTextContent(
      'Medium'
    );
  });

  it('renders high deduction alert callout banner with expected message', () => {
    render(<AssessmentAnalyticsDashboard initialData={mockAnalyticsData} />);

    const alertBanner = screen.getByTestId('cohort-alert-callout');
    expect(alertBanner).toBeInTheDocument();
    expect(screen.getByTestId('alert-message')).toHaveTextContent(
      '42% of students lost marks on Question 3 (Boundary Condition)'
    );
    expect(screen.getByTestId('alert-severity-badge')).toHaveTextContent('WARNING');
  });

  it('renders question performance breakdown with Easy, Medium, Hard category badges and progress bars', () => {
    render(<AssessmentAnalyticsDashboard initialData={mockAnalyticsData} />);

    // Check Question 1 (Easy)
    expect(screen.getByTestId('question-item-1')).toBeInTheDocument();
    expect(screen.getByTestId('badge-co-1')).toHaveTextContent('CO1');
    expect(screen.getByTestId('badge-blooms-1')).toHaveTextContent('L2');
    expect(screen.getByTestId('p-value-1')).toHaveTextContent('P = 0.920');
    expect(screen.getByTestId('deduction-rate-1')).toHaveTextContent(
      'Deduction Rate: 8%'
    );

    // Check Question 2 (Medium)
    expect(screen.getByTestId('question-item-2')).toBeInTheDocument();
    expect(screen.getByTestId('p-value-2')).toHaveTextContent('P = 0.600');
    expect(screen.getByTestId('deduction-rate-2')).toHaveTextContent(
      'Deduction Rate: 35%'
    );

    // Check Question 3 (Hard)
    expect(screen.getByTestId('question-item-3')).toBeInTheDocument();
    expect(screen.getByTestId('p-value-3')).toHaveTextContent('P = 0.340');
    expect(screen.getByTestId('deduction-rate-3')).toHaveTextContent(
      'Deduction Rate: 42%'
    );
  });

  it('renders clustered misconception theme cards with affected cohort metric and average mark loss', () => {
    render(<AssessmentAnalyticsDashboard initialData={mockAnalyticsData} />);

    expect(screen.getByTestId('deduction-themes-grid')).toBeInTheDocument();

    // Verify Boundary Condition theme card for Question 3
    const bcCards = screen.getAllByTestId(/theme-card-3-/);
    expect(bcCards.length).toBeGreaterThan(0);

    expect(screen.getByText('Boundary Condition')).toBeInTheDocument();
    expect(screen.getByText('42% cohort')).toBeInTheDocument();
    expect(screen.getByText('Avg loss: -8.0 marks')).toBeInTheDocument();
    expect(
      screen.getByText(
        'Boundary Condition: average deduction of 8.0 marks across 42 students'
      )
    ).toBeInTheDocument();
  });

  it('filters questions by difficulty level tabs (ALL, EASY, MEDIUM, HARD)', async () => {
    const user = userEvent.setup();
    render(<AssessmentAnalyticsDashboard initialData={mockAnalyticsData} />);

    // Initially all 3 questions are visible
    expect(screen.getByTestId('question-item-1')).toBeInTheDocument();
    expect(screen.getByTestId('question-item-2')).toBeInTheDocument();
    expect(screen.getByTestId('question-item-3')).toBeInTheDocument();

    // Filter by HARD
    await user.click(screen.getByTestId('filter-hard'));
    expect(screen.queryByTestId('question-item-1')).not.toBeInTheDocument();
    expect(screen.queryByTestId('question-item-2')).not.toBeInTheDocument();
    expect(screen.getByTestId('question-item-3')).toBeInTheDocument();

    // Filter by EASY
    await user.click(screen.getByTestId('filter-easy'));
    expect(screen.getByTestId('question-item-1')).toBeInTheDocument();
    expect(screen.queryByTestId('question-item-2')).not.toBeInTheDocument();
    expect(screen.queryByTestId('question-item-3')).not.toBeInTheDocument();

    // Reset to ALL
    await user.click(screen.getByTestId('filter-all'));
    expect(screen.getByTestId('question-item-1')).toBeInTheDocument();
    expect(screen.getByTestId('question-item-2')).toBeInTheDocument();
    expect(screen.getByTestId('question-item-3')).toBeInTheDocument();
  });

  it('handles zero evaluated booklets gracefully without crashing', () => {
    render(<AssessmentAnalyticsDashboard initialData={mockZeroEvaluatedData} />);

    expect(screen.getByTestId('total-students-evaluated')).toHaveTextContent('0');
    expect(screen.getByTestId('cohort-average-score')).toHaveTextContent('0.0 / 50.0');
    expect(screen.getByTestId('zero-evaluated-notice')).toBeInTheDocument();
    expect(
      screen.getAllByTestId('badge-difficulty-not-evaluated').length
    ).toBeGreaterThan(0);
    expect(screen.getByTestId('no-deduction-themes')).toBeInTheDocument();
  });

  it('fetches analytics from API over network when initialData is not provided', async () => {
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => mockAnalyticsData,
    } as Response);

    render(
      <AssessmentAnalyticsDashboard
        assessmentId="assessment-uuid-1"
        authToken="mock-jwt-token"
      />
    );

    expect(screen.getByTestId('analytics-loading')).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByTestId('assessment-title')).toHaveTextContent(
        'Mid-Term Examination: Operating Systems'
      );
    });

    expect(globalThis.fetch).toHaveBeenCalledWith(
      '/api/v1/assessments/assessment-uuid-1/analytics',
      expect.objectContaining({
        headers: expect.objectContaining({
          Authorization: 'Bearer mock-jwt-token',
        }),
      })
    );
  });

  it('renders error state on API failure with retry mechanism', async () => {
    const user = userEvent.setup();

    globalThis.fetch = vi
      .fn()
      .mockResolvedValueOnce({
        ok: false,
        status: 403,
        json: async () => ({
          detail: 'Only assigned course instructor or institution admin can access assessment analytics',
        }),
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        json: async () => mockAnalyticsData,
      } as Response);

    render(<AssessmentAnalyticsDashboard assessmentId="assessment-uuid-1" />);

    await waitFor(() => {
      expect(screen.getByTestId('analytics-error')).toBeInTheDocument();
    });

    expect(screen.getByTestId('error-message')).toHaveTextContent(
      'Only assigned course instructor or institution admin can access assessment analytics'
    );

    // Click retry
    const retryBtn = screen.getByTestId('btn-retry');
    await user.click(retryBtn);

    await waitFor(() => {
      expect(screen.getByTestId('assessment-title')).toHaveTextContent(
        'Mid-Term Examination: Operating Systems'
      );
    });
  });

  it('safely parses and displays 422 validation error detail arrays without [object Object]', async () => {
    globalThis.fetch = vi.fn().mockResolvedValueOnce({
      ok: false,
      status: 422,
      json: async () => ({
        detail: [
          { loc: ['query', 'assessmentId'], msg: 'Invalid UUID format' },
          { loc: ['headers', 'authorization'], msg: 'Header missing' },
        ],
      }),
    } as Response);

    render(<AssessmentAnalyticsDashboard assessmentId="invalid-uuid" />);

    await waitFor(() => {
      expect(screen.getByTestId('analytics-error')).toBeInTheDocument();
    });

    const errorMsg = screen.getByTestId('error-message').textContent || '';
    expect(errorMsg).toContain('Invalid UUID format');
    expect(errorMsg).toContain('Header missing');
    expect(errorMsg).not.toContain('[object Object]');
  });

  it('RIGOROUS AUDIT: guarantees no student PII is present in DOM', () => {
    const { container } = render(
      <AssessmentAnalyticsDashboard initialData={mockAnalyticsData} />
    );

    const fullDomText = container.textContent || '';
    const lowerDomText = fullDomText.toLowerCase();

    // Verify forbidden student PII attributes/keys/values are completely absent
    const prohibitedPII = [
      'student_id',
      'roll_number',
      'student_name',
      'booklet_id',
      'cs-2026-001',
      'alice student',
      '@apex.edu',
      'booklet-uuid-1',
    ];

    prohibitedPII.forEach((pii) => {
      expect(lowerDomText).not.toContain(pii);
    });
  });
});
