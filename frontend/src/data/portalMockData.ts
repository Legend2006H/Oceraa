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
  semester: number;
  section: string;
  status: 'ACTIVE' | 'DROPPED';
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
  status: 'DRAFT' | 'READY_FOR_EVAL' | 'EVALUATING' | 'COMPLETED';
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
    id: 'c1111111-1111-1111-1111-111111111111',
    code: 'CS201',
    name: 'Data Structures & Algorithms',
    department: 'Computer Science & Engineering',
    academic_year: '2026-2027',
    semester: 'Fall Semester',
    enrolled_students_count: 64,
    assessments_count: 2,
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
  { id: 's1', roll_number: '21CS042', name: 'Amit Patel', email: 'amit.patel@college.edu', semester: 5, section: 'A', status: 'ACTIVE' },
  { id: 's2', roll_number: '21CS058', name: 'Priya Sharma', email: 'priya.s@college.edu', semester: 5, section: 'A', status: 'ACTIVE' },
  { id: 's3', roll_number: '21CS019', name: 'Rahul Verma', email: 'rahul.v@college.edu', semester: 5, section: 'A', status: 'ACTIVE' },
  { id: 's4', roll_number: '21CS003', name: 'Ananya Roy', email: 'ananya.r@college.edu', semester: 5, section: 'A', status: 'ACTIVE' },
  { id: 's5', roll_number: '21CS077', name: 'Vikram Singh', email: 'vikram.s@college.edu', semester: 5, section: 'B', status: 'ACTIVE' },
  { id: 's6', roll_number: '21CS089', name: 'Deepika Nair', email: 'deepika.n@college.edu', semester: 5, section: 'B', status: 'ACTIVE' },
  { id: 's7', roll_number: '21CS012', name: 'Aditya Kulkarni', email: 'aditya.k@college.edu', semester: 5, section: 'A', status: 'ACTIVE' },
  { id: 's8', roll_number: '21CS034', name: 'Sneha Deshmukh', email: 'sneha.d@college.edu', semester: 5, section: 'A', status: 'ACTIVE' },
];

export const INITIAL_ASSESSMENT: AssessmentItem = {
  id: 'a1111111-1111-1111-1111-111111111111',
  course_id: 'c1111111-1111-1111-1111-111111111111',
  course_code: 'CS201',
  title: 'CS201 Data Structures & Algorithms Mid-Term',
  type: 'MID_TERM',
  total_marks: 30.0,
  duration_minutes: 90,
  status: 'EVALUATING',
  total_booklets: 64,
  evaluated_count: 64,
  approved_count: 61,
  questions: [
    {
      id: 'q1',
      question_number: 1,
      prompt: 'Explain Dijkstra algorithm with pseudo-code and analyze its time complexity using min-heap priority queue.',
      max_marks: 5.0,
      co_tag: 'CO3',
      blooms_level: 'L3',
      criteria: [
        {
          id: 'c1',
          description: 'Initialization of distance array (dist[s]=0, dist[v]=inf) and min-priority queue insertion',
          max_points: 2.0,
          co_tag: 'CO3',
          blooms_level: 'L3',
          scoring_guidance: 'Award 2.0 for complete initialization with vertex zero setting.',
        },
        {
          id: 'c2',
          description: 'Priority queue relaxation loop logic and neighbor distance update check',
          max_points: 3.0,
          co_tag: 'CO3',
          blooms_level: 'L3',
          scoring_guidance: 'Award 3.0 for while(!pq.empty) loop with relaxation check.',
        },
      ],
    },
    {
      id: 'q2',
      question_number: 2,
      prompt: 'Define AVL tree balance factor. Draw rotations for Left-Left (LL) and Left-Right (LR) imbalance cases.',
      max_marks: 5.0,
      co_tag: 'CO2',
      blooms_level: 'L4',
      criteria: [
        {
          id: 'c3',
          description: 'Mathematical balance factor formula: BF = height(left) - height(right)',
          max_points: 2.0,
          co_tag: 'CO2',
          blooms_level: 'L2',
          scoring_guidance: 'Award 2.0 for precise definition and allowed balance range.',
        },
        {
          id: 'c4',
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
      assessment_id: 'a1111111-1111-1111-1111-111111111111',
      student_id: `s-${rollNumber}`,
      roll_number_detected: rollNumber,
      student_name: studentName,
      original_pdf_s3_key: `scans/${rollNumber}_midterm.pdf`,
      presigned_pdf_url: `https://example.com/scans/${rollNumber}.pdf`,
      page_count: 4,
      triage_status: isApproved ? 'APPROVED' : 'READY',
    },
    assessment: {
      id: 'a1111111-1111-1111-1111-111111111111',
      course_id: 'c1111111-1111-1111-1111-111111111111',
      title: 'CS201 Data Structures & Algorithms Mid-Term',
      total_marks: 30.0,
      status: isApproved ? 'COMPLETED' : 'GRADING',
    },
    questions: mockEvaluationData.questions,
    segments: mockEvaluationData.segments,
    approved_marks: isApproved
      ? [
          {
            id: `am1-${bookletId}`,
            booklet_id: bookletId,
            question_id: 'q1',
            evaluator_id: 'prof-sharma',
            final_score: 4.5,
            teacher_feedback: 'Well solved with Dijkstra pseudo-code.',
            approved_at: '2026-11-04T10:00:00Z',
            evaluator_name: 'Prof. Sharma',
          },
          {
            id: `am2-${bookletId}`,
            booklet_id: bookletId,
            question_id: 'q2',
            evaluator_id: 'prof-sharma',
            final_score: 4.0,
            teacher_feedback: 'Accurate AVL diagram.',
            approved_at: '2026-11-04T10:05:00Z',
            evaluator_name: 'Prof. Sharma',
          },
        ]
      : [],
  };
};

export const INITIAL_BOOKLETS: BookletQueueItem[] = [
  {
    id: 'b1111111-1111-1111-1111-111111111111',
    assessment_id: 'a1111111-1111-1111-1111-111111111111',
    student_id: 's1',
    roll_number: '21CS042',
    student_name: 'Amit Patel',
    page_count: 4,
    scan_source: 'BATCH_PDF',
    ocr_confidence: 96.4,
    status: 'READY_FOR_REVIEW',
    total_score: 4.5,
    max_score: 10.0,
    flags: ['Diagram Region Flagged'],
    submitted_at: '2026-11-04 09:15',
    evaluation_data: mockEvaluationData,
  },
  {
    id: 'b2222222-2222-2222-2222-222222222222',
    assessment_id: 'a1111111-1111-1111-1111-111111111111',
    student_id: 's2',
    roll_number: '21CS058',
    student_name: 'Priya Sharma',
    page_count: 4,
    scan_source: 'MOBILE_SCAN',
    ocr_confidence: 94.2,
    status: 'APPROVED',
    total_score: 8.5,
    max_score: 10.0,
    flags: ['Clean'],
    submitted_at: '2026-11-04 09:22',
    evaluation_data: createBookletEvaluationForStudent(
      'b2222222-2222-2222-2222-222222222222',
      '21CS058',
      'Priya Sharma',
      true
    ),
  },
  {
    id: 'b3333333-3333-3333-3333-333333333333',
    assessment_id: 'a1111111-1111-1111-1111-111111111111',
    student_id: 's3',
    roll_number: '21CS019',
    student_name: 'Rahul Verma',
    page_count: 4,
    scan_source: 'BATCH_PDF',
    ocr_confidence: 91.8,
    status: 'READY_FOR_REVIEW',
    total_score: 4.0,
    max_score: 10.0,
    flags: ['Arithmetic Clamped'],
    submitted_at: '2026-11-04 09:30',
    evaluation_data: createBookletEvaluationForStudent(
      'b3333333-3333-3333-3333-333333333333',
      '21CS019',
      'Rahul Verma',
      false
    ),
  },
  {
    id: 'b4444444-4444-4444-4444-444444444444',
    assessment_id: 'a1111111-1111-1111-1111-111111111111',
    student_id: 's4',
    roll_number: '21CS003',
    student_name: 'Ananya Roy',
    page_count: 4,
    scan_source: 'FLATBED',
    ocr_confidence: 98.1,
    status: 'APPROVED',
    total_score: 8.5,
    max_score: 10.0,
    flags: ['Clean'],
    submitted_at: '2026-11-04 09:35',
    evaluation_data: createBookletEvaluationForStudent(
      'b4444444-4444-4444-4444-444444444444',
      '21CS003',
      'Ananya Roy',
      true
    ),
  },
];
