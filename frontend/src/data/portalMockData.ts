import { BookletEvaluationData } from '../types/evaluation';
import { mockEvaluationData } from './mockBookletData';

export interface CourseData {
  id: string;
  code: string;
  name: string;
  department: string;
  academic_year: string;
  semester: string;
  enrolled_students_count: number;
  assessments_count: number;
}

export interface StudentRosterItem {
  id: string;
  roll_number: string;
  name: string;
  email: string;
  semester?: number;
  section?: string;
  status?: 'ACTIVE' | 'DROPPED';
  phone?: string;
}

export interface RubricCriterionItem {
  id: string;
  description: string;
  max_points: number;
  co_tag: 'CO1' | 'CO2' | 'CO3' | 'CO4' | 'CO5';
  blooms_level: 'L1' | 'L2' | 'L3' | 'L4' | 'L5';
  scoring_guidance: string;
}

export interface RubricQuestionItem {
  id: string;
  question_number: number;
  prompt: string;
  max_marks: number;
  co_tag: 'CO1' | 'CO2' | 'CO3' | 'CO4' | 'CO5';
  blooms_level: 'L1' | 'L2' | 'L3' | 'L4' | 'L5';
  criteria: RubricCriterionItem[];
}

export interface AssessmentItem {
  id: string;
  course_id: string;
  course_code: string;
  title: string;
  type: 'MID_TERM' | 'FINAL' | 'QUIZ' | 'ASSIGNMENT';
  total_marks: number;
  duration_minutes: number;
  status: 'DRAFT' | 'READY_FOR_EVAL' | 'EVALUATING' | 'COMPLETED' | 'GRADING' | 'REVIEW_READY' | 'PUBLISHED';
  total_booklets: number;
  evaluated_count: number;
  approved_count: number;
  questions: RubricQuestionItem[];
}

export interface BookletQueueItem {
  id: string;
  assessment_id: string;
  student_id: string;
  roll_number: string;
  student_name: string;
  page_count: number;
  scan_source: 'BATCH_PDF' | 'MOBILE_SCAN' | 'FLATBED';
  ocr_confidence: number;
  status: 'READY_FOR_REVIEW' | 'EVALUATED' | 'APPROVED' | 'PROCESSING';
  total_score: number;
  max_score: number;
  flags: string[];
  submitted_at: string;
  evaluation_data: BookletEvaluationData;
}

export const INITIAL_COURSES: CourseData[] = [
  {
    id: 'ca000001-0000-0000-0000-000000000001',
    code: 'CS201',
    name: 'Data Structures & Algorithms',
    department: 'Computer Science & Engineering',
    academic_year: '2026-2027',
    semester: 'Fall Semester',
    enrolled_students_count: 4,
    assessments_count: 1,
  },
  {
    id: 'c2222222-2222-2222-2222-222222222222',
    code: 'CS302',
    name: 'Computer Networks & Security',
    department: 'Computer Science & Engineering',
    academic_year: '2026-2027',
    semester: 'Fall Semester',
    enrolled_students_count: 58,
    assessments_count: 1,
  },
  {
    id: 'c3333333-3333-3333-3333-333333333333',
    code: 'EE101',
    name: 'Basic Electrical & Electronic Engineering',
    department: 'Electrical Engineering',
    academic_year: '2026-2027',
    semester: 'Fall Semester',
    enrolled_students_count: 72,
    assessments_count: 1,
  },
];

export const INITIAL_ROSTER: StudentRosterItem[] = [
  { id: 'c0000001-0000-0000-0000-000000000001', roll_number: '21CS042', name: 'Amit Patel', email: 'amit.patel@apex.edu', semester: 5, section: 'A', status: 'ACTIVE' },
  { id: 'c0000002-0000-0000-0000-000000000002', roll_number: '21CS058', name: 'Priya Sharma', email: 'priya.sharma@apex.edu', semester: 5, section: 'A', status: 'ACTIVE' },
  { id: 'c0000003-0000-0000-0000-000000000003', roll_number: '21CS019', name: 'Rahul Verma', email: 'rahul.verma@apex.edu', semester: 5, section: 'A', status: 'ACTIVE' },
  { id: 'c0000004-0000-0000-0000-000000000004', roll_number: '21CS003', name: 'Ananya Roy', email: 'ananya.roy@apex.edu', semester: 5, section: 'A', status: 'ACTIVE' },
];

export const INITIAL_ASSESSMENT: AssessmentItem = {
  id: 'aa000001-0000-0000-0000-000000000001',
  course_id: 'ca000001-0000-0000-0000-000000000001',
  course_code: 'CS201',
  title: 'CS201 Data Structures & Algorithms Mid-Term',
  type: 'MID_TERM',
  total_marks: 10.0,
  duration_minutes: 90,
  status: 'EVALUATING',
  total_booklets: 4,
  evaluated_count: 4,
  approved_count: 2,
  questions: [
    {
      id: 'da000001-0000-0000-0000-000000000001',
      question_number: 1,
      prompt: 'Implement Dijkstra\'s Single Source Shortest Path Algorithm using an Adjacency Matrix and Min-Heap. Provide step-by-step trace and analyze time complexity.',
      max_marks: 5.0,
      co_tag: 'CO3',
      blooms_level: 'L3',
      criteria: [
        {
          id: 'ea000001-0000-0000-0000-000000000001',
          description: 'Data structures initialization: distance array, visited set and priority queue setup',
          max_points: 2.0,
          co_tag: 'CO3',
          blooms_level: 'L3',
          scoring_guidance: 'Award 2.0 for complete initialization with vertex zero setting.',
        },
        {
          id: 'ea000002-0000-0000-0000-000000000002',
          description: 'Relaxation logic: correct condition for distance update and queue push',
          max_points: 3.0,
          co_tag: 'CO3',
          blooms_level: 'L3',
          scoring_guidance: 'Award 3.0 for while(!pq.empty) loop with relaxation check.',
        },
      ],
    },
    {
      id: 'da000002-0000-0000-0000-000000000002',
      question_number: 2,
      prompt: 'Explain the concept of AVL Trees and describe how single (LL/RR) and double (LR/RL) rotations maintain height balance after insertion.',
      max_marks: 5.0,
      co_tag: 'CO2',
      blooms_level: 'L2',
      criteria: [
        {
          id: 'ea000003-0000-0000-0000-000000000003',
          description: 'Mathematical balance factor formula: BF = height(left) - height(right)',
          max_points: 2.0,
          co_tag: 'CO2',
          blooms_level: 'L2',
          scoring_guidance: 'Award 2.0 for precise definition and allowed balance range.',
        },
        {
          id: 'ea000004-0000-0000-0000-000000000004',
          description: 'Rotation diagrams illustrating single right rotation (LL) and double rotation (LR)',
          max_points: 3.0,
          co_tag: 'CO2',
          blooms_level: 'L4',
          scoring_guidance: 'Award 3.0 for accurate diagram showing pivot node and subtree re-attachment.',
        },
      ],
    },
  ],
};

export const createBookletEvaluationForStudent = (
  bookletId: string,
  rollNumber: string,
  studentName: string,
  isApproved: boolean = false
): BookletEvaluationData => {
  return {
    booklet: {
      id: bookletId,
      assessment_id: 'aa000001-0000-0000-0000-000000000001',
      student_id: `c0000001-0000-0000-0000-000000000001`,
      roll_number_detected: rollNumber,
      student_name: studentName,
      original_pdf_s3_key: `scans/${rollNumber}_midterm.pdf`,
      presigned_pdf_url: `/api/v1/storage/scans/${rollNumber}_midterm.pdf`,
      page_count: 2,
      triage_status: isApproved ? 'APPROVED' : 'READY',
    },
    assessment: {
      id: 'aa000001-0000-0000-0000-000000000001',
      course_id: 'ca000001-0000-0000-0000-000000000001',
      title: 'CS201 Data Structures & Algorithms Mid-Term',
      total_marks: 10.0,
      status: isApproved ? 'COMPLETED' : 'GRADING',
    },
    questions: mockEvaluationData.questions,
    segments: mockEvaluationData.segments,
    approved_marks: isApproved
      ? [
          {
            id: `am1-${bookletId}`,
            booklet_id: bookletId,
            question_id: 'da000001-0000-0000-0000-000000000001',
            evaluator_id: 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
            final_score: 4.5,
            teacher_feedback: 'Well solved with Dijkstra pseudo-code.',
            approved_at: '2026-11-04T10:00:00Z',
            evaluator_name: 'Prof. Ramesh Sharma',
          },
          {
            id: `am2-${bookletId}`,
            booklet_id: bookletId,
            question_id: 'da000002-0000-0000-0000-000000000002',
            evaluator_id: 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb',
            final_score: 4.0,
            teacher_feedback: 'Accurate AVL diagram.',
            approved_at: '2026-11-04T10:05:00Z',
            evaluator_name: 'Prof. Ramesh Sharma',
          },
        ]
      : [],
  };
};

export const INITIAL_BOOKLETS: BookletQueueItem[] = [
  {
    id: 'ba000001-0000-0000-0000-000000000001',
    assessment_id: 'aa000001-0000-0000-0000-000000000001',
    student_id: 'c0000001-0000-0000-0000-000000000001',
    roll_number: '21CS042',
    student_name: 'Amit Patel',
    page_count: 2,
    scan_source: 'BATCH_PDF',
    ocr_confidence: 96.4,
    status: 'READY_FOR_REVIEW',
    total_score: 4.5,
    max_score: 10.0,
    flags: ['Diagram Region Flagged'],
    submitted_at: '2026-11-04 09:15',
    evaluation_data: {
      ...mockEvaluationData,
      booklet: {
        ...mockEvaluationData.booklet,
        id: 'ba000001-0000-0000-0000-000000000001',
        assessment_id: 'aa000001-0000-0000-0000-000000000001',
        roll_number_detected: '21CS042',
        student_name: 'Amit Patel',
        presigned_pdf_url: '/api/v1/storage/scans/21CS042_midterm.pdf',
        page_count: 2,
      },
    },
  },
  {
    id: 'ba000002-0000-0000-0000-000000000002',
    assessment_id: 'aa000001-0000-0000-0000-000000000001',
    student_id: 'c0000002-0000-0000-0000-000000000002',
    roll_number: '21CS058',
    student_name: 'Priya Sharma',
    page_count: 2,
    scan_source: 'MOBILE_SCAN',
    ocr_confidence: 94.2,
    status: 'APPROVED',
    total_score: 8.5,
    max_score: 10.0,
    flags: ['Clean'],
    submitted_at: '2026-11-04 09:22',
    evaluation_data: createBookletEvaluationForStudent(
      'ba000002-0000-0000-0000-000000000002',
      '21CS058',
      'Priya Sharma',
      true
    ),
  },
  {
    id: 'ba000003-0000-0000-0000-000000000003',
    assessment_id: 'aa000001-0000-0000-0000-000000000001',
    student_id: 'c0000003-0000-0000-0000-000000000003',
    roll_number: '21CS019',
    student_name: 'Rahul Verma',
    page_count: 2,
    scan_source: 'BATCH_PDF',
    ocr_confidence: 91.8,
    status: 'READY_FOR_REVIEW',
    total_score: 4.0,
    max_score: 10.0,
    flags: ['Arithmetic Clamped'],
    submitted_at: '2026-11-04 09:30',
    evaluation_data: createBookletEvaluationForStudent(
      'ba000003-0000-0000-0000-000000000003',
      '21CS019',
      'Rahul Verma',
      false
    ),
  },
  {
    id: 'ba000004-0000-0000-0000-000000000004',
    assessment_id: 'aa000001-0000-0000-0000-000000000001',
    student_id: 'c0000004-0000-0000-0000-000000000004',
    roll_number: '21CS003',
    student_name: 'Ananya Roy',
    page_count: 2,
    scan_source: 'FLATBED',
    ocr_confidence: 98.1,
    status: 'APPROVED',
    total_score: 8.5,
    max_score: 10.0,
    flags: ['Clean'],
    submitted_at: '2026-11-04 09:35',
    evaluation_data: createBookletEvaluationForStudent(
      'ba000004-0000-0000-0000-000000000004',
      '21CS003',
      'Ananya Roy',
      true
    ),
  },
];
