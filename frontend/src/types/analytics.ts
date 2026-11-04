export type DifficultyCategory = 'EASY' | 'MEDIUM' | 'HARD' | 'NOT_EVALUATED';

export interface DeductionTheme {
  criterion_id?: string | null;
  criterion_description: string;
  affected_student_count: number;
  cohort_percentage: number;
  average_mark_loss: number;
  sanitized_reason_summary: string;
}

export interface QuestionAnalytics {
  question_id: string;
  question_number: number;
  max_marks: number;
  co_tag: string;
  blooms_level: string;
  average_score: number;
  difficulty_index: number;
  difficulty_category: DifficultyCategory;
  deduction_rate: number;
  deduction_themes: DeductionTheme[];
}

export interface CohortAlert {
  severity: string; // 'WARNING' | 'CRITICAL' | 'INFO'
  question_number: number;
  criterion_description?: string | null;
  cohort_percentage: number;
  message: string;
}

export interface AssessmentAnalyticsResponse {
  assessment_id: string;
  assessment_title: string;
  course_id?: string | null;
  course_code?: string | null;
  total_marks: number;
  total_students_evaluated: number;
  average_score: number;
  difficulty_category: DifficultyCategory;
  questions: QuestionAnalytics[];
  cohort_alerts: CohortAlert[];
}
