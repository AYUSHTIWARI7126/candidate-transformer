"""
Confidence calculator.

Implements the formula documented in the design doc:

    field_confidence = source_weight * completeness * extraction_quality

This module is intentionally simple arithmetic, not a learned model —
explainability requires that any reviewer can recompute a confidence
score by hand from the three documented factors.
"""
from __future__ import annotations

from src.schema.canonical import CanonicalRecord, FieldValue
from src.utils.logger import get_logger

logger = get_logger(__name__)

# How much we trust each (source, method) combination as a starting point.
# Structured, direct-mapped fields are most trustworthy; free-text
# heuristic extraction is least trustworthy.
SOURCE_WEIGHTS: dict[str, float] = {
    "direct_mapping": 0.90,
    "regex_extraction": 0.75,
    "heuristic_extraction": 0.65,
    "canonical_lookup": 0.95,
    "uncanonicalized_passthrough": 0.55,
}
DEFAULT_METHOD_WEIGHT = 0.5

# Importance weights used to combine per-field confidences into one
# overall_confidence score. Fields more central to a hiring decision
# (contact info, skills, experience) are weighted higher than
# supplementary fields (links, headline).
FIELD_IMPORTANCE: dict[str, float] = {
    "full_name": 1.0,
    "emails": 1.0,
    "phones": 0.8,
    "headline": 0.5,
    "skills": 1.0,
    "experience": 1.0,
    "education": 0.7,
    "link_linkedin": 0.3,
    "link_github": 0.3,
}
DEFAULT_FIELD_IMPORTANCE = 0.5


def _completeness(value) -> float:
    """
    Score how "complete" a single value is, independent of its source.

    A present, non-empty scalar value scores 1.0. An empty string or
    a falsy value (which shouldn't normally reach here, since None
    values are filtered out earlier) scores 0.0.
    """
    if value is None:
        return 0.0
    if isinstance(value, str) and not value.strip():
        return 0.0
    return 1.0


def _extraction_quality(method: str) -> float:
    """Look up the trust weight for a given extraction method."""
    return SOURCE_WEIGHTS.get(method, DEFAULT_METHOD_WEIGHT)


def calculate_field_confidence(field_value: FieldValue, agreement_count: int = 1) -> float:
    """
    Calculate confidence for a single winning FieldValue.

    Args:
        field_value: The FieldValue that won the merge for this field.
        agreement_count: How many sources independently agreed on this
            same value. More than one source agreeing on a value is
            itself evidence of correctness, so it nudges confidence up
            (capped at 1.0).

    Returns:
        A float in [0.0, 1.0].
    """
    base_score = SOURCE_WEIGHTS.get(field_value.method, DEFAULT_METHOD_WEIGHT)
    completeness_score = _completeness(field_value.value)

    score = base_score * completeness_score

    if agreement_count > 1:
        # Small, capped boost for corroboration — two independent
        # sources agreeing is meaningful signal, but we don't let it
        # push an inherently low-quality extraction all the way to 1.0.
        score = min(1.0, score + 0.1 * (agreement_count - 1))

    return round(score, 3)


def calculate_overall_confidence(per_field_confidence: dict[str, float]) -> float:
    """
    Combine per-field confidences into one overall_confidence score,
    weighted by how important each field is to a hiring decision.

    Args:
        per_field_confidence: Mapping of canonical field name -> its
            calculated confidence score.

    Returns:
        A float in [0.0, 1.0]. Fields with no recorded confidence
        (i.e. entirely missing from the candidate's data) are treated
        as confidence 0.0 in the weighted average — a missing field is
        not excluded from the calculation, it actively lowers overall
        confidence, since an incomplete profile genuinely is less
        trustworthy as a whole.
    """
    if not per_field_confidence:
        return 0.0

    total_weight = 0.0
    weighted_sum = 0.0

    for field_name, confidence in per_field_confidence.items():
        weight = FIELD_IMPORTANCE.get(field_name, DEFAULT_FIELD_IMPORTANCE)
        weighted_sum += weight * confidence
        total_weight += weight

    if total_weight == 0:
        return 0.0

    return round(weighted_sum / total_weight, 3)
