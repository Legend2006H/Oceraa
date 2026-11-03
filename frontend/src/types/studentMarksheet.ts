import { StudentInquirySummary } from './inquiry';

export interface StudentApprovedMark {
  id: string;
  booklet_id: string;
  question_id: string;
  final_score: number | string;
  teacher_feedback?: string | null;
  approved_at: string;
  evaluator_name?: string | null;
}

export interface StudentQuestionMark {
  question_id: string;
  question_number: number;
  max_marks: number | string;
  co_tag: string;
  blooms_level: string;
  text_prompt?: string | null;
  approved_mark?: StudentApprovedMark | null;
  inquiry?: StudentInquirySummary | null;
}

export interface StudentBookletDetail {
  id: string;
  assessment_id: string;
  page_count: number;
  presigned_pdf_url: string;
  triage_status: string;
  created_at: string;
}

export interface StudentAssessmentSummary {
  id: string;
  course_id: string;
  title: string;
  total_marks: number | string;
  status: string;
  published_at?: string | null;
  total_obtained_marks: number | string;
  percentage: number | string;
}

export interface StudentInfo {
  id: string;
  full_name: string;
  roll_number?: string | null;
  email: string;
}

export interface StudentMarksheetResponse {
  booklet: StudentBookletDetail;
  assessment: StudentAssessmentSummary;
  student: StudentInfo;
  questions: StudentQuestionMark[];
}
