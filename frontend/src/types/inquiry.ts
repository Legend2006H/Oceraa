export type InquiryStatus = 'OPEN' | 'RESOLVED' | 'DISMISSED';

export interface StudentInquirySummary {
  id: string;
  status: InquiryStatus;
  student_note: string;
  teacher_response?: string | null;
  created_at: string;
  resolved_at?: string | null;
}

export interface InquiryRead {
  id: string;
  approved_mark_id: string;
  student_id: string;
  student_note: string;
  status: InquiryStatus;
  teacher_response?: string | null;
  resolved_at?: string | null;
  created_at: string;

  // Student metadata
  student_name?: string | null;
  student_roll_number?: string | null;
  student_email?: string | null;

  // Question metadata
  question_id?: string | null;
  question_number?: number | null;
  max_marks?: number | string | null;
  current_score?: number | string | null;
  teacher_feedback?: string | null;

  // Assessment metadata
  assessment_id?: string | null;
  assessment_title?: string | null;
}

export interface InquiryCreateRequest {
  approved_mark_id: string;
  student_note: string;
}

export interface InquiryAcceptRequest {
  new_score: number;
  teacher_response?: string;
}

export interface InquiryDismissRequest {
  teacher_response: string;
}
