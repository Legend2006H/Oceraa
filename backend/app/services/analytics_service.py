import re
import uuid
from typing import Dict, List, Optional
from sqlalchemy.orm import Session, selectinload

from app.models.assessment import Assessment, Question
from app.models.booklet import Booklet, TriageStatus
from app.models.evaluation import ApprovedMark, ExtractedSegment, ProvisionalJudgment
from app.schemas.analytics import (
    AssessmentAnalyticsResponse,
    CohortAlertRead,
    DeductionThemeRead,
    DifficultyCategory,
    QuestionAnalyticsRead,
)


def sanitize_text(text: Optional[str]) -> str:
    if not text:
        return ""
    # Redact email addresses
    cleaned = re.sub(
        r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+",
        "[REDACTED_EMAIL]",
        text,
    )
    # Redact standard student roll numbers (e.g. CS-2026-001, 2026CS123)
    cleaned = re.sub(
        r"\b[A-Za-z]{2,4}[-_\s]?[0-9]{4}[-_\s]?[0-9]{3,4}\b",
        "[REDACTED_ROLL]",
        cleaned,
    )
    # Redact raw UUIDs (e.g. booklet IDs, user IDs)
    cleaned = re.sub(
        r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b",
        "[REDACTED_ID]",
        cleaned,
    )
    return cleaned.strip()


def compute_assessment_analytics(
    db: Session,
    assessment: Assessment,
) -> AssessmentAnalyticsResponse:
    """
    Computes cohort difficulty indices, averages, deduction rates, and clustered
    misconception deduction themes for an assessment. Strictly read-only and scrubbed of PII.
    """
    questions = sorted(assessment.questions, key=lambda q: q.question_number)

    # Fetch booklets with approved marks and segments/provisional judgments
    booklets = (
        db.query(Booklet)
        .options(
            selectinload(Booklet.approved_marks),
            selectinload(Booklet.extracted_segments).selectinload(
                ExtractedSegment.provisional_judgments
            ),
        )
        .filter(Booklet.assessment_id == assessment.id)
        .all()
    )

    # A booklet is considered evaluated if marked EVALUATED or has approved marks or provisional judgments
    evaluated_booklets = [
        b
        for b in booklets
        if b.triage_status == TriageStatus.EVALUATED.value
        or (b.approved_marks and len(b.approved_marks) > 0)
        or any(len(s.provisional_judgments) > 0 for s in (b.extracted_segments or []))
    ]

    total_evaluated = len(evaluated_booklets)

    course_code = assessment.course.code if assessment.course else None

    # Edge Case: Zero evaluated booklets
    if total_evaluated == 0:
        empty_questions: List[QuestionAnalyticsRead] = []
        for q in questions:
            empty_questions.append(
                QuestionAnalyticsRead(
                    question_id=q.id,
                    question_number=q.question_number,
                    max_marks=float(q.max_marks),
                    co_tag=str(q.co_tag),
                    blooms_level=str(q.blooms_level),
                    average_score=0.0,
                    difficulty_index=0.0,
                    difficulty_category=DifficultyCategory.NOT_EVALUATED,
                    deduction_rate=0.0,
                    deduction_themes=[],
                )
            )

        return AssessmentAnalyticsResponse(
            assessment_id=assessment.id,
            assessment_title=assessment.title,
            course_id=assessment.course_id,
            course_code=course_code,
            total_marks=float(assessment.total_marks),
            total_students_evaluated=0,
            average_score=0.0,
            difficulty_category=DifficultyCategory.NOT_EVALUATED,
            questions=empty_questions,
            cohort_alerts=[],
        )

    # Compute per-question statistics
    question_analytics_list: List[QuestionAnalyticsRead] = []
    cohort_alerts: List[CohortAlertRead] = []

    for q in questions:
        max_marks = float(q.max_marks)
        scores_by_booklet: Dict[uuid.UUID, float] = {}

        for b in evaluated_booklets:
            # Check approved mark first
            m = next((am for am in (b.approved_marks or []) if am.question_id == q.id), None)
            if m is not None:
                score = float(m.final_score)
            else:
                # Check provisional judgments for this question
                q_segs = [s for s in (b.extracted_segments or []) if s.question_id == q.id]
                pjs = [pj for s in q_segs for pj in (s.provisional_judgments or [])]
                if pjs:
                    score = float(sum(pj.suggested_marks for pj in pjs))
                else:
                    score = 0.0

            # Clamp between 0 and max_marks
            score = max(0.0, min(max_marks, score))
            scores_by_booklet[b.id] = score

        # Question Average Score
        q_avg_score = round(sum(scores_by_booklet.values()) / total_evaluated, 2)

        # Psychometric Difficulty Index: Facility value P = Average Score / Max Marks
        if max_marks > 0:
            difficulty_index = max(0.0, min(1.0, round(q_avg_score / max_marks, 4)))
        else:
            difficulty_index = 0.0

        if difficulty_index >= 0.70:
            diff_category = DifficultyCategory.EASY
        elif difficulty_index >= 0.40:
            diff_category = DifficultyCategory.MEDIUM
        else:
            diff_category = DifficultyCategory.HARD

        # Deduction Rate: (count of evaluated students scoring < max_marks / total evaluated) * 100
        students_with_loss = [
            b_id for b_id, s in scores_by_booklet.items() if s < (max_marks - 1e-6)
        ]
        deduction_count = len(students_with_loss)
        deduction_rate = round((deduction_count / total_evaluated) * 100.0, 2)

        # Clustered Deduction Themes from Rubric Criteria
        deduction_themes: List[DeductionThemeRead] = []
        rubric_criteria = sorted(q.rubric_criteria or [], key=lambda c: c.criterion_order)

        if rubric_criteria and deduction_count > 0:
            for c in rubric_criteria:
                c_max = float(c.marks)
                criterion_losses: List[float] = []

                for b in evaluated_booklets:
                    # Check provisional judgments for criterion
                    q_segs = [s for s in (b.extracted_segments or []) if s.question_id == q.id]
                    pjs = [pj for s in q_segs for pj in (s.provisional_judgments or []) if pj.criterion_id == c.id]
                    if pjs and scores_by_booklet.get(b.id, 0.0) < (max_marks - 1e-6):
                        awarded = float(sum(pj.suggested_marks for pj in pjs))
                        if awarded < (c_max - 1e-6):
                            loss = max(0.0, min(c_max - awarded, max_marks - scores_by_booklet[b.id]))
                            if loss > 0:
                                criterion_losses.append(loss)
                    else:
                        # Fallback: check teacher feedback mentioning criterion or single criterion
                        am = next((m for m in (b.approved_marks or []) if m.question_id == q.id), None)
                        if am and scores_by_booklet.get(b.id, 0.0) < (max_marks - 1e-6):
                            fb = (am.teacher_feedback or "").lower()
                            if c.description.lower() in fb:
                                loss = max(0.0, min(c_max, max_marks - scores_by_booklet[b.id]))
                                if loss > 0:
                                    criterion_losses.append(loss)
                            elif len(rubric_criteria) == 1:
                                loss = max(0.0, min(c_max, max_marks - scores_by_booklet[b.id]))
                                if loss > 0:
                                    criterion_losses.append(loss)

                if criterion_losses:
                    affected_count = len(criterion_losses)
                    cohort_pct = round((affected_count / total_evaluated) * 100.0, 1)
                    avg_loss = round(sum(criterion_losses) / affected_count, 2)
                    summary = sanitize_text(
                        f"{c.description}: average deduction of {avg_loss:.1f} marks across {affected_count} student{'s' if affected_count != 1 else ''}"
                    )
                    theme = DeductionThemeRead(
                        criterion_id=c.id,
                        criterion_description=c.description,
                        affected_student_count=affected_count,
                        cohort_percentage=cohort_pct,
                        average_mark_loss=avg_loss,
                        sanitized_reason_summary=summary,
                    )
                    deduction_themes.append(theme)

        # Fallback theme if students had deductions but no criterion-specific matches
        if deduction_count > 0 and len(deduction_themes) == 0:
            cohort_pct = round((deduction_count / total_evaluated) * 100.0, 1)
            losses = [max_marks - scores_by_booklet[b_id] for b_id in students_with_loss]
            avg_loss = round(sum(losses) / deduction_count, 2)
            deduction_themes.append(
                DeductionThemeRead(
                    criterion_id=None,
                    criterion_description="General Deductions",
                    affected_student_count=deduction_count,
                    cohort_percentage=cohort_pct,
                    average_mark_loss=avg_loss,
                    sanitized_reason_summary=f"General score deductions on Question {q.question_number}",
                )
            )

        # Generate Alerts for critical pain points
        # Alert when any criterion deduction theme impacts >= 30% of cohort
        alert_generated_for_q = False
        for theme in deduction_themes:
            if theme.cohort_percentage >= 30.0:
                pct_str = (
                    f"{int(theme.cohort_percentage)}%"
                    if theme.cohort_percentage.is_integer()
                    else f"{theme.cohort_percentage:.1f}%"
                )
                alert_msg = f"{pct_str} of students lost marks on Question {q.question_number} ({theme.criterion_description})"
                severity = "CRITICAL" if theme.cohort_percentage >= 50.0 else "WARNING"
                cohort_alerts.append(
                    CohortAlertRead(
                        severity=severity,
                        question_number=q.question_number,
                        criterion_description=theme.criterion_description,
                        cohort_percentage=theme.cohort_percentage,
                        message=alert_msg,
                    )
                )
                alert_generated_for_q = True

        # If deduction rate is high (>= 40%) and no criterion alert was triggered
        if not alert_generated_for_q and deduction_rate >= 40.0:
            pct_str = (
                f"{int(deduction_rate)}%"
                if deduction_rate.is_integer()
                else f"{deduction_rate:.1f}%"
            )
            alert_msg = f"{pct_str} of students lost marks on Question {q.question_number}"
            severity = "CRITICAL" if deduction_rate >= 50.0 else "WARNING"
            cohort_alerts.append(
                CohortAlertRead(
                    severity=severity,
                    question_number=q.question_number,
                    criterion_description=None,
                    cohort_percentage=deduction_rate,
                    message=alert_msg,
                )
            )

        q_analytics = QuestionAnalyticsRead(
            question_id=q.id,
            question_number=q.question_number,
            max_marks=max_marks,
            co_tag=str(q.co_tag),
            blooms_level=str(q.blooms_level),
            average_score=q_avg_score,
            difficulty_index=difficulty_index,
            difficulty_category=diff_category,
            deduction_rate=deduction_rate,
            deduction_themes=deduction_themes,
        )
        question_analytics_list.append(q_analytics)

    # Assessment overall metrics
    overall_avg_score = round(
        sum(qa.average_score for qa in question_analytics_list), 2
    )
    total_assessment_marks = float(assessment.total_marks)
    if total_assessment_marks > 0:
        overall_ratio = round(overall_avg_score / total_assessment_marks, 4)
    else:
        overall_ratio = 0.0

    if overall_ratio >= 0.70:
        overall_category = DifficultyCategory.EASY
    elif overall_ratio >= 0.40:
        overall_category = DifficultyCategory.MEDIUM
    else:
        overall_category = DifficultyCategory.HARD

    return AssessmentAnalyticsResponse(
        assessment_id=assessment.id,
        assessment_title=assessment.title,
        course_id=assessment.course_id,
        course_code=course_code,
        total_marks=total_assessment_marks,
        total_students_evaluated=total_evaluated,
        average_score=overall_avg_score,
        difficulty_category=overall_category,
        questions=question_analytics_list,
        cohort_alerts=cohort_alerts,
    )
