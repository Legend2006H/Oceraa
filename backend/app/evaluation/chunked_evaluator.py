import json
import logging
import re
from decimal import Decimal
from typing import Any, Dict, List, Optional, Union
import uuid

from sqlalchemy.orm import Session

from app.evaluation.gateway import get_llm_provider
from app.evaluation.pii import redact_pii_from_crop, strip_student_pii
from app.evaluation.provider import LLMProvider, ModelGatewayError
from app.evaluation.validator import ArithmeticValidator
from app.models.assessment import Question, RubricCriteria
from app.models.booklet import Booklet
from app.models.evaluation import ExtractedSegment, ProvisionalJudgment
from app.schemas.evaluation import ChunkEvaluationPayload

logger = logging.getLogger(__name__)


def parse_llm_json_response(raw_response: Any) -> Union[Dict[str, Any], List[Any]]:
    """
    Parses LLM response into a Python dictionary or list.
    Handles raw dictionaries/lists, markdown-fenced ```json ... ``` payloads,
    and responses with leading/trailing conversational text.
    Raises ValueError if JSON parsing fails.
    """
    if isinstance(raw_response, (dict, list)):
        return raw_response

    if not isinstance(raw_response, str):
        raise ValueError(f"Expected dict or string response, got {type(raw_response).__name__}")

    text = raw_response.strip()
    if not text:
        raise ValueError("Model response is empty")

    # Check for markdown code fences: ```json ... ``` or ``` ... ```
    match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
    if match:
        extracted = match.group(1).strip()
    else:
        # Locate outermost JSON braces or brackets
        first_brace = text.find("{")
        last_brace = text.rfind("}")
        first_bracket = text.find("[")
        last_bracket = text.rfind("]")

        if first_bracket != -1 and last_bracket != -1 and (first_brace == -1 or first_bracket < first_brace):
            extracted = text[first_bracket : last_bracket + 1]
        elif first_brace != -1 and last_brace != -1 and last_brace > first_brace:
            extracted = text[first_brace : last_brace + 1]
        else:
            extracted = text

    try:
        return json.loads(extracted)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Failed to parse LLM JSON payload: {exc}") from exc


class QuestionChunkEvaluator:
    """
    Core service for question-chunked rubric evaluation with bounding box evidence.
    Enforces student PII stripping, prompt isolation around a single question and its rubric criteria,
    verifies evidence quote substrings against student text, and commits records to database.
    """

    def __init__(
        self,
        db: Session,
        llm_provider: Optional[LLMProvider] = None,
    ):
        self.db = db
        self.llm_provider = llm_provider or get_llm_provider()

    @staticmethod
    def normalize_text(text: str) -> str:
        if not text:
            return ""
        stripped = text.strip().strip("\"'“”‘’`")
        return " ".join(stripped.split()).strip().lower()

    @classmethod
    def verify_evidence_quote(
        cls,
        quote: Optional[str],
        student_text: Optional[str],
        original_text: Optional[str] = None,
    ) -> bool:
        """
        Validates that returned evidence quote is an exact or normalized substring
        of the student's extracted text (sanitized or original).
        """
        if not quote or not quote.strip():
            return False

        q_strip = quote.strip().strip("\"'“”‘’`").strip()
        if not q_strip:
            return False

        # 1. Exact verbatim match
        if student_text and q_strip in student_text:
            return True
        if original_text and q_strip in original_text:
            return True

        # 2. Normalized whitespace & case match
        q_norm = cls.normalize_text(q_strip)
        if not q_norm:
            return False

        if student_text and q_norm in cls.normalize_text(student_text):
            return True
        if original_text and q_norm in cls.normalize_text(original_text):
            return True

        return False

    def build_prompt(self, question: Question, sanitized_text: str) -> str:
        """
        Builds isolated question rubric evaluation prompt containing zero student identifiers.
        """
        criteria_lines = []
        for crit in question.rubric_criteria:
            alt_text = f" (Accepted Alternatives: {crit.accepted_alternatives})" if crit.accepted_alternatives else ""
            criteria_lines.append(
                f"- Criterion ID: {crit.id}\n"
                f"  Order: {crit.criterion_order}\n"
                f"  Max Marks: {crit.marks}\n"
                f"  Description: {crit.description}{alt_text}"
            )
        criteria_block = "\n".join(criteria_lines)

        return (
            f"You are an expert academic grading assistant. Evaluate the following student answer for "
            f"Question {question.question_number} strictly according to the provided rubric criteria.\n\n"
            f"=== QUESTION CONTEXT ===\n"
            f"Question Number: {question.question_number}\n"
            f"Max Marks: {question.max_marks}\n"
            f"Blooms Taxonomy Level: {question.blooms_level}\n"
            f"Course Outcome (CO): {question.co_tag}\n"
            f"Question Prompt: {question.text_prompt or 'N/A'}\n\n"
            f"=== RUBRIC CRITERIA ===\n"
            f"{criteria_block}\n\n"
            f"=== STUDENT ANSWER ===\n"
            f"{sanitized_text or '[No student answer text available. Evaluate provided image/crop if present.]'}\n\n"
            f"=== INSTRUCTIONS ===\n"
            f"1. Evaluate the student answer against EACH rubric criterion.\n"
            f"2. For each criterion, award marks between 0.0 and max marks.\n"
            f"3. Provide an `evidence_quote` extracted VERBATIM from the student text supporting your score.\n"
            f"   If no evidence exists or marks are 0, provide an empty string \"\".\n"
            f"4. Provide a `reasoning` justification explaining your grading decision.\n"
            f"5. Provide a `confidence` score between 0.0 and 1.0.\n"
            f"6. Output ONLY valid JSON conforming to the schema:\n"
            f"{{\n"
            f'  "provisional_judgments": [\n'
            f"    {{\n"
            f'      "criterion_id": "<uuid of criterion>",\n'
            f'      "awarded_marks": <float>,\n'
            f'      "confidence": <float between 0.0 and 1.0>,\n'
            f'      "evidence_quote": "<verbatim student text quote>",\n'
            f'      "reasoning": "<rubric justification>"\n'
            f"    }}\n"
            f"  ]\n"
            f"}}"
        )

    def _resolve_entities(
        self,
        booklet: Optional[Union[Booklet, uuid.UUID]],
        question: Optional[Union[Question, uuid.UUID]],
        payload: Optional[ChunkEvaluationPayload] = None,
    ) -> tuple[Booklet, Question]:
        booklet_id = payload.booklet_id if payload else (booklet.id if isinstance(booklet, Booklet) else booklet)
        question_id = payload.question_id if payload else (question.id if isinstance(question, Question) else question)

        resolved_booklet = (
            booklet if isinstance(booklet, Booklet)
            else self.db.query(Booklet).filter(Booklet.id == booklet_id).first()
        )
        if not resolved_booklet:
            raise ValueError(f"Booklet not found for ID: {booklet_id}")

        resolved_question = (
            question if isinstance(question, Question)
            else self.db.query(Question).filter(Question.id == question_id).first()
        )
        if not resolved_question:
            raise ValueError(f"Question not found for ID: {question_id}")

        return resolved_booklet, resolved_question

    def _extract_student_metadata(
        self,
        booklet: Booklet,
        student_metadata: Optional[Dict[str, Any]],
        payload: Optional[ChunkEvaluationPayload],
    ) -> Dict[str, Any]:
        meta: Dict[str, Any] = {}
        if booklet.roll_number_detected:
            meta["roll_number"] = booklet.roll_number_detected
        if booklet.student:
            meta["student_name"] = booklet.student.full_name
            meta["email"] = booklet.student.email
            meta["student_id"] = str(booklet.student.id)

        if student_metadata:
            meta.update(student_metadata)

        if payload:
            if payload.student_name:
                meta["student_name"] = payload.student_name
            if payload.roll_number:
                meta["roll_number"] = payload.roll_number
            if payload.student_email:
                meta["email"] = payload.student_email
            if payload.student_id:
                meta["student_id"] = str(payload.student_id)
            if payload.student_metadata:
                meta.update(payload.student_metadata)

        return meta

    def evaluate_chunk(
        self,
        booklet: Optional[Union[Booklet, uuid.UUID]] = None,
        question: Optional[Union[Question, uuid.UUID]] = None,
        extracted_text: Optional[str] = None,
        page_number: int = 1,
        bounding_box: Optional[Dict[str, Any]] = None,
        image_crops: Optional[List[Union[str, bytes]]] = None,
        image_crop: Optional[Union[str, bytes]] = None,
        pii_regions: Optional[List[Dict[str, float]]] = None,
        diagram_detected: bool = False,
        ocr_confidence: Optional[Union[float, Decimal]] = None,
        student_metadata: Optional[Dict[str, Any]] = None,
        payload: Optional[ChunkEvaluationPayload] = None,
    ) -> ExtractedSegment:
        """
        Synchronous evaluation of a single question chunk.
        Sanitizes student PII, calls LLM provider, validates evidence substring quotes,
        and persists ExtractedSegment and ProvisionalJudgment records.
        """
        booklet_obj, question_obj = self._resolve_entities(booklet, question, payload)

        if payload:
            extracted_text = payload.extracted_text if payload.extracted_text is not None else extracted_text
            page_number = payload.page_number
            bounding_box = payload.bounding_box
            diagram_detected = payload.diagram_detected
            ocr_confidence = payload.ocr_confidence
            image_crops = payload.image_crops or ([payload.image_crop] if payload.image_crop else image_crops)
            pii_regions = payload.pii_regions if payload.pii_regions is not None else pii_regions

        crops: List[Union[str, bytes]] = []
        if image_crops:
            crops.extend(image_crops)
        if image_crop:
            crops.append(image_crop)

        student_meta = self._extract_student_metadata(booklet_obj, student_metadata, payload)

        has_text = bool(extracted_text and extracted_text.strip())
        has_crops = bool(crops)

        # Empty or whitespace extracted text with no image crops
        if not has_text and not has_crops:
            logger.info("Empty input for question %s; flagging manual review without model invocation", question_obj.id)
            return self._persist_empty_segment(
                booklet_obj=booklet_obj,
                question_obj=question_obj,
                page_number=page_number,
                bounding_box=bounding_box,
                diagram_detected=diagram_detected,
                ocr_confidence=ocr_confidence,
            )

        # Sanitize student PII from extracted text and crops
        sanitized_text = strip_student_pii(extracted_text or "", student_metadata=student_meta)
        sanitized_crops = [redact_pii_from_crop(c, pii_regions=pii_regions) for c in crops]

        # Build isolated rubric prompt
        prompt = self.build_prompt(question_obj, sanitized_text)

        # Dispatch to LLM provider
        raw_response = self.llm_provider.evaluate_question_chunk_sync(
            prompt=prompt,
            image_crops=sanitized_crops or None,
        )

        parsed_json = parse_llm_json_response(raw_response)
        return self._persist_evaluation_results(
            booklet_obj=booklet_obj,
            question_obj=question_obj,
            page_number=page_number,
            bounding_box=bounding_box,
            extracted_text=extracted_text,
            sanitized_text=sanitized_text,
            diagram_detected=diagram_detected,
            ocr_confidence=ocr_confidence,
            parsed_json=parsed_json,
            has_text=has_text,
        )

    async def evaluate_chunk_async(
        self,
        booklet: Optional[Union[Booklet, uuid.UUID]] = None,
        question: Optional[Union[Question, uuid.UUID]] = None,
        extracted_text: Optional[str] = None,
        page_number: int = 1,
        bounding_box: Optional[Dict[str, Any]] = None,
        image_crops: Optional[List[Union[str, bytes]]] = None,
        image_crop: Optional[Union[str, bytes]] = None,
        pii_regions: Optional[List[Dict[str, float]]] = None,
        diagram_detected: bool = False,
        ocr_confidence: Optional[Union[float, Decimal]] = None,
        student_metadata: Optional[Dict[str, Any]] = None,
        payload: Optional[ChunkEvaluationPayload] = None,
    ) -> ExtractedSegment:
        """
        Asynchronous evaluation of a single question chunk.
        """
        booklet_obj, question_obj = self._resolve_entities(booklet, question, payload)

        if payload:
            extracted_text = payload.extracted_text if payload.extracted_text is not None else extracted_text
            page_number = payload.page_number
            bounding_box = payload.bounding_box
            diagram_detected = payload.diagram_detected
            ocr_confidence = payload.ocr_confidence
            image_crops = payload.image_crops or ([payload.image_crop] if payload.image_crop else image_crops)
            pii_regions = payload.pii_regions if payload.pii_regions is not None else pii_regions

        crops: List[Union[str, bytes]] = []
        if image_crops:
            crops.extend(image_crops)
        if image_crop:
            crops.append(image_crop)

        student_meta = self._extract_student_metadata(booklet_obj, student_metadata, payload)

        has_text = bool(extracted_text and extracted_text.strip())
        has_crops = bool(crops)

        if not has_text and not has_crops:
            logger.info("Empty input for question %s; flagging manual review without model invocation", question_obj.id)
            return self._persist_empty_segment(
                booklet_obj=booklet_obj,
                question_obj=question_obj,
                page_number=page_number,
                bounding_box=bounding_box,
                diagram_detected=diagram_detected,
                ocr_confidence=ocr_confidence,
            )

        sanitized_text = strip_student_pii(extracted_text or "", student_metadata=student_meta)
        sanitized_crops = [redact_pii_from_crop(c, pii_regions=pii_regions) for c in crops]

        prompt = self.build_prompt(question_obj, sanitized_text)

        raw_response = await self.llm_provider.evaluate_question_chunk(
            prompt=prompt,
            image_crops=sanitized_crops or None,
        )

        parsed_json = parse_llm_json_response(raw_response)
        return self._persist_evaluation_results(
            booklet_obj=booklet_obj,
            question_obj=question_obj,
            page_number=page_number,
            bounding_box=bounding_box,
            extracted_text=extracted_text,
            sanitized_text=sanitized_text,
            diagram_detected=diagram_detected,
            ocr_confidence=ocr_confidence,
            parsed_json=parsed_json,
            has_text=has_text,
        )

    def _persist_empty_segment(
        self,
        booklet_obj: Booklet,
        question_obj: Question,
        page_number: int,
        bounding_box: Optional[Dict[str, Any]],
        diagram_detected: bool,
        ocr_confidence: Optional[Union[float, Decimal]],
    ) -> ExtractedSegment:
        try:
            seg_ocr_conf = None
            if ocr_confidence is not None:
                try:
                    parsed_ocr = Decimal(str(ocr_confidence).strip())
                    if not (parsed_ocr.is_nan() or parsed_ocr.is_infinite()):
                        seg_ocr_conf = parsed_ocr
                except Exception:
                    seg_ocr_conf = None

            segment = ExtractedSegment(
                booklet_id=booklet_obj.id,
                question_id=question_obj.id,
                page_number=page_number,
                bounding_box=bounding_box,
                extracted_text="",
                diagram_detected=diagram_detected,
                ocr_confidence=seg_ocr_conf,
            )
            self.db.add(segment)
            self.db.flush()

            fallback_flags = ArithmeticValidator.evaluate_review_flags(
                diagram_detected=diagram_detected,
                ocr_confidence=ocr_confidence,
            )

            for crit in question_obj.rubric_criteria:
                reasoning = "No student answer text or image provided for this question."
                if fallback_flags.requires_manual_review and fallback_flags.audit_reason:
                    reasoning = f"{reasoning}\n{fallback_flags.audit_reason}"

                pj = ProvisionalJudgment(
                    segment_id=segment.id,
                    criterion_id=crit.id,
                    suggested_marks=Decimal("0.00"),
                    confidence_score=Decimal("1.00"),
                    evidence_text="",
                    reasoning=reasoning,
                    requires_manual_review=True,
                )
                self.db.add(pj)

            self.db.commit()
            self.db.refresh(segment)
            return segment
        except Exception:
            self.db.rollback()
            raise

    def _persist_evaluation_results(
        self,
        booklet_obj: Booklet,
        question_obj: Question,
        page_number: int,
        bounding_box: Optional[Dict[str, Any]],
        extracted_text: Optional[str],
        sanitized_text: str,
        diagram_detected: bool,
        ocr_confidence: Optional[Union[float, Decimal]],
        parsed_json: Union[Dict[str, Any], List[Any]],
        has_text: bool,
    ) -> ExtractedSegment:
        try:
            seg_ocr_conf = None
            if ocr_confidence is not None:
                try:
                    parsed_ocr = Decimal(str(ocr_confidence).strip())
                    if not (parsed_ocr.is_nan() or parsed_ocr.is_infinite()):
                        seg_ocr_conf = parsed_ocr
                except Exception:
                    seg_ocr_conf = None

            segment = ExtractedSegment(
                booklet_id=booklet_obj.id,
                question_id=question_obj.id,
                page_number=page_number,
                bounding_box=bounding_box,
                extracted_text=extracted_text or "",
                diagram_detected=diagram_detected,
                ocr_confidence=seg_ocr_conf,
            )
            self.db.add(segment)
            self.db.flush()

            if isinstance(parsed_json, list):
                judgments_list = parsed_json
            elif isinstance(parsed_json, dict):
                judgments_list = parsed_json.get("provisional_judgments") or parsed_json.get("judgments") or []
            else:
                judgments_list = []

            judgments_by_criterion: Dict[str, Dict[str, Any]] = {}
            for item in judgments_list:
                if not isinstance(item, dict):
                    continue
                cid = item.get("criterion_id")
                if cid:
                    judgments_by_criterion[str(cid).strip().lower()] = item

            fallback_flags = ArithmeticValidator.evaluate_review_flags(
                diagram_detected=diagram_detected,
                ocr_confidence=ocr_confidence,
            )

            for crit in question_obj.rubric_criteria:
                crit_key = str(crit.id).strip().lower()
                matched = judgments_by_criterion.get(crit_key)

                if matched is not None:
                    raw_marks = matched.get("awarded_marks", 0)
                    clamp_result = ArithmeticValidator.clamp_marks(
                        marks=raw_marks,
                        max_marks=crit.marks,
                        min_marks=Decimal("0.00"),
                    )
                    awarded_marks = clamp_result.clamped_marks

                    try:
                        raw_conf = Decimal(str(matched.get("confidence", 1.0)))
                        if raw_conf.is_nan() or raw_conf.is_infinite():
                            raw_conf = Decimal("1.0")
                    except Exception:
                        raw_conf = Decimal("1.0")

                    try:
                        confidence = min(max(raw_conf, Decimal("0.0")), Decimal("1.0")).quantize(Decimal("0.01"))
                    except Exception:
                        confidence = Decimal("1.00")

                    evidence_quote = str(matched.get("evidence_quote") or "").strip()
                    reasoning = str(matched.get("reasoning") or "").strip()
                    manual_review = bool(matched.get("requires_manual_review", False))

                    if clamp_result.was_clamped and clamp_result.message:
                        clamp_audit = f"[Audit: {clamp_result.message}]"
                        reasoning = f"{reasoning}\n{clamp_audit}" if reasoning else clamp_audit

                    # Substring validation of evidence quote
                    if has_text:
                        if evidence_quote:
                            quote_verified = self.verify_evidence_quote(
                                evidence_quote,
                                student_text=sanitized_text,
                                original_text=extracted_text,
                            )
                            if not quote_verified:
                                manual_review = True
                                audit_note = "[Audit: Evidence quote could not be verified against student extracted text.]"
                                reasoning = f"{reasoning}\n{audit_note}" if reasoning else audit_note
                                logger.warning(
                                    "Hallucinated quote detected for criterion %s: '%s'",
                                    crit.id,
                                    evidence_quote,
                                )
                        else:
                            if awarded_marks > Decimal("0.00"):
                                manual_review = True
                                audit_note = "[Audit: Marks awarded without evidence quote.]"
                                reasoning = f"{reasoning}\n{audit_note}" if reasoning else audit_note
                    else:
                        if evidence_quote:
                            manual_review = True
                            audit_note = "[Audit: Evidence quote provided for image-only chunk could not be verified.]"
                            reasoning = f"{reasoning}\n{audit_note}" if reasoning else audit_note

                    # Apply fallback review flags (diagram detected or low OCR confidence)
                    if fallback_flags.requires_manual_review:
                        manual_review = True
                        if fallback_flags.audit_reason:
                            reasoning = f"{reasoning}\n{fallback_flags.audit_reason}" if reasoning else fallback_flags.audit_reason

                    pj = ProvisionalJudgment(
                        segment_id=segment.id,
                        criterion_id=crit.id,
                        suggested_marks=awarded_marks,
                        confidence_score=confidence,
                        evidence_text=evidence_quote,
                        reasoning=reasoning,
                        requires_manual_review=manual_review,
                    )
                    self.db.add(pj)
                else:
                    # Missing criterion in LLM output: flag for manual review
                    logger.warning("Criterion %s missing from LLM output; flagging manual review", crit.id)
                    reasoning = "Criterion was not evaluated by AI model. Requires manual teacher review."
                    if fallback_flags.requires_manual_review and fallback_flags.audit_reason:
                        reasoning = f"{reasoning}\n{fallback_flags.audit_reason}"
                    pj = ProvisionalJudgment(
                        segment_id=segment.id,
                        criterion_id=crit.id,
                        suggested_marks=Decimal("0.00"),
                        confidence_score=Decimal("0.00"),
                        evidence_text="",
                        reasoning=reasoning,
                        requires_manual_review=True,
                    )
                    self.db.add(pj)

            self.db.commit()
            self.db.refresh(segment)
            return segment

        except Exception:
            self.db.rollback()
            raise
