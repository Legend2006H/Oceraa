export interface BoundingBox {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface ProvisionalJudgment {
  id: string;
  segment_id: string;
  criterion_id: string;
  suggested_marks: number | string;
  confidence_score: number | string;
  evidence_text: string;
  reasoning: string;
  requires_manual_review: boolean;
  created_at?: string;
  awarded_marks?: number | string;
  confidence?: number | string;
  evidence_quote?: string;
}

export interface ExtractedSegment {
  id: string;
  booklet_id: string;
  question_id: string;
  page_number: number;
  bounding_box?: BoundingBox | null;
  extracted_text?: string | null;
  diagram_detected: boolean;
  ocr_confidence?: number | string | null;
  created_at?: string;
  provisional_judgments: ProvisionalJudgment[];
}

export interface RubricCriteria {
  id: string;
  question_id: string;
  criterion_order: number;
  description: string;
  marks: number | string;
  accepted_alternatives?: string | null;
}

export interface Question {
  id: string;
  assessment_id: string;
  question_number: number;
  max_marks: number | string;
  co_tag: string;
  blooms_level: string;
  text_prompt?: string | null;
  rubric_criteria: RubricCriteria[];
}

export interface BookletDetail {
  id: string;
  assessment_id: string;
  student_id?: string | null;
  roll_number_detected?: string | null;
  original_pdf_s3_key: string;
  presigned_pdf_url: string;
  page_count: number;
  triage_status: string;
  created_at?: string;
  student_name?: string | null;
}

export interface AssessmentSummary {
  id: string;
  course_id: string;
  title: string;
  total_marks: number | string;
  status: string;
}

export interface MarkRevisionAudit {
  id: string;
  approved_mark_id: string;
  modifier_id: string;
  previous_score?: number | string | null;
  new_score: number | string;
  change_reason: string;
  timestamp: string;
  modifier_name?: string | null;
}

export interface ApprovedMark {
  id: string;
  booklet_id: string;
  question_id: string;
  evaluator_id: string;
  final_score: number | string;
  teacher_feedback?: string | null;
  approved_at: string;
  evaluator_name?: string | null;
  revision_audits?: MarkRevisionAudit[];
}

export interface BookletEvaluationData {
  booklet: BookletDetail;
  assessment: AssessmentSummary;
  questions: Question[];
  segments: ExtractedSegment[];
  approved_marks?: ApprovedMark[];
}

export interface HighlightTarget {
  page_number: number;
  bounding_box: BoundingBox;
  evidence_text?: string;
  criterion_id?: string;
  segment_id?: string;
}
