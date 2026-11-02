import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { SplitScreenWorkbench } from '../components/EvaluationWorkbench/SplitScreenWorkbench';
import { BookletEvaluationData } from '../types/evaluation';

const mockEvaluationData: BookletEvaluationData = {
  booklet: {
    id: 'b1111111-1111-1111-1111-111111111111',
    assessment_id: 'a1111111-1111-1111-1111-111111111111',
    student_id: 's1111111-1111-1111-1111-111111111111',
    roll_number_detected: '21CS042',
    student_name: 'Amit Patel',
    original_pdf_s3_key: 'scans/amit_patel_midterm.pdf',
    presigned_pdf_url: 'https://s3.ap-south-1.amazonaws.com/scans/amit.pdf?expires=900',
    page_count: 4,
    triage_status: 'READY',
  },
  assessment: {
    id: 'a1111111-1111-1111-1111-111111111111',
    course_id: 'c1111111-1111-1111-1111-111111111111',
    title: 'CS201 Data Structures & Algorithms Mid-Term',
    total_marks: 30.0,
    status: 'GRADING',
  },
  questions: [
    {
      id: 'q1',
      assessment_id: 'a1111111-1111-1111-1111-111111111111',
      question_number: 1,
      max_marks: 5.0,
      co_tag: 'CO3',
      blooms_level: 'L3',
      text_prompt: 'Explain Dijkstra algorithm with pseudo-code.',
      rubric_criteria: [
        {
          id: 'c1',
          question_id: 'q1',
          criterion_order: 1,
          description: 'Initialization of distance array and priority queue',
          marks: 2.0,
        },
        {
          id: 'c2',
          question_id: 'q1',
          criterion_order: 2,
          description: 'Priority queue relaxation loop logic',
          marks: 3.0,
        },
      ],
    },
    {
      id: 'q2',
      assessment_id: 'a1111111-1111-1111-1111-111111111111',
      question_number: 2,
      max_marks: 5.0,
      co_tag: 'CO2',
      blooms_level: 'L4',
      text_prompt: 'Draw circuit diagram and calculate impedance.',
      rubric_criteria: [
        {
          id: 'c3',
          question_id: 'q2',
          criterion_order: 1,
          description: 'Circuit schematic diagram with inductors',
          marks: 5.0,
        },
      ],
    },
  ],
  segments: [
    {
      id: 'seg1',
      booklet_id: 'b1111111-1111-1111-1111-111111111111',
      question_id: 'q1',
      page_number: 1,
      bounding_box: { x: 0.15, y: 0.2, width: 0.7, height: 0.15 },
      extracted_text: 'Distance array initialized to infinity and source to 0.',
      diagram_detected: false,
      ocr_confidence: 0.95,
      provisional_judgments: [
        {
          id: 'pj1',
          segment_id: 'seg1',
          criterion_id: 'c1',
          suggested_marks: 2.0,
          confidence_score: 0.92,
          evidence_text: 'Distance array initialized to infinity and source to 0.',
          reasoning: 'Correct Dijkstra initialization pseudo-code.',
          requires_manual_review: false,
        },
      ],
    },
    {
      id: 'seg2',
      booklet_id: 'b1111111-1111-1111-1111-111111111111',
      question_id: 'q1',
      page_number: 2,
      bounding_box: { x: 0.1, y: 0.35, width: 0.8, height: 0.25 },
      extracted_text: 'While priority queue is not empty, pop u and relax all neighbors (u, v).',
      diagram_detected: false,
      ocr_confidence: 0.88,
      provisional_judgments: [
        {
          id: 'pj2',
          segment_id: 'seg2',
          criterion_id: 'c2',
          suggested_marks: 2.5,
          confidence_score: 0.85,
          evidence_text: 'While priority queue is not empty, pop u and relax all neighbors (u, v).',
          reasoning: 'Missing explicit decrease-key verification (-0.5).',
          requires_manual_review: false,
        },
      ],
    },
    {
      id: 'seg3',
      booklet_id: 'b1111111-1111-1111-1111-111111111111',
      question_id: 'q2',
      page_number: 3,
      bounding_box: { x: 0.1, y: 0.1, width: 0.8, height: 0.5 },
      extracted_text: 'Hand drawn RLC circuit schematic diagram',
      diagram_detected: true,
      ocr_confidence: 0.65,
      provisional_judgments: [
        {
          id: 'pj3',
          segment_id: 'seg3',
          criterion_id: 'c3',
          suggested_marks: 0.0,
          confidence_score: 0.4,
          evidence_text: 'Hand drawn RLC circuit schematic diagram',
          reasoning: 'Diagram detected requiring spatial verification.',
          requires_manual_review: true,
        },
      ],
    },
  ],
};

describe('SplitScreenWorkbench Component', () => {
  it('renders the 55% PDF canvas and 45% rubric card split layout', () => {
    render(<SplitScreenWorkbench initialData={mockEvaluationData} />);

    const main = screen.getByTestId('split-screen-workbench');
    expect(main).toBeInTheDocument();

    const pdfPane = screen.getByTestId('pdf-pane-55');
    expect(pdfPane).toBeInTheDocument();
    expect(pdfPane).toHaveStyle({ width: '55%' });

    const rubricPane = screen.getByTestId('rubric-pane-45');
    expect(rubricPane).toBeInTheDocument();
    expect(rubricPane).toHaveStyle({ width: '45%' });

    // Header info present
    expect(screen.getByText('Roll: 21CS042')).toBeInTheDocument();
    expect(screen.getByText('CS201 Data Structures & Algorithms Mid-Term')).toBeInTheDocument();

    // Verify amber provisional AI score badge rendering and styling
    const provisionalBadge = screen.getByTestId('badge-provisional-1');
    expect(provisionalBadge).toBeInTheDocument();
    expect(provisionalBadge).toHaveTextContent('2 / 2');
    expect(provisionalBadge).toHaveClass('border-dashed', 'border-[#D97706]', 'bg-[#451A03]', 'text-[#FBBF24]');
    expect(provisionalBadge).not.toHaveClass('bg-[#064E3B]', 'border-[#059669]');
  });

  it('clicking AI evidence quote highlights sky-blue bounding box on scanned PDF', () => {
    render(<SplitScreenWorkbench initialData={mockEvaluationData} />);

    // Initially on page 1, no highlight
    expect(screen.queryByTestId('bounding-box-highlight')).not.toBeInTheDocument();

    // Click on Criterion 1 evidence quote
    const evidenceBtn = screen.getByTestId('btn-highlight-evidence-1');
    expect(evidenceBtn).toBeInTheDocument();
    fireEvent.click(evidenceBtn);

    // Bounding box overlay is rendered
    const highlightBox = screen.getByTestId('bounding-box-highlight');
    expect(highlightBox).toBeInTheDocument();

    // Sky-blue styling match: background rgba(56, 189, 248, 0.25) and border 1px solid rgb(56, 189, 248)
    expect(highlightBox).toHaveStyle({
      backgroundColor: 'rgba(56, 189, 248, 0.25)',
      border: '1px solid #38BDF8',
      left: '15%',
      top: '20%',
      width: '70%',
      height: '15%',
    });
  });

  it('clicking evidence located on a different page automatically navigates to that page and highlights', () => {
    render(<SplitScreenWorkbench initialData={mockEvaluationData} />);

    // Starts on Page 1
    expect(screen.getByTestId('page-indicator')).toHaveTextContent('Page 1 of 4');

    // Click on Criterion 2 evidence which is located on Page 2
    const evidenceBtn2 = screen.getByTestId('btn-highlight-evidence-2');
    fireEvent.click(evidenceBtn2);

    // Viewport auto-navigates to Page 2
    expect(screen.getByTestId('page-indicator')).toHaveTextContent('Page 2 of 4');

    // Bounding box is displayed for Page 2
    const highlightBox = screen.getByTestId('bounding-box-highlight');
    expect(highlightBox).toBeInTheDocument();
    expect(highlightBox).toHaveStyle({
      left: '10%',
      top: '35%',
      width: '80%',
      height: '25%',
    });
  });

  it('executes zoom and pan interactions with sub-100ms response time', () => {
    render(<SplitScreenWorkbench initialData={mockEvaluationData} />);

    const zoomIndicator = screen.getByTestId('zoom-level-indicator');
    expect(zoomIndicator).toHaveTextContent('100%');

    const transformLayer = screen.getByTestId('transform-layer');
    expect(transformLayer).toHaveStyle({
      transform: 'translate3d(0px, 0px, 0px) scale(1)',
    });

    // Sub-100ms Zoom In
    const zoomInBtn = screen.getByTestId('btn-zoom-in');
    const startZoom = performance.now();
    fireEvent.click(zoomInBtn);
    const zoomDuration = performance.now() - startZoom;

    expect(zoomDuration).toBeLessThan(100);
    expect(zoomIndicator).toHaveTextContent('120%');
    expect(transformLayer).toHaveStyle({
      transform: 'translate3d(0px, 0px, 0px) scale(1.2)',
    });

    // Sub-100ms Zoom Out
    const zoomOutBtn = screen.getByTestId('btn-zoom-out');
    fireEvent.click(zoomOutBtn);
    expect(zoomIndicator).toHaveTextContent('100%');

    // Sub-100ms Fit to Width
    const fitWidthBtn = screen.getByTestId('btn-fit-width');
    fireEvent.click(fitWidthBtn);
    expect(zoomIndicator).toHaveTextContent('125%');

    // Sub-100ms Reset
    const resetBtn = screen.getByTestId('btn-reset-zoom');
    fireEvent.click(resetBtn);
    expect(zoomIndicator).toHaveTextContent('100%');
    expect(transformLayer).toHaveStyle({
      transform: 'translate3d(0px, 0px, 0px) scale(1)',
    });

    // Sub-100ms Mouse Drag Pan
    const canvasContainer = screen.getByTestId('canvas-container');
    const startPan = performance.now();
    fireEvent.mouseDown(canvasContainer, { clientX: 200, clientY: 200, button: 0 });
    fireEvent.mouseMove(canvasContainer, { clientX: 250, clientY: 280 });
    fireEvent.mouseUp(canvasContainer);
    const panDuration = performance.now() - startPan;

    expect(panDuration).toBeLessThan(100);
    expect(transformLayer).toHaveStyle({
      transform: 'translate3d(50px, 80px, 0px) scale(1)',
    });
  });

  it('renders crimson diagram uncertainty caution badge when diagram is detected', () => {
    render(<SplitScreenWorkbench initialData={mockEvaluationData} />);

    // Switch to Question 2 (Circuit Diagram)
    const tabQ2 = screen.getByTestId('tab-question-2');
    fireEvent.click(tabQ2);

    // Verify spatial verification caution pill is rendered and score is unassigned prompt
    const cautionPill = screen.getByTestId('diagram-uncertainty-pill');
    expect(cautionPill).toBeInTheDocument();
    expect(cautionPill).toHaveTextContent('[Spatial Verification Required] - Diagram Detected');

    const unassignedBadge = screen.getByTestId('badge-provisional-1');
    expect(unassignedBadge).toHaveTextContent('Unassigned / 5');
  });

  it('handles page stepper navigation boundary controls correctly', () => {
    render(<SplitScreenWorkbench initialData={mockEvaluationData} />);

    const prevBtn = screen.getByTestId('btn-prev-page');
    const nextBtn = screen.getByTestId('btn-next-page');

    // On page 1: prev button is disabled
    expect(prevBtn).toBeDisabled();
    expect(nextBtn).toBeEnabled();

    // Advance to page 2
    fireEvent.click(nextBtn);
    expect(screen.getByTestId('page-indicator')).toHaveTextContent('Page 2 of 4');
    expect(prevBtn).toBeEnabled();

    // Advance to page 4
    fireEvent.click(nextBtn);
    fireEvent.click(nextBtn);
    expect(screen.getByTestId('page-indicator')).toHaveTextContent('Page 4 of 4');
    expect(nextBtn).toBeDisabled();
  });

  it('shows loading state when fetching evaluation data over API', async () => {
    // Return never-resolving promise so component stays in loading state during assertion
    vi.spyOn(globalThis, 'fetch').mockImplementationOnce(() => new Promise(() => {}));

    render(<SplitScreenWorkbench bookletId="b1111111-1111-1111-1111-111111111111" />);
    expect(screen.getByTestId('workbench-loading')).toBeInTheDocument();
    expect(screen.getByText('Loading Evaluation Workbench...')).toBeInTheDocument();
  });

  it('renders error state on API failure with retry button', async () => {
    // Mock global fetch returning 403
    vi.spyOn(globalThis, 'fetch').mockImplementationOnce(() =>
      Promise.resolve({
        ok: false,
        status: 403,
        json: () => Promise.resolve({ detail: 'Cross-tenant access forbidden' }),
      } as any)
    );

    render(<SplitScreenWorkbench bookletId="b-invalid" />);

    await waitFor(() => {
      expect(screen.getByTestId('workbench-error')).toBeInTheDocument();
    });

    expect(screen.getByText('Cross-tenant access forbidden')).toBeInTheDocument();
    expect(screen.getByText('Retry Connection')).toBeInTheDocument();
  });

  it('supports touch pan gestures with sub-100ms response time', () => {
    render(<SplitScreenWorkbench initialData={mockEvaluationData} />);

    const canvasContainer = screen.getByTestId('canvas-container');
    const transformLayer = screen.getByTestId('transform-layer');

    const startTouch = performance.now();
    fireEvent.touchStart(canvasContainer, {
      touches: [{ clientX: 100, clientY: 100 }],
    });
    fireEvent.touchMove(canvasContainer, {
      touches: [{ clientX: 130, clientY: 160 }],
    });
    fireEvent.touchEnd(canvasContainer);
    const touchDuration = performance.now() - startTouch;

    expect(touchDuration).toBeLessThan(100);
    expect(transformLayer).toHaveStyle({
      transform: 'translate3d(30px, 60px, 0px) scale(1)',
    });
  });

  it('safely handles non-finite bounding box coordinates without throwing', () => {
    const corruptData: BookletEvaluationData = {
      ...mockEvaluationData,
      segments: [
        {
          ...mockEvaluationData.segments[0],
          bounding_box: { x: NaN, y: -5, width: 2, height: NaN },
        },
      ],
    };

    render(<SplitScreenWorkbench initialData={corruptData} />);
    const evidenceBtn = screen.getByTestId('btn-highlight-evidence-1');
    fireEvent.click(evidenceBtn);

    const highlightBox = screen.getByTestId('bounding-box-highlight');
    expect(highlightBox).toBeInTheDocument();
    expect(highlightBox).toHaveStyle({
      left: '0%',
      top: '0%',
      width: '100%',
      height: '0%',
    });
  });

  it('handles evidence click with null or undefined bounding box without breaking viewport', () => {
    const dataWithoutBox: BookletEvaluationData = {
      ...mockEvaluationData,
      segments: [
        {
          ...mockEvaluationData.segments[0],
          bounding_box: null as any,
        },
      ],
    };

    render(<SplitScreenWorkbench initialData={dataWithoutBox} />);
    const evidenceBtn = screen.getByTestId('btn-highlight-evidence-1');
    fireEvent.click(evidenceBtn);

    // Viewport remains intact, no bounding box rendered, note is visible
    expect(screen.queryByTestId('bounding-box-highlight')).not.toBeInTheDocument();
    expect(screen.getByTestId('no-bounding-box-note')).toHaveTextContent(
      'Spatial coordinates unavailable'
    );
  });

  it('single-key mark override (0-9) immediately updates score, swaps badge to emerald Approved, and deterministically recalculates total', () => {
    const onOverrideMark = vi.fn();
    render(
      <SplitScreenWorkbench
        initialData={mockEvaluationData}
        onOverrideMark={onOverrideMark}
      />
    );

    // Initial total score is 4.5 / 30 pts (c1=2.0, c2=2.5, c3=0)
    expect(screen.getByTestId('total-awarded-score')).toHaveTextContent('4.5 / 30 pts');

    // Initially Criterion 1 is provisional
    const provBadge = screen.getByTestId('badge-provisional-1');
    expect(provBadge).toBeInTheDocument();
    expect(screen.queryByTestId('badge-approved-1')).not.toBeInTheDocument();

    // Criterion 1 is active by default. Press '1' to override score to 1.0
    fireEvent.keyDown(window, { key: '1' });

    // Badge swaps to solid emerald Approved
    const approvedBadge = screen.getByTestId('badge-approved-1');
    expect(approvedBadge).toBeInTheDocument();
    expect(approvedBadge).toHaveTextContent('Approved');
    expect(approvedBadge).toHaveTextContent('1 / 2');
    expect(approvedBadge).toHaveClass('bg-[#064E3B]', 'border-[#059669]', 'text-[#34D399]');

    // Total score deterministically updates immediately: 1.0 + 2.5 = 3.5
    expect(screen.getByTestId('total-awarded-score')).toHaveTextContent('3.5 / 30 pts');

    // Sibling criterion 2 in multi-criterion question remains provisional
    expect(screen.getByTestId('badge-provisional-2')).toBeInTheDocument();
    expect(screen.queryByTestId('badge-approved-2')).not.toBeInTheDocument();

    // Callback invoked
    expect(onOverrideMark).toHaveBeenCalledWith('q1', 3.5, 'c1');
  });

  it('spacebar approves booklet and transitions all badges to emerald Approved', () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    const onApproveBooklet = vi.fn();
    render(
      <SplitScreenWorkbench
        initialData={mockEvaluationData}
        onApproveBooklet={onApproveBooklet}
      />
    );

    // Header badge is initially Provisional
    expect(screen.getByTestId('badge-provisional-header')).toBeInTheDocument();
    expect(screen.queryByTestId('badge-approved-header')).not.toBeInTheDocument();

    // Press Spacebar to approve booklet
    fireEvent.keyDown(window, { key: ' ' });

    // Header badge transitions to emerald Approved
    const headerApproved = screen.getByTestId('badge-approved-header');
    expect(headerApproved).toBeInTheDocument();
    expect(headerApproved).toHaveTextContent('Approved');
    expect(headerApproved).toHaveClass('bg-[#064E3B]', 'border-[#059669]', 'text-[#34D399]');

    // Criterion badges also transition to Approved
    expect(screen.getByTestId('badge-approved-1')).toBeInTheDocument();
    expect(screen.getByTestId('badge-approved-2')).toBeInTheDocument();

    expect(onApproveBooklet).toHaveBeenCalled();
  });

  it('Tab and Shift+Tab cycle active criteria with focus ring', () => {
    render(<SplitScreenWorkbench initialData={mockEvaluationData} />);

    // Initially Criterion 1 is active with focus ring (#2563EB)
    const card1 = screen.getByTestId('criterion-card-1');
    expect(card1).toHaveClass('ring-[#2563EB]');

    // Press Tab to advance to Criterion 2
    fireEvent.keyDown(window, { key: 'Tab' });
    const card2 = screen.getByTestId('criterion-card-2');
    expect(card2).toHaveClass('ring-[#2563EB]');
    expect(card1).not.toHaveClass('ring-[#2563EB]');

    // Press Tab again to advance to Question 2 (Criterion 1 of Q2, testid criterion-card-1 on tab 2)
    fireEvent.keyDown(window, { key: 'Tab' });
    // Active question tab switched to Q2
    expect(screen.getByTestId('tab-question-2')).toHaveAttribute('aria-selected', 'true');

    // Press Shift+Tab to cycle back to Q1 Criterion 2
    fireEvent.keyDown(window, { key: 'Tab', shiftKey: true });
    expect(screen.getByTestId('tab-question-1')).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByTestId('criterion-card-2')).toHaveClass('ring-[#2563EB]');
  });

  it('stepper buttons and score input update marks and clamp invalid values', () => {
    render(<SplitScreenWorkbench initialData={mockEvaluationData} />);

    // Decrement Criterion 1 by 0.5 (initial is 2.0 -> 1.5)
    const decBtn = screen.getByTestId('btn-decrement-1');
    fireEvent.click(decBtn);

    expect(screen.getByTestId('input-criterion-score-1')).toHaveValue(1.5);
    expect(screen.getByTestId('badge-approved-1')).toHaveTextContent('Approved: 1.5 / 2');

    // Increment Criterion 1 by 0.5 (1.5 -> 2.0)
    const incBtn = screen.getByTestId('btn-increment-1');
    fireEvent.click(incBtn);
    expect(screen.getByTestId('input-criterion-score-1')).toHaveValue(2.0);

    // Increment beyond max marks (2.0 max) clamps at 2.0
    fireEvent.click(incBtn);
    expect(screen.getByTestId('input-criterion-score-1')).toHaveValue(2.0);

    // Direct input with invalid out-of-range value triggers validation error
    const input = screen.getByTestId('input-criterion-score-1');
    fireEvent.change(input, { target: { value: '10' } });
    expect(screen.getByTestId('input-error-1')).toHaveTextContent('Score must be between 0 and 2');
    expect(input).toHaveClass('border-[#DC2626]');
  });

  it('Right and Left arrow keys trigger booklet navigation callbacks', () => {
    const onNavigateBooklet = vi.fn();
    render(
      <SplitScreenWorkbench
        initialData={mockEvaluationData}
        onNavigateBooklet={onNavigateBooklet}
      />
    );

    fireEvent.keyDown(window, { key: 'ArrowRight' });
    expect(onNavigateBooklet).toHaveBeenCalledWith('next');

    fireEvent.keyDown(window, { key: 'ArrowLeft' });
    expect(onNavigateBooklet).toHaveBeenCalledWith('prev');
  });

  it('ignores global key shortcuts when typing inside an input element', () => {
    const onApproveBooklet = vi.fn();
    const onOverrideMark = vi.fn();
    render(
      <SplitScreenWorkbench
        initialData={mockEvaluationData}
        onApproveBooklet={onApproveBooklet}
        onOverrideMark={onOverrideMark}
      />
    );

    const input = screen.getByTestId('input-criterion-score-1');
    input.focus();

    // Press Space inside input
    fireEvent.keyDown(input, { key: ' ' });
    expect(onApproveBooklet).not.toHaveBeenCalled();

    // Press number inside input
    fireEvent.keyDown(input, { key: '3' });
    expect(onOverrideMark).not.toHaveBeenCalled();
  });

  it('clicking Approve Booklet button approves booklet and transitions badges', () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    const onApproveBooklet = vi.fn();
    render(
      <SplitScreenWorkbench
        initialData={mockEvaluationData}
        onApproveBooklet={onApproveBooklet}
      />
    );

    const approveBtn = screen.getByTestId('btn-approve-booklet');
    fireEvent.click(approveBtn);

    expect(onApproveBooklet).toHaveBeenCalled();
    expect(screen.getByTestId('badge-approved-header')).toHaveTextContent('Approved');
  });

  it('prompts teacher before approval when unassigned diagram is present and aborts if dismissed', () => {
    const confirmSpy = vi.spyOn(window, 'confirm').mockReturnValue(false);
    const onApproveBooklet = vi.fn();
    render(
      <SplitScreenWorkbench
        initialData={mockEvaluationData}
        onApproveBooklet={onApproveBooklet}
      />
    );

    fireEvent.keyDown(window, { key: ' ' });

    expect(confirmSpy).toHaveBeenCalledWith(
      expect.stringContaining('Spatial verification required')
    );
    expect(onApproveBooklet).not.toHaveBeenCalled();
    expect(screen.getByTestId('badge-provisional-header')).toBeInTheDocument();
  });

  it('+ and - keyboard shortcuts increment and decrement active criterion score', () => {
    const onOverrideMark = vi.fn();
    render(
      <SplitScreenWorkbench
        initialData={mockEvaluationData}
        onOverrideMark={onOverrideMark}
      />
    );

    // Initial score for c1 is 2.0 (provisional) out of 2.0 max, c2 is 2.5
    // Press '-' to decrement active criterion c1 to 1.5 (total = 1.5 + 2.5 = 4.0)
    fireEvent.keyDown(window, { key: '-' });
    expect(onOverrideMark).toHaveBeenCalledWith('q1', 4.0, 'c1');

    // Press '+' to increment back to 2.0 (total = 2.0 + 2.5 = 4.5)
    fireEvent.keyDown(window, { key: '+' });
    expect(onOverrideMark).toHaveBeenCalledWith('q1', 4.5, 'c1');
  });

  it('ignores shortcuts when browser modifier keys (Ctrl/Meta/Alt) are pressed', () => {
    const onOverrideMark = vi.fn();
    const onApproveBooklet = vi.fn();
    const onNavigateBooklet = vi.fn();
    render(
      <SplitScreenWorkbench
        initialData={mockEvaluationData}
        onOverrideMark={onOverrideMark}
        onApproveBooklet={onApproveBooklet}
        onNavigateBooklet={onNavigateBooklet}
      />
    );

    // Ctrl+0 or Meta+0 should not trigger score override
    fireEvent.keyDown(window, { key: '0', ctrlKey: true });
    expect(onOverrideMark).not.toHaveBeenCalled();

    // Meta+Space should not trigger approval
    fireEvent.keyDown(window, { key: ' ', metaKey: true });
    expect(onApproveBooklet).not.toHaveBeenCalled();

    // Alt+ArrowRight should not navigate booklet
    fireEvent.keyDown(window, { key: 'ArrowRight', altKey: true });
    expect(onNavigateBooklet).not.toHaveBeenCalled();
  });

  it('switching question tab resets active criterion focus to the first criterion of selected question', () => {
    const onOverrideMark = vi.fn();
    render(
      <SplitScreenWorkbench
        initialData={mockEvaluationData}
        onOverrideMark={onOverrideMark}
      />
    );

    // Click Question 2 tab
    const tabQ2 = screen.getByTestId('tab-question-2');
    fireEvent.click(tabQ2);

    // Question 2 only has criterion c3 (order 1 in Q2)
    const critCard = screen.getByTestId('criterion-card-1');
    expect(critCard).toHaveClass('ring-2', 'ring-[#2563EB]');

    // Press '4' to override Question 2 score
    fireEvent.keyDown(window, { key: '4' });
    expect(onOverrideMark).toHaveBeenCalledWith('q2', 4, 'c3');
  });
});
