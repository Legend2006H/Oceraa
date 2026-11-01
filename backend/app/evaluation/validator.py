import logging
import math
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, List, Optional, Sequence, Union

logger = logging.getLogger(__name__)


class InvalidMarkError(ValueError):
    """Raised when a mark value cannot be parsed or is non-numeric in strict mode."""
    pass


@dataclass(frozen=True)
class ClampedMarkResult:
    """
    Result of mark clamping and boundary validation.
    Supports attribute access, tuple unpacking, and indexing.
    """
    clamped_marks: Decimal
    was_clamped: bool
    message: Optional[str] = None

    @property
    def mark(self) -> Decimal:
        return self.clamped_marks

    @property
    def marks(self) -> Decimal:
        return self.clamped_marks

    @property
    def clamped(self) -> bool:
        return self.was_clamped

    def __iter__(self):
        yield self.clamped_marks
        yield self.was_clamped
        yield self.message

    def __getitem__(self, index: int):
        return (self.clamped_marks, self.was_clamped, self.message)[index]

    def __len__(self) -> int:
        return 3


@dataclass(frozen=True)
class ReviewFlagResult:
    """
    Result of evaluating fallback review flags (e.g. diagrams, low OCR confidence).
    Supports truthiness evaluation, tuple unpacking, indexing, and hashing.
    """
    requires_manual_review: bool
    audit_reason: Optional[str] = None
    diagram_flag: bool = False
    ocr_flag: bool = False
    audit_reasons: tuple[str, ...] = ()

    def __bool__(self) -> bool:
        return self.requires_manual_review

    def __iter__(self):
        yield self.requires_manual_review
        yield self.audit_reason

    def __getitem__(self, index: int):
        return (self.requires_manual_review, self.audit_reason)[index]

    def __len__(self) -> int:
        return 2


class ArithmeticValidator:
    """
    Centralized deterministic arithmetic validator using Python decimal.Decimal.
    Enforces boundary clamping [0.0, criterion.max_marks], exact mark calculations,
    and automatic review flagging for hand-drawn diagrams and low OCR confidence (< 70%).
    """

    DEFAULT_PLACES: Decimal = Decimal("0.01")
    DEFAULT_CONFIDENCE_THRESHOLD: Decimal = Decimal("0.70")

    @classmethod
    def to_decimal(
        cls,
        val: Any,
        quantize: bool = True,
        places: Decimal = DEFAULT_PLACES,
        strict: bool = False,
        default: Decimal = Decimal("0.00"),
    ) -> Decimal:
        """
        Converts floats, ints, strings, or Decimals to Decimal with standardized
        error handling and optional precision quantization (defaulting to 2 decimal places: Decimal('0.01')).
        Unwraps objects exposing .clamped_marks or .marks/.mark.
        """
        # Unwrap wrapped mark objects
        if hasattr(val, "clamped_marks"):
            val = getattr(val, "clamped_marks")
        elif hasattr(val, "marks") and not isinstance(val, type):
            val = getattr(val, "marks")
        elif hasattr(val, "mark") and not isinstance(val, type):
            val = getattr(val, "mark")
        elif hasattr(val, "suggested_marks") and not isinstance(val, type):
            val = getattr(val, "suggested_marks")
        elif hasattr(val, "awarded_marks") and not isinstance(val, type):
            val = getattr(val, "awarded_marks")

        dec_default = default if isinstance(default, Decimal) else Decimal(str(default))

        if val is None:
            if strict:
                raise InvalidMarkError("Mark value cannot be None in strict mode")
            return dec_default.quantize(places, rounding=ROUND_HALF_UP) if quantize else dec_default

        if isinstance(val, bool):
            if strict:
                raise InvalidMarkError(f"Boolean value {val} is not a valid mark")
            return dec_default.quantize(places, rounding=ROUND_HALF_UP) if quantize else dec_default

        if isinstance(val, (int, Decimal)):
            try:
                dec = Decimal(val)
            except (InvalidOperation, ValueError, TypeError) as exc:
                if strict:
                    raise InvalidMarkError(f"Invalid decimal mark: {val}") from exc
                return dec_default.quantize(places, rounding=ROUND_HALF_UP) if quantize else dec_default
        elif isinstance(val, float):
            if math.isnan(val) or math.isinf(val):
                if strict:
                    raise InvalidMarkError(f"Invalid float mark value: {val}")
                return dec_default.quantize(places, rounding=ROUND_HALF_UP) if quantize else dec_default
            dec = Decimal(str(val))
        elif isinstance(val, str):
            clean_str = val.strip()
            if not clean_str:
                if strict:
                    raise InvalidMarkError("Empty mark string")
                return dec_default.quantize(places, rounding=ROUND_HALF_UP) if quantize else dec_default
            try:
                dec = Decimal(clean_str)
            except (InvalidOperation, ValueError) as exc:
                if strict:
                    raise InvalidMarkError(f"Invalid numeric string for mark: {val!r}") from exc
                return dec_default.quantize(places, rounding=ROUND_HALF_UP) if quantize else dec_default
        else:
            try:
                dec = Decimal(str(val).strip())
            except (InvalidOperation, ValueError, TypeError) as exc:
                if strict:
                    raise InvalidMarkError(f"Cannot convert {type(val).__name__} to Decimal: {val!r}") from exc
                return dec_default.quantize(places, rounding=ROUND_HALF_UP) if quantize else dec_default

        # Safely handle NaN and Infinite values
        if dec.is_nan():
            if strict:
                raise InvalidMarkError("NaN mark value is invalid")
            return dec_default.quantize(places, rounding=ROUND_HALF_UP) if quantize else dec_default

        if dec.is_infinite():
            if strict:
                raise InvalidMarkError("Infinite mark value is invalid")
            return dec_default.quantize(places, rounding=ROUND_HALF_UP) if quantize else dec_default

        if quantize:
            try:
                return dec.quantize(places, rounding=ROUND_HALF_UP)
            except InvalidOperation as exc:
                if strict:
                    raise InvalidMarkError(f"Mark value {dec} exceeds Decimal context precision: {exc}") from exc
                return dec_default.quantize(places, rounding=ROUND_HALF_UP) if quantize else dec_default
        return dec

    @classmethod
    def clamp_marks(
        cls,
        marks: Any,
        max_marks: Any,
        min_marks: Any = Decimal("0.00"),
        places: Decimal = DEFAULT_PLACES,
        strict: bool = False,
    ) -> ClampedMarkResult:
        """
        Strictly clamps marks to [min_marks, max_marks].
        Clamps positive infinity to max_marks, and negative infinity / NaN to min_marks with was_clamped=True.
        Returns ClampedMarkResult containing the clamped Decimal mark, a boolean was_clamped,
        and a descriptive message. Logs an integrity warning whenever clamping occurs.
        """
        min_dec = cls.to_decimal(min_marks, quantize=True, places=places, strict=strict, default=Decimal("0.00"))
        max_dec = cls.to_decimal(max_marks, quantize=True, places=places, strict=strict, default=Decimal("0.00"))

        if min_dec > max_dec:
            raise ValueError(f"min_marks ({min_dec}) cannot exceed max_marks ({max_dec})")

        # Unwrap wrapped mark objects
        unwrapped = marks
        if hasattr(unwrapped, "clamped_marks"):
            unwrapped = getattr(unwrapped, "clamped_marks")
        elif hasattr(unwrapped, "marks") and not isinstance(unwrapped, type):
            unwrapped = getattr(unwrapped, "marks")
        elif hasattr(unwrapped, "mark") and not isinstance(unwrapped, type):
            unwrapped = getattr(unwrapped, "mark")
        elif hasattr(unwrapped, "suggested_marks") and not isinstance(unwrapped, type):
            unwrapped = getattr(unwrapped, "suggested_marks")
        elif hasattr(unwrapped, "awarded_marks") and not isinstance(unwrapped, type):
            unwrapped = getattr(unwrapped, "awarded_marks")

        # Check for Infinity / NaN before to_decimal
        is_pos_inf = False
        is_neg_inf = False
        is_nan = False

        if isinstance(unwrapped, float):
            if math.isnan(unwrapped):
                is_nan = True
            elif unwrapped == float("inf"):
                is_pos_inf = True
            elif unwrapped == float("-inf"):
                is_neg_inf = True
        elif isinstance(unwrapped, Decimal):
            if unwrapped.is_nan():
                is_nan = True
            elif unwrapped.is_infinite():
                if unwrapped > 0:
                    is_pos_inf = True
                else:
                    is_neg_inf = True
        elif isinstance(unwrapped, str):
            clean = unwrapped.strip().lower()
            if clean in ("nan", "+nan", "-nan", "snan", "+snan", "-snan"):
                is_nan = True
            elif clean in ("inf", "+inf", "infinity", "+infinity"):
                is_pos_inf = True
            elif clean in ("-inf", "-infinity"):
                is_neg_inf = True

        if is_pos_inf:
            if strict:
                raise InvalidMarkError(f"Infinite mark value is invalid: {unwrapped}")
            msg = f"Awarded marks ({unwrapped}) exceed maximum allowable ({max_dec}). Clamped to {max_dec}."
            logger.warning(
                "Integrity warning: Awarded marks (%s) exceed criterion max marks (%s). Clamping to %s.",
                unwrapped,
                max_dec,
                max_dec,
            )
            return ClampedMarkResult(clamped_marks=max_dec, was_clamped=True, message=msg)

        if is_neg_inf:
            if strict:
                raise InvalidMarkError(f"Infinite mark value is invalid: {unwrapped}")
            msg = f"Awarded marks ({unwrapped}) below minimum allowable ({min_dec}). Clamped to {min_dec}."
            logger.warning(
                "Integrity warning: Awarded marks (%s) below minimum allowable marks (%s). Clamping to %s.",
                unwrapped,
                min_dec,
                min_dec,
            )
            return ClampedMarkResult(clamped_marks=min_dec, was_clamped=True, message=msg)

        if is_nan:
            if strict:
                raise InvalidMarkError("NaN mark value is invalid")
            msg = f"Awarded marks (NaN) is invalid. Clamped to {min_dec}."
            logger.warning(
                "Integrity warning: Awarded marks (NaN) is not a valid number. Clamping to %s.",
                min_dec,
            )
            return ClampedMarkResult(clamped_marks=min_dec, was_clamped=True, message=msg)

        marks_dec = cls.to_decimal(unwrapped, quantize=True, places=places, strict=strict, default=min_dec)

        if marks_dec == Decimal("0.00") and marks_dec.is_signed():
            marks_dec = Decimal("0.00")

        if marks_dec < min_dec:
            msg = f"Awarded marks ({marks_dec}) below minimum allowable ({min_dec}). Clamped to {min_dec}."
            logger.warning(
                "Integrity warning: Awarded marks (%s) below minimum allowable marks (%s). Clamping to %s.",
                marks_dec,
                min_dec,
                min_dec,
            )
            return ClampedMarkResult(clamped_marks=min_dec, was_clamped=True, message=msg)

        if marks_dec > max_dec:
            msg = f"Awarded marks ({marks_dec}) exceed maximum allowable ({max_dec}). Clamped to {max_dec}."
            logger.warning(
                "Integrity warning: Awarded marks (%s) exceed criterion max marks (%s). Clamping to %s.",
                marks_dec,
                max_dec,
                max_dec,
            )
            return ClampedMarkResult(clamped_marks=max_dec, was_clamped=True, message=msg)

        return ClampedMarkResult(clamped_marks=marks_dec, was_clamped=False, message=None)

    @classmethod
    def validate_and_clamp_marks(
        cls,
        marks: Any,
        max_marks: Any,
        min_marks: Any = Decimal("0.00"),
        places: Decimal = DEFAULT_PLACES,
        strict: bool = False,
    ) -> ClampedMarkResult:
        """
        Validates mark input and clamps to [min_marks, max_marks].
        """
        return cls.clamp_marks(
            marks=marks,
            max_marks=max_marks,
            min_marks=min_marks,
            places=places,
            strict=strict,
        )

    @classmethod
    def calculate_total_marks(
        cls,
        marks_list: Sequence[Any],
        places: Decimal = DEFAULT_PLACES,
        strict: bool = False,
    ) -> Decimal:
        """
        Sums a list of criterion marks strictly using Decimal arithmetic to prevent IEEE-754 drift.
        Returns exact quantized Decimal total.
        """
        if not marks_list:
            return Decimal("0.00").quantize(places)

        total = Decimal("0")
        for item in marks_list:
            dec_item = cls.to_decimal(item, quantize=False, strict=strict, default=Decimal("0.00"))
            total += dec_item

        return total.quantize(places, rounding=ROUND_HALF_UP)

    @classmethod
    def evaluate_review_flags(
        cls,
        diagram_detected: bool = False,
        ocr_confidence: Optional[Union[float, Decimal, int, str]] = None,
        confidence_threshold: Union[float, Decimal, int, str] = DEFAULT_CONFIDENCE_THRESHOLD,
    ) -> ReviewFlagResult:
        """
        Evaluates fallback review flags for a question chunk segment.
        Automatically flags requires_manual_review = True if:
        1. diagram_detected is True (requires spatial verification)
        2. ocr_confidence is below confidence_threshold (default 0.70 / 70.0%)
        """
        reasons: List[str] = []
        diag_flag = False
        ocr_flag = False

        if diagram_detected:
            diag_flag = True
            reasons.append("[Audit: Hand-drawn diagram detected. Spatial verification required by human teacher.]")

        if ocr_confidence is not None:
            try:
                ocr_dec = Decimal(str(ocr_confidence).strip())
                thresh_dec = Decimal(str(confidence_threshold).strip())

                # Normalize threshold to ratio [0.0, 1.0] if expressed as percentage > 1.0
                norm_thresh = thresh_dec / Decimal("100.0") if thresh_dec > Decimal("1.0") else thresh_dec
                # Normalize confidence to ratio [0.0, 1.0] if expressed as percentage > 1.0
                norm_conf = ocr_dec / Decimal("100.0") if ocr_dec > Decimal("1.0") else ocr_dec

                pct_conf = norm_conf * Decimal("100.0")
                pct_thresh = norm_thresh * Decimal("100.0")

                if norm_conf < norm_thresh:
                    ocr_flag = True
                    reasons.append(
                        f"[Audit: Low OCR confidence ({pct_conf:.1f}% < {pct_thresh:.1f}%). "
                        f"Manual review required for accurate transcription.]"
                    )
            except (InvalidOperation, ValueError, TypeError) as exc:
                logger.warning("Invalid ocr_confidence format %r: %s", ocr_confidence, exc)
                ocr_flag = True
                reasons.append("[Audit: Invalid or unparseable OCR confidence score. Manual review required.]")

        requires_review = diag_flag or ocr_flag
        audit_reason = "\n".join(reasons) if reasons else None

        return ReviewFlagResult(
            requires_manual_review=requires_review,
            audit_reason=audit_reason,
            diagram_flag=diag_flag,
            ocr_flag=ocr_flag,
            audit_reasons=tuple(reasons),
        )


def to_decimal(
    val: Any,
    quantize: bool = True,
    places: Decimal = ArithmeticValidator.DEFAULT_PLACES,
    strict: bool = False,
    default: Decimal = Decimal("0.00"),
) -> Decimal:
    """Module-level helper for ArithmeticValidator.to_decimal."""
    return ArithmeticValidator.to_decimal(val, quantize=quantize, places=places, strict=strict, default=default)


def clamp_marks(
    marks: Any,
    max_marks: Any,
    min_marks: Any = Decimal("0.00"),
    places: Decimal = ArithmeticValidator.DEFAULT_PLACES,
    strict: bool = False,
) -> ClampedMarkResult:
    """Module-level helper for ArithmeticValidator.clamp_marks."""
    return ArithmeticValidator.clamp_marks(marks, max_marks, min_marks, places=places, strict=strict)


def validate_and_clamp_marks(
    marks: Any,
    max_marks: Any,
    min_marks: Any = Decimal("0.00"),
    places: Decimal = ArithmeticValidator.DEFAULT_PLACES,
    strict: bool = False,
) -> ClampedMarkResult:
    """Module-level helper for ArithmeticValidator.validate_and_clamp_marks."""
    return ArithmeticValidator.validate_and_clamp_marks(marks, max_marks, min_marks, places=places, strict=strict)


def calculate_total_marks(
    marks_list: Sequence[Any],
    places: Decimal = ArithmeticValidator.DEFAULT_PLACES,
    strict: bool = False,
) -> Decimal:
    """Module-level helper for ArithmeticValidator.calculate_total_marks."""
    return ArithmeticValidator.calculate_total_marks(marks_list, places=places, strict=strict)


def evaluate_review_flags(
    diagram_detected: bool = False,
    ocr_confidence: Optional[Union[float, Decimal, int, str]] = None,
    confidence_threshold: Union[float, Decimal, int, str] = ArithmeticValidator.DEFAULT_CONFIDENCE_THRESHOLD,
) -> ReviewFlagResult:
    """Module-level helper for ArithmeticValidator.evaluate_review_flags."""
    return ArithmeticValidator.evaluate_review_flags(diagram_detected, ocr_confidence, confidence_threshold)
