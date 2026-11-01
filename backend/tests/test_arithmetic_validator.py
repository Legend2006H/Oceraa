import json
import logging
import uuid
from decimal import Decimal
import pytest

from app.evaluation import (
    ArithmeticValidator,
    ClampedMarkResult,
    InvalidMarkError,
    QuestionChunkEvaluator,
    ReviewFlagResult,
    calculate_total_marks,
    clamp_marks,
    evaluate_review_flags,
    to_decimal,
    validate_and_clamp_marks,
)
from app.evaluation.provider import MockLLMProvider
from app.models.assessment import Assessment, AssessmentStatus, Question, RubricCriteria
from app.models.booklet import Booklet, TriageStatus
from app.models.course import Course
from app.models.evaluation import ExtractedSegment, ProvisionalJudgment
from app.models.user import User, UserRole
from app.schemas.booklet import BookletRead
from app.schemas.evaluation import ChunkEvaluationPayload


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def eval_course(db_session, test_institution, teacher_user) -> Course:
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        code="MATH201",
        name="Discrete Mathematics",
        description="Discrete structures and algorithms",
    )
    db_session.add(course)
    db_session.flush()
    return course


@pytest.fixture
def eval_assessment(db_session, eval_course, teacher_user) -> Assessment:
    assessment = Assessment(
        id=uuid.uuid4(),
        course_id=eval_course.id,
        teacher_id=teacher_user.id,
        title="Midterm Examination",
        total_marks=Decimal("100.00"),
        status=AssessmentStatus.PUBLISHED.value,
    )
    db_session.add(assessment)
    db_session.flush()
    return assessment


@pytest.fixture
def eval_question(db_session, eval_assessment) -> Question:
    question = Question(
        id=uuid.uuid4(),
        assessment_id=eval_assessment.id,
        question_number=1,
        max_marks=Decimal("5.00"),
        text_prompt="State the Master Theorem and describe how divide and conquer recurrence relations are solved.",
        blooms_level="L3",
        co_tag="CO1",
    )
    db_session.add(question)
    db_session.flush()

    c1 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=question.id,
        criterion_order=1,
        description="States recurrence relation formula T(n) = aT(n/b) + f(n)",
        marks=Decimal("2.50"),
        accepted_alternatives="Accepted standard Master Theorem form",
    )
    c2 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=question.id,
        criterion_order=2,
        description="Correctly analyzes complexity bounds for asymptotic cases",
        marks=Decimal("2.50"),
    )
    db_session.add_all([c1, c2])
    db_session.flush()
    db_session.refresh(question)
    return question


@pytest.fixture
def eval_booklet(db_session, eval_assessment, student_user) -> Booklet:
    booklet = Booklet(
        id=uuid.uuid4(),
        assessment_id=eval_assessment.id,
        student_id=student_user.id,
        roll_number_detected="CS-2026-042",
        original_pdf_s3_key="scans/2026/discrete/booklet_042.pdf",
        page_count=3,
        triage_status=TriageStatus.READY.value,
    )
    db_session.add(booklet)
    db_session.flush()
    db_session.refresh(booklet)
    return booklet


# ---------------------------------------------------------------------------
# Unit Tests: to_decimal conversion
# ---------------------------------------------------------------------------

def test_to_decimal_basic_types():
    assert to_decimal(2) == Decimal("2.00")
    assert to_decimal(2.5) == Decimal("2.50")
    assert to_decimal("1.75") == Decimal("1.75")
    assert to_decimal(Decimal("3.1415")) == Decimal("3.14")
    assert to_decimal(Decimal("3.1415"), quantize=False) == Decimal("3.1415")


def test_to_decimal_string_whitespace():
    assert to_decimal("  4.25  ") == Decimal("4.25")
    assert to_decimal("\n0.50\t") == Decimal("0.50")


def test_to_decimal_empty_and_none_non_strict():
    assert to_decimal(None) == Decimal("0.00")
    assert to_decimal("") == Decimal("0.00")
    assert to_decimal("   ") == Decimal("0.00")
    assert to_decimal("invalid") == Decimal("0.00")


def test_to_decimal_strict_mode():
    with pytest.raises(InvalidMarkError, match="cannot be None"):
        to_decimal(None, strict=True)

    with pytest.raises(InvalidMarkError, match="Empty mark string"):
        to_decimal("", strict=True)

    with pytest.raises(InvalidMarkError, match="Invalid numeric string"):
        to_decimal("not-a-number", strict=True)

    with pytest.raises(InvalidMarkError, match="Invalid float"):
        to_decimal(float("nan"), strict=True)

    with pytest.raises(InvalidMarkError, match="Invalid float"):
        to_decimal(float("inf"), strict=True)

    with pytest.raises(InvalidMarkError, match="NaN mark value"):
        to_decimal(Decimal("NaN"), strict=True)

    with pytest.raises(InvalidMarkError, match="Infinite mark value"):
        to_decimal(Decimal("Infinity"), strict=True)

    with pytest.raises(InvalidMarkError, match="Boolean value"):
        to_decimal(True, strict=True)

    with pytest.raises(InvalidMarkError, match="Boolean value"):
        to_decimal(False, strict=True)


def test_to_decimal_bool_and_nan_safe_non_strict():
    assert to_decimal(True) == Decimal("0.00")
    assert to_decimal(False) == Decimal("0.00")
    assert to_decimal("NaN") == Decimal("0.00")
    assert to_decimal(Decimal("NaN")) == Decimal("0.00")
    assert to_decimal("Infinity") == Decimal("0.00")
    assert to_decimal(Decimal("Infinity")) == Decimal("0.00")


def test_to_decimal_unwrapping_clamped_result():
    clamped = ClampedMarkResult(clamped_marks=Decimal("2.25"), was_clamped=True)
    assert to_decimal(clamped) == Decimal("2.25")


# ---------------------------------------------------------------------------
# Unit Tests: Clamping & Boundary Validation
# ---------------------------------------------------------------------------

def test_marks_within_bounds():
    """Scenario 1: marks = 2.0, max_marks = 2.5 -> Decimal('2.00'), clamped = False"""
    result = clamp_marks(marks=2.0, max_marks=2.5)
    assert result.clamped_marks == Decimal("2.00")
    assert result.was_clamped is False
    assert result.clamped is False
    assert result.message is None

    # Verify tuple unpacking
    val, clamped, msg = result
    assert val == Decimal("2.00")
    assert clamped is False
    assert msg is None


def test_marks_exceed_max_clamping_and_integrity_warning(caplog):
    """Scenario 2: marks = 3.5, max_marks = 2.5 -> Decimal('2.50'), clamped = True, logs integrity warning"""
    with caplog.at_level(logging.WARNING):
        result = validate_and_clamp_marks(marks=3.5, max_marks=2.5)

    assert result.clamped_marks == Decimal("2.50")
    assert result.was_clamped is True
    assert result.clamped is True
    assert "exceed maximum allowable" in result.message
    assert any("Integrity warning" in record.message for record in caplog.records)


def test_negative_marks_clamping_and_integrity_warning(caplog):
    """Scenario 3: marks = -1.0, max_marks = 2.5 -> Decimal('0.00'), clamped = True, logs integrity warning"""
    with caplog.at_level(logging.WARNING):
        result = clamp_marks(marks=-1.0, max_marks=2.5)

    assert result.clamped_marks == Decimal("0.00")
    assert result.was_clamped is True
    assert result.clamped is True
    assert "below minimum allowable" in result.message
    assert any("Integrity warning" in record.message for record in caplog.records)


def test_exact_precision_string_float_conversion():
    """Scenario 4: marks = '1.75', max_marks = '2.50' -> Decimal('1.75') without float artifacts"""
    result = clamp_marks(marks="1.75", max_marks="2.50")
    assert result.clamped_marks == Decimal("1.75")
    assert result.was_clamped is False


def test_clamped_mark_result_properties_and_indexing():
    res = ClampedMarkResult(clamped_marks=Decimal("2.50"), was_clamped=True, message="Test clamp")
    assert res.mark == Decimal("2.50")
    assert res.marks == Decimal("2.50")
    assert res.clamped is True
    assert res[0] == Decimal("2.50")
    assert res[1] is True
    assert res[2] == "Test clamp"


def test_clamp_marks_positive_negative_infinity_and_nan(caplog):
    # Positive infinity clamped to max_marks
    with caplog.at_level(logging.WARNING):
        res_pos = clamp_marks(float("inf"), max_marks=Decimal("3.00"))
    assert res_pos.clamped_marks == Decimal("3.00")
    assert res_pos.was_clamped is True
    assert "exceed maximum allowable" in res_pos.message
    assert any("exceed criterion max marks" in r.message for r in caplog.records)

    # Negative infinity clamped to min_marks
    caplog.clear()
    with caplog.at_level(logging.WARNING):
        res_neg = clamp_marks(Decimal("-Infinity"), max_marks=Decimal("3.00"))
    assert res_neg.clamped_marks == Decimal("0.00")
    assert res_neg.was_clamped is True
    assert "below minimum allowable" in res_neg.message
    assert any("below minimum allowable" in r.message for r in caplog.records)

    # NaN clamped to min_marks
    caplog.clear()
    with caplog.at_level(logging.WARNING):
        res_nan = clamp_marks("NaN", max_marks=Decimal("3.00"))
    assert res_nan.clamped_marks == Decimal("0.00")
    assert res_nan.was_clamped is True
    assert "invalid" in res_nan.message
    assert any("is not a valid number" in r.message for r in caplog.records)


def test_review_flag_result_hashable():
    res1 = ReviewFlagResult(requires_manual_review=True, audit_reason="Reason", diagram_flag=True, audit_reasons=("Reason",))
    res2 = ReviewFlagResult(requires_manual_review=True, audit_reason="Reason", diagram_flag=True, audit_reasons=("Reason",))
    flag_set = {res1, res2}
    assert len(flag_set) == 1
    assert hash(res1) == hash(res2)


def test_min_marks_greater_than_max_marks_raises():
    with pytest.raises(ValueError, match="cannot exceed max_marks"):
        clamp_marks(marks=2.0, max_marks=1.0, min_marks=3.0)


# ---------------------------------------------------------------------------
# Unit Tests: Total Score Summation (No Float Drift)
# ---------------------------------------------------------------------------

def test_calculate_total_marks_exact_decimal_arithmetic():
    """Scenario 5: [Decimal('1.1'), Decimal('2.2')] -> Decimal('3.30') with exact arithmetic"""
    criteria_marks = [Decimal("1.1"), Decimal("2.2")]
    total = calculate_total_marks(criteria_marks)
    assert total == Decimal("3.30")


def test_calculate_total_marks_prevents_ieee754_drift():
    """In standard float, 0.1 + 0.2 = 0.30000000000000004. Decimal must give exact 0.30"""
    float_list = [0.1, 0.2]
    total = calculate_total_marks(float_list)
    assert total == Decimal("0.30")

    # Multi-component summation
    components = ["1.15", 2.35, Decimal("0.50"), 1]
    assert calculate_total_marks(components) == Decimal("5.00")


def test_calculate_total_marks_empty_list():
    assert calculate_total_marks([]) == Decimal("0.00")


# ---------------------------------------------------------------------------
# Unit Tests: Review Flags Evaluation (Diagram & OCR Fallbacks)
# ---------------------------------------------------------------------------

def test_hand_drawn_diagram_detected_flags_manual_review():
    """Scenario 6: diagram_detected = True -> requires_manual_review = True with spatial audit note"""
    res = evaluate_review_flags(diagram_detected=True, ocr_confidence=Decimal("0.95"))
    assert res.requires_manual_review is True
    assert bool(res) is True
    assert res.diagram_flag is True
    assert res.ocr_flag is False
    assert "Hand-drawn diagram detected" in res.audit_reason
    assert "Spatial verification required" in res.audit_reason

    # Tuple unpacking
    req, reason = res
    assert req is True
    assert "Spatial" in reason


def test_low_ocr_confidence_ratio_flags_manual_review():
    """Scenario 7a: ocr_confidence = Decimal('0.65') < 0.70 -> requires_manual_review = True"""
    res = evaluate_review_flags(diagram_detected=False, ocr_confidence=Decimal("0.65"))
    assert res.requires_manual_review is True
    assert res.ocr_flag is True
    assert res.diagram_flag is False
    assert "Low OCR confidence" in res.audit_reason
    assert "65.0%" in res.audit_reason


def test_low_ocr_confidence_percentage_flags_manual_review():
    """Scenario 7b: ocr_confidence = 65.0 (< 70.0%) -> requires_manual_review = True"""
    res = evaluate_review_flags(diagram_detected=False, ocr_confidence=65.0)
    assert res.requires_manual_review is True
    assert res.ocr_flag is True
    assert "Low OCR confidence" in res.audit_reason
    assert "65.0%" in res.audit_reason


def test_high_ocr_confidence_no_diagram_no_fallback_flag():
    """Scenario 8: ocr_confidence >= 0.70 and diagram_detected = False -> requires_manual_review = False"""
    res_ratio = evaluate_review_flags(diagram_detected=False, ocr_confidence=Decimal("0.85"))
    assert res_ratio.requires_manual_review is False
    assert bool(res_ratio) is False
    assert res_ratio.audit_reason is None

    res_pct = evaluate_review_flags(diagram_detected=False, ocr_confidence=85.0)
    assert res_pct.requires_manual_review is False
    assert res_pct.audit_reason is None

    res_exact_thresh = evaluate_review_flags(diagram_detected=False, ocr_confidence=Decimal("0.70"))
    assert res_exact_thresh.requires_manual_review is False


def test_both_diagram_and_low_ocr_flagged():
    """Both diagram detected and low OCR confidence combined"""
    res = evaluate_review_flags(diagram_detected=True, ocr_confidence=0.55)
    assert res.requires_manual_review is True
    assert res.diagram_flag is True
    assert res.ocr_flag is True
    assert "Hand-drawn diagram detected" in res.audit_reason
    assert "Low OCR confidence" in res.audit_reason
    assert len(res.audit_reasons) == 2


def test_invalid_ocr_confidence_flags_manual_review():
    res = evaluate_review_flags(diagram_detected=False, ocr_confidence="corrupted-val")
    assert res.requires_manual_review is True
    assert res.ocr_flag is True
    assert "Invalid or unparseable OCR confidence" in res.audit_reason


# ---------------------------------------------------------------------------
# Integration Tests: QuestionChunkEvaluator with Clamping & Review Flags
# ---------------------------------------------------------------------------

def test_evaluator_clamps_excessive_marks_and_logs_warning(db_session, eval_booklet, eval_question, caplog):
    """
    Acceptance Criteria 1: Raw mark greater than criterion.max_marks is clamped to max_marks,
    flagged as clamped, and logs an integrity warning.
    """
    c1, c2 = eval_question.rubric_criteria
    student_text = "Master theorem is T(n) = aT(n/b) + f(n). Complexity bounds solved."

    # LLM awards 4.5 marks for c1 which has max_marks = 2.50
    mock_llm = MockLLMProvider(
        default_response={
            "provisional_judgments": [
                {
                    "criterion_id": str(c1.id),
                    "awarded_marks": 4.50,
                    "confidence": 0.95,
                    "evidence_quote": "Master theorem is T(n) = aT(n/b) + f(n)",
                    "reasoning": "Complete recurrence formula.",
                },
                {
                    "criterion_id": str(c2.id),
                    "awarded_marks": 2.50,
                    "confidence": 0.90,
                    "evidence_quote": "Complexity bounds solved",
                    "reasoning": "Asymptotic analysis complete.",
                },
            ]
        }
    )

    evaluator = QuestionChunkEvaluator(db=db_session, llm_provider=mock_llm)
    with caplog.at_level(logging.WARNING):
        segment = evaluator.evaluate_chunk(
            booklet=eval_booklet,
            question=eval_question,
            extracted_text=student_text,
            diagram_detected=False,
            ocr_confidence=Decimal("0.90"),
        )

    j1 = (
        db_session.query(ProvisionalJudgment)
        .filter(ProvisionalJudgment.segment_id == segment.id, ProvisionalJudgment.criterion_id == c1.id)
        .one()
    )
    # Verified: clamped strictly to criterion max marks (2.50)
    assert j1.suggested_marks == Decimal("2.50")
    assert any("Integrity warning" in r.message and "exceed criterion max marks" in r.message for r in caplog.records)
    assert "[Audit: Awarded marks (4.50) exceed maximum allowable (2.50). Clamped to 2.50.]" in j1.reasoning


def test_evaluator_clamps_negative_marks_and_logs_warning(db_session, eval_booklet, eval_question, caplog):
    """
    Acceptance Criteria 2: Raw mark less than 0 is clamped to Decimal('0.00'),
    flagged as clamped, and logs an integrity warning.
    """
    c1, c2 = eval_question.rubric_criteria
    student_text = "Master theorem is T(n) = aT(n/b) + f(n). Complexity bounds solved."

    mock_llm = MockLLMProvider(
        default_response={
            "provisional_judgments": [
                {
                    "criterion_id": str(c1.id),
                    "awarded_marks": -2.00,
                    "confidence": 0.80,
                    "evidence_quote": "Master theorem is T(n) = aT(n/b) + f(n)",
                    "reasoning": "Recurrence formula provided but penalizing severely.",
                },
                {
                    "criterion_id": str(c2.id),
                    "awarded_marks": 2.00,
                    "confidence": 0.90,
                    "evidence_quote": "Complexity bounds solved",
                    "reasoning": "Asymptotic analysis complete.",
                },
            ]
        }
    )

    evaluator = QuestionChunkEvaluator(db=db_session, llm_provider=mock_llm)
    with caplog.at_level(logging.WARNING):
        segment = evaluator.evaluate_chunk(
            booklet=eval_booklet,
            question=eval_question,
            extracted_text=student_text,
            diagram_detected=False,
            ocr_confidence=Decimal("0.90"),
        )

    j1 = (
        db_session.query(ProvisionalJudgment)
        .filter(ProvisionalJudgment.segment_id == segment.id, ProvisionalJudgment.criterion_id == c1.id)
        .one()
    )
    # Verified: clamped strictly to 0.00
    assert j1.suggested_marks == Decimal("0.00")
    assert any("Integrity warning" in r.message and "below minimum allowable" in r.message for r in caplog.records)
    assert "[Audit: Awarded marks (-2.00) below minimum allowable (0.00). Clamped to 0.00.]" in j1.reasoning


def test_evaluator_diagram_detected_sets_manual_review_and_spatial_audit(db_session, eval_booklet, eval_question):
    """
    Acceptance Criteria 4: When diagram_detected is True, all provisional judgments
    have requires_manual_review = True and spatial review audit reasoning.
    """
    c1, c2 = eval_question.rubric_criteria
    student_text = "Master theorem formula: T(n) = aT(n/b) + f(n). Hand-drawn tree diagram illustrates recursion."

    mock_llm = MockLLMProvider(
        default_response={
            "provisional_judgments": [
                {
                    "criterion_id": str(c1.id),
                    "awarded_marks": 2.50,
                    "confidence": 0.95,
                    "evidence_quote": "Master theorem formula: T(n) = aT(n/b) + f(n)",
                    "reasoning": "Correct recurrence relation formula.",
                },
                {
                    "criterion_id": str(c2.id),
                    "awarded_marks": 2.50,
                    "confidence": 0.95,
                    "evidence_quote": "Hand-drawn tree diagram illustrates recursion",
                    "reasoning": "Recursion tree matches Master theorem cases.",
                },
            ]
        }
    )

    evaluator = QuestionChunkEvaluator(db=db_session, llm_provider=mock_llm)
    segment = evaluator.evaluate_chunk(
        booklet=eval_booklet,
        question=eval_question,
        extracted_text=student_text,
        diagram_detected=True,  # Diagram detected!
        ocr_confidence=Decimal("0.95"),
    )

    judgments = (
        db_session.query(ProvisionalJudgment)
        .filter(ProvisionalJudgment.segment_id == segment.id)
        .all()
    )
    assert len(judgments) == 2
    for j in judgments:
        assert j.requires_manual_review is True
        assert "Spatial verification required" in j.reasoning
        assert "Hand-drawn diagram detected" in j.reasoning


def test_evaluator_low_ocr_confidence_sets_manual_review_and_ocr_audit(db_session, eval_booklet, eval_question):
    """
    Acceptance Criteria 5: When ocr_confidence < 0.70 (or < 70.0%), all provisional judgments
    have requires_manual_review = True and OCR audit reasoning.
    """
    c1, c2 = eval_question.rubric_criteria
    student_text = "Master theorem is T(n) = aT(n/b) + f(n). Complexity bounds solved."

    mock_llm = MockLLMProvider(
        default_response={
            "provisional_judgments": [
                {
                    "criterion_id": str(c1.id),
                    "awarded_marks": 2.50,
                    "confidence": 0.90,
                    "evidence_quote": "Master theorem is T(n) = aT(n/b) + f(n)",
                    "reasoning": "Valid formula.",
                },
                {
                    "criterion_id": str(c2.id),
                    "awarded_marks": 2.50,
                    "confidence": 0.90,
                    "evidence_quote": "Complexity bounds solved",
                    "reasoning": "Valid asymptotic solution.",
                },
            ]
        }
    )

    evaluator = QuestionChunkEvaluator(db=db_session, llm_provider=mock_llm)
    segment = evaluator.evaluate_chunk(
        booklet=eval_booklet,
        question=eval_question,
        extracted_text=student_text,
        diagram_detected=False,
        ocr_confidence=Decimal("0.62"),  # 62% < 70% threshold
    )

    judgments = (
        db_session.query(ProvisionalJudgment)
        .filter(ProvisionalJudgment.segment_id == segment.id)
        .all()
    )
    assert len(judgments) == 2
    for j in judgments:
        assert j.requires_manual_review is True
        assert "Low OCR confidence" in j.reasoning
        assert "62.0%" in j.reasoning


def test_evaluator_high_ocr_confidence_no_diagram_retains_normal_verification(db_session, eval_booklet, eval_question):
    """
    Acceptance Criteria 6: When ocr_confidence >= 0.70 and diagram_detected = False,
    with valid quotes, requires_manual_review remains False.
    """
    c1, c2 = eval_question.rubric_criteria
    student_text = "Master theorem is T(n) = aT(n/b) + f(n). Complexity bounds solved."

    mock_llm = MockLLMProvider(
        default_response={
            "provisional_judgments": [
                {
                    "criterion_id": str(c1.id),
                    "awarded_marks": 2.50,
                    "confidence": 0.95,
                    "evidence_quote": "Master theorem is T(n) = aT(n/b) + f(n)",
                    "reasoning": "Valid formula.",
                },
                {
                    "criterion_id": str(c2.id),
                    "awarded_marks": 2.50,
                    "confidence": 0.95,
                    "evidence_quote": "Complexity bounds solved",
                    "reasoning": "Valid asymptotic solution.",
                },
            ]
        }
    )

    evaluator = QuestionChunkEvaluator(db=db_session, llm_provider=mock_llm)
    segment = evaluator.evaluate_chunk(
        booklet=eval_booklet,
        question=eval_question,
        extracted_text=student_text,
        diagram_detected=False,
        ocr_confidence=Decimal("0.85"),  # 85% >= 70%
    )

    judgments = (
        db_session.query(ProvisionalJudgment)
        .filter(ProvisionalJudgment.segment_id == segment.id)
        .all()
    )
    assert len(judgments) == 2
    for j in judgments:
        assert j.requires_manual_review is False


def test_empty_segment_persists_diagram_and_ocr_fallback_notes(db_session, eval_booklet, eval_question):
    """
    Empty segment input with diagram_detected=True and low OCR confidence
    correctly sets requires_manual_review = True and retains both fallback audit notes.
    """
    evaluator = QuestionChunkEvaluator(db=db_session)
    segment = evaluator.evaluate_chunk(
        booklet=eval_booklet,
        question=eval_question,
        extracted_text="",
        diagram_detected=True,
        ocr_confidence=Decimal("0.50"),
    )

    judgments = (
        db_session.query(ProvisionalJudgment)
        .filter(ProvisionalJudgment.segment_id == segment.id)
        .all()
    )
    assert len(judgments) == 2
    for j in judgments:
        assert j.requires_manual_review is True
        assert j.suggested_marks == Decimal("0.00")
        assert "No student answer text or image provided" in j.reasoning
        assert "Spatial verification required" in j.reasoning
        assert "Low OCR confidence" in j.reasoning


def test_validator_unwraps_suggested_and_awarded_marks(db_session, eval_booklet, eval_question):
    """
    Test that to_decimal and calculate_total_marks correctly unwrap
    suggested_marks and awarded_marks properties from model instances.
    """
    pj = ProvisionalJudgment(
        segment_id="dummy-seg",
        criterion_id="dummy-crit",
        suggested_marks=Decimal("3.50"),
        confidence_score=Decimal("0.95"),
        evidence_text="test",
        reasoning="test",
        requires_manual_review=False,
    )
    assert ArithmeticValidator.to_decimal(pj) == Decimal("3.50")
    total = ArithmeticValidator.calculate_total_marks([pj, Decimal("1.25")])
    assert total == Decimal("4.75")


def test_clamp_marks_strict_mode_rejects_inf_and_nan():
    """
    In strict mode, clamp_marks raises InvalidMarkError for NaN and Infinite inputs.
    """
    with pytest.raises(InvalidMarkError):
        ArithmeticValidator.clamp_marks(float("nan"), max_marks=5, strict=True)
    with pytest.raises(InvalidMarkError):
        ArithmeticValidator.clamp_marks(float("inf"), max_marks=5, strict=True)
    with pytest.raises(InvalidMarkError):
        ArithmeticValidator.clamp_marks("-inf", max_marks=5, strict=True)
    with pytest.raises(InvalidMarkError):
        ArithmeticValidator.clamp_marks("snan", max_marks=5, strict=True)


def test_len_emulation_on_result_dataclasses():
    """
    ClampedMarkResult and ReviewFlagResult support len() for sequence protocol compatibility.
    """
    clamped = ArithmeticValidator.clamp_marks(Decimal("2.0"), max_marks=5)
    assert len(clamped) == 3

    flags = ArithmeticValidator.evaluate_review_flags(diagram_detected=True)
    assert len(flags) == 2


def test_negative_zero_normalization():
    """
    Negative zero marks are normalized to Decimal('0.00') without negative sign.
    """
    res = ArithmeticValidator.clamp_marks(Decimal("-0.00"), max_marks=5)
    assert res.clamped_marks == Decimal("0.00")
    assert not res.clamped_marks.is_signed()


def test_chunk_evaluator_handles_malformed_ocr_and_nan_confidence(db_session, eval_booklet, eval_question):
    """
    QuestionChunkEvaluator handles invalid ocr_confidence and NaN confidence in LLM JSON
    without crashing or raising unhandled InvalidOperation.
    """
    mock_llm = MockLLMProvider(
        default_response={
            "provisional_judgments": [
                {
                    "criterion_id": str(eval_question.rubric_criteria[0].id),
                    "awarded_marks": 2.0,
                    "confidence": "NaN",
                    "evidence_quote": "Photosynthesis produces glucose",
                    "reasoning": "Valid explanation",
                    "requires_manual_review": False,
                }
            ]
        }
    )

    evaluator = QuestionChunkEvaluator(db=db_session, llm_provider=mock_llm)
    segment = evaluator.evaluate_chunk(
        booklet=eval_booklet,
        question=eval_question,
        extracted_text="Photosynthesis produces glucose and oxygen from carbon dioxide.",
        diagram_detected=False,
        ocr_confidence="corrupted-ocr-value",
    )

    assert segment is not None
    judgments = (
        db_session.query(ProvisionalJudgment)
        .filter(ProvisionalJudgment.segment_id == segment.id)
        .all()
    )
    assert len(judgments) == 2
    # The judgment with valid quote should still have OCR review flag because corrupted OCR triggers fallback review
    for j in judgments:
        assert j.requires_manual_review is True

