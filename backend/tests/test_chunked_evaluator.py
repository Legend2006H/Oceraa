import base64
from decimal import Decimal
from typing import Any, Dict
import uuid
import pytest
import pymupdf

from app.evaluation.chunked_evaluator import (
    QuestionChunkEvaluator,
    parse_llm_json_response,
)
from app.evaluation.pii import redact_pii_from_crop, strip_student_pii
from app.evaluation.provider import MockLLMProvider
from app.models.assessment import Assessment, AssessmentStatus, Question, RubricCriteria
from app.models.booklet import Booklet, TriageStatus
from app.models.course import Course
from app.models.evaluation import ExtractedSegment, ProvisionalJudgment
from app.models.user import User, UserRole
from app.schemas.booklet import BookletRead
from app.schemas.evaluation import (
    ChunkEvaluationPayload,
    CriterionEvaluationResult,
    ExtractedSegmentRead,
    LLMEvaluationResponse,
    ProvisionalJudgmentRead,
)
from tests.conftest import create_token_headers_for_user


@pytest.fixture
def eval_course(db_session, test_institution, teacher_user) -> Course:
    course = Course(
        id=uuid.uuid4(),
        institution_id=test_institution.id,
        instructor_id=teacher_user.id,
        code="CS401",
        name="Algorithms & Data Structures",
        description="Core Algorithms Course",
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
        title="Midterm Exam 2026",
        total_marks=Decimal("50.00"),
        status=AssessmentStatus.GRADING.value,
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
        co_tag="CO1",
        blooms_level="L3",
        text_prompt="Explain merge sort divide-and-conquer steps and derive its time complexity.",
    )
    db_session.add(question)
    db_session.flush()

    c1 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=question.id,
        criterion_order=1,
        description="Correctly explains divide, conquer, and combine steps",
        marks=Decimal("2.50"),
        accepted_alternatives="Splitting into halves and merging sorted subarrays",
    )
    c2 = RubricCriteria(
        id=uuid.uuid4(),
        question_id=question.id,
        criterion_order=2,
        description="Accurately derives O(n log n) recurrence relation",
        marks=Decimal("2.50"),
        accepted_alternatives="T(n) = 2T(n/2) + O(n)",
    )
    db_session.add(c1)
    db_session.add(c2)
    db_session.flush()
    db_session.refresh(question)
    return question


@pytest.fixture
def eval_booklet(db_session, eval_assessment, student_user) -> Booklet:
    booklet = Booklet(
        id=uuid.uuid4(),
        assessment_id=eval_assessment.id,
        student_id=student_user.id,
        roll_number_detected="CS-2026-001",
        original_pdf_s3_key="scans/2026/midterm/booklet_001.pdf",
        page_count=4,
        triage_status=TriageStatus.READY.value,
    )
    db_session.add(booklet)
    db_session.flush()
    db_session.refresh(booklet)
    return booklet


def create_sample_image_bytes(width: int = 100, height: int = 100) -> bytes:
    pix = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, width, height), False)
    pix.set_rect(pymupdf.IRect(0, 0, width, height), [200, 200, 200])
    return pix.tobytes("png")


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_standard_chunk_evaluation(db_session, eval_booklet, eval_question):
    """
    Standard chunk evaluation with question, 2 criteria, student answer text, and image crop.
    Verifies ExtractedSegment and ProvisionalJudgments persistence and quote validation.
    """
    c1, c2 = eval_question.rubric_criteria
    student_text = (
        "Merge sort divides the array into two halves, recursively sorts them, "
        "and merges the sorted halves. The recurrence is T(n) = 2T(n/2) + O(n), giving O(n log n)."
    )
    img_bytes = create_sample_image_bytes()

    mock_llm = MockLLMProvider(
        default_response={
            "provisional_judgments": [
                {
                    "criterion_id": str(c1.id),
                    "awarded_marks": 2.5,
                    "confidence": 0.95,
                    "evidence_quote": "divides the array into two halves, recursively sorts them, and merges",
                    "reasoning": "Accurately describes divide and conquer steps.",
                },
                {
                    "criterion_id": str(c2.id),
                    "awarded_marks": 2.5,
                    "confidence": 0.98,
                    "evidence_quote": "recurrence is T(n) = 2T(n/2) + O(n), giving O(n log n)",
                    "reasoning": "Exact recurrence relation and asymptotic bound provided.",
                },
            ]
        }
    )

    evaluator = QuestionChunkEvaluator(db=db_session, llm_provider=mock_llm)
    segment = evaluator.evaluate_chunk(
        booklet=eval_booklet,
        question=eval_question,
        extracted_text=student_text,
        page_number=2,
        bounding_box={"x": 0.1, "y": 0.2, "width": 0.8, "height": 0.4},
        image_crop=img_bytes,
        diagram_detected=False,
        ocr_confidence=Decimal("0.96"),
    )

    assert segment.id is not None
    assert segment.booklet_id == eval_booklet.id
    assert segment.question_id == eval_question.id
    assert segment.page_number == 2
    assert segment.bounding_box == {"x": 0.1, "y": 0.2, "width": 0.8, "height": 0.4}
    assert segment.ocr_confidence == Decimal("0.96")

    # Verify provisional judgments
    judgments = (
        db_session.query(ProvisionalJudgment)
        .filter(ProvisionalJudgment.segment_id == segment.id)
        .order_by(ProvisionalJudgment.suggested_marks.desc())
        .all()
    )
    assert len(judgments) == 2

    for j in judgments:
        assert j.suggested_marks == Decimal("2.50")
        assert j.awarded_marks == Decimal("2.50")
        assert j.confidence >= Decimal("0.90")
        assert j.confidence_score >= Decimal("0.90")
        assert not j.requires_manual_review
        assert len(j.evidence_text) > 0
        assert j.evidence_quote == j.evidence_text


def test_pii_in_student_text_and_booklet_metadata(db_session, eval_booklet, eval_question):
    """
    Verifies that student identifiers in text and booklet metadata are stripped to [REDACTED]
    and zero student identifiers are dispatched in the outbound LLM prompt.
    """
    c1, c2 = eval_question.rubric_criteria
    student_text = (
        "Name: Alice Student, Roll: CS-2026-001, Email: student@apex.edu\n"
        "Merge sort divides the array into two halves and merges them."
    )

    mock_llm = MockLLMProvider(
        default_response={
            "provisional_judgments": [
                {
                    "criterion_id": str(c1.id),
                    "awarded_marks": 2.5,
                    "confidence": 0.9,
                    "evidence_quote": "divides the array into two halves and merges them",
                    "reasoning": "Correct steps.",
                },
                {
                    "criterion_id": str(c2.id),
                    "awarded_marks": 0.0,
                    "confidence": 0.9,
                    "evidence_quote": "",
                    "reasoning": "Recurrence relation not provided.",
                },
            ]
        }
    )

    evaluator = QuestionChunkEvaluator(db=db_session, llm_provider=mock_llm)
    evaluator.evaluate_chunk(
        booklet=eval_booklet,
        question=eval_question,
        extracted_text=student_text,
    )

    assert len(mock_llm.calls) == 1
    outbound_prompt = str(mock_llm.calls[0]["prompt"])

    # Strict privacy verification: zero student identifiers in outbound prompt
    assert "Alice Student" not in outbound_prompt
    assert "CS-2026-001" not in outbound_prompt
    assert "student@apex.edu" not in outbound_prompt
    assert str(eval_booklet.student_id) not in outbound_prompt
    assert "[REDACTED]" in outbound_prompt


def test_hallucinated_quote_triggers_manual_review(db_session, eval_booklet, eval_question):
    """
    When LLM returns an evidence quote that is not present in the student text,
    evaluator must detect mismatch, set requires_manual_review = True, and append audit note.
    """
    c1, c2 = eval_question.rubric_criteria
    student_text = "Merge sort uses divide and conquer to sort elements."

    mock_llm = MockLLMProvider(
        default_response={
            "provisional_judgments": [
                {
                    "criterion_id": str(c1.id),
                    "awarded_marks": 2.5,
                    "confidence": 0.95,
                    # Hallucinated quote not present in student_text
                    "evidence_quote": "QuickSort chooses a random pivot and partitions in O(n)",
                    "reasoning": "Student wrote comprehensive explanation.",
                },
                {
                    "criterion_id": str(c2.id),
                    "awarded_marks": 0.0,
                    "confidence": 0.9,
                    "evidence_quote": "",
                    "reasoning": "No recurrence provided.",
                },
            ]
        }
    )

    evaluator = QuestionChunkEvaluator(db=db_session, llm_provider=mock_llm)
    segment = evaluator.evaluate_chunk(
        booklet=eval_booklet,
        question=eval_question,
        extracted_text=student_text,
    )

    j1 = (
        db_session.query(ProvisionalJudgment)
        .filter(
            ProvisionalJudgment.segment_id == segment.id,
            ProvisionalJudgment.criterion_id == c1.id,
        )
        .one()
    )

    assert j1.requires_manual_review is True
    assert "[Audit: Evidence quote could not be verified against student extracted text.]" in j1.reasoning


def test_markdown_fenced_json_response(db_session, eval_booklet, eval_question):
    """
    Evaluator must parse JSON enclosed in ```json ... ``` markdown fences with trailing prose.
    """
    c1, c2 = eval_question.rubric_criteria
    student_text = "Merge sort divides in halves and runs in O(n log n)."

    fenced_response = f"""
Here is the grading evaluation:
```json
{{
  "provisional_judgments": [
    {{
      "criterion_id": "{c1.id}",
      "awarded_marks": 2.5,
      "confidence": 0.95,
      "evidence_quote": "divides in halves",
      "reasoning": "Correct divide step."
    }},
    {{
      "criterion_id": "{c2.id}",
      "awarded_marks": 2.0,
      "confidence": 0.9,
      "evidence_quote": "runs in O(n log n)",
      "reasoning": "Complexity stated."
    }}
  ]
}}
```
Hope this evaluation is satisfactory!
"""

    mock_llm = MockLLMProvider(default_response=fenced_response)
    evaluator = QuestionChunkEvaluator(db=db_session, llm_provider=mock_llm)
    segment = evaluator.evaluate_chunk(
        booklet=eval_booklet,
        question=eval_question,
        extracted_text=student_text,
    )

    judgments = (
        db_session.query(ProvisionalJudgment)
        .filter(ProvisionalJudgment.segment_id == segment.id)
        .all()
    )
    assert len(judgments) == 2
    assert all(not j.requires_manual_review for j in judgments)


def test_invalid_json_raises_value_error(db_session, eval_booklet, eval_question):
    """
    When LLM returns invalid JSON or unparseable text, evaluator must raise ValueError.
    """
    mock_llm = MockLLMProvider(default_response="I cannot evaluate this answer because it is unclear.")
    evaluator = QuestionChunkEvaluator(db=db_session, llm_provider=mock_llm)

    with pytest.raises(ValueError, match="Failed to parse LLM JSON"):
        evaluator.evaluate_chunk(
            booklet=eval_booklet,
            question=eval_question,
            extracted_text="Some student text",
        )


def test_empty_or_whitespace_student_text_no_crop(db_session, eval_booklet, eval_question):
    """
    When student text is empty and no image crops are provided, evaluator handles
    the input safely, avoids model invocation, and creates 0-mark judgments with manual review flag.
    """
    mock_llm = MockLLMProvider()
    evaluator = QuestionChunkEvaluator(db=db_session, llm_provider=mock_llm)

    segment = evaluator.evaluate_chunk(
        booklet=eval_booklet,
        question=eval_question,
        extracted_text="   \n\t  ",
        image_crops=None,
    )

    # Model provider should NOT have been invoked
    assert len(mock_llm.calls) == 0

    assert segment.id is not None
    assert segment.extracted_text == ""

    judgments = (
        db_session.query(ProvisionalJudgment)
        .filter(ProvisionalJudgment.segment_id == segment.id)
        .all()
    )
    assert len(judgments) == 2
    for j in judgments:
        assert j.suggested_marks == Decimal("0.00")
        assert j.requires_manual_review is True
        assert "No student answer text or image provided" in j.reasoning


def test_missing_or_partial_criteria_in_llm_output(db_session, eval_booklet, eval_question):
    """
    When LLM returns evaluation for only 1 of 2 criteria, evaluator persists the evaluated
    criterion and automatically generates a manual review judgment with 0 marks for the missing one.
    """
    c1, c2 = eval_question.rubric_criteria
    student_text = "Merge sort divides the array into two halves."

    # Model returns scores for only c1
    mock_llm = MockLLMProvider(
        default_response={
            "provisional_judgments": [
                {
                    "criterion_id": str(c1.id),
                    "awarded_marks": 2.5,
                    "confidence": 0.95,
                    "evidence_quote": "divides the array into two halves",
                    "reasoning": "Correct divide step.",
                }
            ]
        }
    )

    evaluator = QuestionChunkEvaluator(db=db_session, llm_provider=mock_llm)
    segment = evaluator.evaluate_chunk(
        booklet=eval_booklet,
        question=eval_question,
        extracted_text=student_text,
    )

    j1 = (
        db_session.query(ProvisionalJudgment)
        .filter(
            ProvisionalJudgment.segment_id == segment.id,
            ProvisionalJudgment.criterion_id == c1.id,
        )
        .one()
    )
    j2 = (
        db_session.query(ProvisionalJudgment)
        .filter(
            ProvisionalJudgment.segment_id == segment.id,
            ProvisionalJudgment.criterion_id == c2.id,
        )
        .one()
    )

    assert j1.suggested_marks == Decimal("2.50")
    assert not j1.requires_manual_review

    # Missing criterion flagged for manual review
    assert j2.suggested_marks == Decimal("0.00")
    assert j2.requires_manual_review is True
    assert "Criterion was not evaluated by AI model" in j2.reasoning


def test_normalized_substring_evidence_match(db_session, eval_booklet, eval_question):
    """
    Verifies that evidence quote with normalized whitespace (tabs, newlines, extra spaces)
    matches student text and does not falsely trigger manual review.
    """
    c1, c2 = eval_question.rubric_criteria
    student_text = (
        "Merge sort divides\n\n  into two halves\tand merges."
    )

    mock_llm = MockLLMProvider(
        default_response={
            "provisional_judgments": [
                {
                    "criterion_id": str(c1.id),
                    "awarded_marks": 2.5,
                    "confidence": 0.9,
                    # Quote has normalized single spaces
                    "evidence_quote": "divides into two halves and merges",
                    "reasoning": "Valid normalized match.",
                },
                {
                    "criterion_id": str(c2.id),
                    "awarded_marks": 0.0,
                    "confidence": 0.9,
                    "evidence_quote": "",
                    "reasoning": "Complexity missing.",
                },
            ]
        }
    )

    evaluator = QuestionChunkEvaluator(db=db_session, llm_provider=mock_llm)
    segment = evaluator.evaluate_chunk(
        booklet=eval_booklet,
        question=eval_question,
        extracted_text=student_text,
    )

    j1 = (
        db_session.query(ProvisionalJudgment)
        .filter(
            ProvisionalJudgment.segment_id == segment.id,
            ProvisionalJudgment.criterion_id == c1.id,
        )
        .one()
    )
    assert not j1.requires_manual_review


@pytest.mark.asyncio
async def test_async_chunk_evaluation(db_session, eval_booklet, eval_question):
    """
    Tests async evaluation method evaluate_chunk_async.
    """
    c1, c2 = eval_question.rubric_criteria
    student_text = "Merge sort splits array into halves and runs in O(n log n)."

    mock_llm = MockLLMProvider(
        default_response={
            "provisional_judgments": [
                {
                    "criterion_id": str(c1.id),
                    "awarded_marks": 2.5,
                    "confidence": 0.92,
                    "evidence_quote": "splits array into halves",
                    "reasoning": "Valid divide step.",
                },
                {
                    "criterion_id": str(c2.id),
                    "awarded_marks": 2.5,
                    "confidence": 0.94,
                    "evidence_quote": "runs in O(n log n)",
                    "reasoning": "Valid complexity.",
                },
            ]
        }
    )

    evaluator = QuestionChunkEvaluator(db=db_session, llm_provider=mock_llm)
    segment = await evaluator.evaluate_chunk_async(
        booklet=eval_booklet,
        question=eval_question,
        extracted_text=student_text,
        page_number=1,
    )

    assert segment.id is not None
    judgments = (
        db_session.query(ProvisionalJudgment)
        .filter(ProvisionalJudgment.segment_id == segment.id)
        .all()
    )
    assert len(judgments) == 2


def test_chunk_evaluation_payload_object_support(db_session, eval_booklet, eval_question):
    """
    Tests evaluation when caller passes a ChunkEvaluationPayload Pydantic object.
    """
    c1, c2 = eval_question.rubric_criteria
    student_text = "Divide into halves and merge in O(n log n)."

    payload = ChunkEvaluationPayload(
        booklet_id=eval_booklet.id,
        question_id=eval_question.id,
        page_number=3,
        bounding_box={"x": 0.05, "y": 0.1, "width": 0.9, "height": 0.5},
        extracted_text=student_text,
        diagram_detected=True,
        ocr_confidence=Decimal("0.99"),
        student_name="Alice Student",
        roll_number="CS-2026-001",
    )

    mock_llm = MockLLMProvider(
        default_response={
            "provisional_judgments": [
                {
                    "criterion_id": str(c1.id),
                    "awarded_marks": 2.0,
                    "confidence": 0.9,
                    "evidence_quote": "Divide into halves",
                    "reasoning": "Step explained.",
                },
                {
                    "criterion_id": str(c2.id),
                    "awarded_marks": 2.5,
                    "confidence": 0.95,
                    "evidence_quote": "merge in O(n log n)",
                    "reasoning": "Complexity derived.",
                },
            ]
        }
    )

    evaluator = QuestionChunkEvaluator(db=db_session, llm_provider=mock_llm)
    segment = evaluator.evaluate_chunk(payload=payload)

    assert segment.page_number == 3
    assert segment.diagram_detected is True
    assert segment.bounding_box["width"] == 0.9

    # Verify Pydantic read schema serializes cleanly
    read_schema = ExtractedSegmentRead.model_validate(segment)
    assert read_schema.id == segment.id
    assert len(read_schema.provisional_judgments) == 2
    assert read_schema.provisional_judgments[0].awarded_marks is not None


def test_redact_pii_from_crop():
    """
    Verifies that redact_pii_from_crop masks specified rectangular regions.
    """
    img_bytes = create_sample_image_bytes(width=200, height=200)

    # Redact top 10% banner
    redacted_bytes = redact_pii_from_crop(
        img_bytes,
        pii_regions=[{"x": 0.0, "y": 0.0, "width": 1.0, "height": 0.1}],
    )
    assert isinstance(redacted_bytes, bytes)
    assert len(redacted_bytes) > 0

    # Also test base64 string
    b64_str = base64.b64encode(img_bytes).decode("utf-8")
    redacted_b64 = redact_pii_from_crop(
        b64_str,
        pii_regions=[{"x": 0.0, "y": 0.0, "width": 1.0, "height": 0.1}],
    )
    assert isinstance(redacted_b64, str)
    assert len(redacted_b64) > 0


def test_awarded_marks_without_evidence_quote_flags_manual_review(db_session, eval_booklet, eval_question):
    """
    Asserts that awarding marks > 0 with an empty or whitespace evidence quote
    automatically flags requires_manual_review = True and appends an audit note.
    """
    c1, c2 = eval_question.rubric_criteria
    student_text = "Merge sort divides in halves and merges."

    mock_llm = MockLLMProvider(
        default_response={
            "provisional_judgments": [
                {
                    "criterion_id": str(c1.id),
                    "awarded_marks": 2.5,
                    "confidence": 0.9,
                    "evidence_quote": "",  # Empty quote despite marks awarded
                    "reasoning": "Understood the concept.",
                },
                {
                    "criterion_id": str(c2.id),
                    "awarded_marks": 0.0,
                    "confidence": 0.9,
                    "evidence_quote": "",
                    "reasoning": "Did not state recurrence.",
                },
            ]
        }
    )

    evaluator = QuestionChunkEvaluator(db=db_session, llm_provider=mock_llm)
    segment = evaluator.evaluate_chunk(
        booklet=eval_booklet,
        question=eval_question,
        extracted_text=student_text,
    )

    j1 = (
        db_session.query(ProvisionalJudgment)
        .filter(
            ProvisionalJudgment.segment_id == segment.id,
            ProvisionalJudgment.criterion_id == c1.id,
        )
        .one()
    )
    assert j1.suggested_marks == Decimal("2.50")
    assert j1.requires_manual_review is True
    assert "[Audit: Marks awarded without evidence quote.]" in j1.reasoning


def test_llm_json_list_and_enclosing_quotes(db_session, eval_booklet, eval_question):
    """
    Asserts that LLM returning a raw JSON list and evidence quotes with enclosing
    quotation marks is parsed without error and matches successfully.
    """
    c1, c2 = eval_question.rubric_criteria
    student_text = "Merge sort divides array into two halves and merges sorted subarrays."

    # Return raw list directly with non-dict item and enclosing quotes
    mock_llm = MockLLMProvider(
        default_response=[
            {
                "criterion_id": str(c1.id),
                "awarded_marks": 2.5,
                "confidence": 0.95,
                "evidence_quote": '"divides array into two halves"',  # Enclosing double quotes
                "reasoning": "Correct divide step.",
            },
            {
                "criterion_id": str(c2.id),
                "awarded_marks": 2.0,
                "confidence": 0.9,
                "evidence_quote": "“merges sorted subarrays”",  # Enclosing smart quotes
                "reasoning": "Correct merge step.",
            },
            "invalid_non_dict_item",  # Should be safely skipped without AttributeError
        ]
    )

    evaluator = QuestionChunkEvaluator(db=db_session, llm_provider=mock_llm)
    segment = evaluator.evaluate_chunk(
        booklet=eval_booklet,
        question=eval_question,
        extracted_text=student_text,
    )

    judgments = (
        db_session.query(ProvisionalJudgment)
        .filter(ProvisionalJudgment.segment_id == segment.id)
        .all()
    )
    assert len(judgments) == 2
    for j in judgments:
        assert not j.requires_manual_review


def test_provisional_judgments_data_isolation_ad3(client, student_user, eval_booklet):
    """
    Constraint AD-3: Provisional judgments are internal AI artifacts and must never
    be accessible to students. Verifies student tokens cannot access realignment or
    provisional evaluation data, and BookletRead schema has no provisional_judgments
    or extracted_segments fields.
    """
    # Assert BookletRead schema has no provisional_judgments or extracted_segments fields
    booklet_schema_fields = set(BookletRead.model_fields.keys())
    assert "provisional_judgments" not in booklet_schema_fields
    assert "extracted_segments" not in booklet_schema_fields

    student_headers = create_token_headers_for_user(student_user)

    # Student attempting to access booklet realignment / internal actions
    resp = client.patch(
        f"/api/v1/booklets/{eval_booklet.id}/realign",
        json={"student_id": str(student_user.id)},
        headers=student_headers,
    )
    assert resp.status_code == 403
