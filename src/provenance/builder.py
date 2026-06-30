"""
Provenance builder.

Walks the merged field candidates and the winning values to produce
one ProvenanceEntry per field, recording exactly where the value came
from, how it was extracted, whether it was transformed, and how
confident we are in it.

This is what makes the pipeline explainable: for any value in the
final output, a reviewer can find its ProvenanceEntry and answer
"why do we believe this?" without reading any code.

Important invariant: this module is the single place that computes
confidence for every field. For list-valued fields whose elements
carry their own confidence attribute (currently: SkillEntry), this
function writes the calculated confidence back into that element so
the record and its provenance can never disagree about a value's
confidence. (Earlier versions of this pipeline computed skill
confidence here but left SkillEntry.confidence at a placeholder 0.0,
producing two different confidence numbers for the same skill in the
same output — see CHANGELOG/README for the writeup of that bug.)
"""
from __future__ import annotations

from src.confidence.calculator import calculate_field_confidence
from src.schema.canonical import FieldValue, ProvenanceEntry, SkillEntry
from src.utils.logger import get_logger

logger = get_logger(__name__)

# Fields where the canonical value differs from the source's raw value
# in a way worth recording explicitly (e.g. "(415) 555-0182" ->
# "+14155550182"). Fields without meaningful transformation (e.g. a
# name passed through unchanged) get transformation=None.
TRANSFORMATION_LABELS: dict[str, str] = {
    "phones": "e164_normalization",
    "emails": "lowercase_trim",
    "skills": "skill_canonicalization",
    "experience": "date_normalization",
    "education": "date_normalization",
}


def build_provenance(
    winning_values: dict[str, FieldValue | list[FieldValue]],
    all_candidates: dict[str, list[FieldValue]],
) -> tuple[list[ProvenanceEntry], dict[str, float]]:
    """
    Build provenance entries and per-field confidence scores.

    As a side effect, for fields whose value type carries its own
    confidence attribute (SkillEntry), this also patches that
    attribute in place with the same confidence value used in the
    returned ProvenanceEntry — see module docstring.

    Args:
        winning_values: Mapping of canonical field name -> the
            FieldValue(s) that survived the merge for that field.
            Single-valued fields map to one FieldValue; multi-valued
            fields map to a list.
        all_candidates: Mapping of canonical field name -> every
            FieldValue that was considered during merging (used to
            compute agreement_count for the confidence calculation).

    Returns:
        A tuple of (list of ProvenanceEntry, dict of field name ->
        confidence score). The confidence dict is also handed to
        calculate_overall_confidence by the caller.
    """
    entries: list[ProvenanceEntry] = []
    per_field_confidence: dict[str, float] = {}

    for field_name, winner in winning_values.items():
        if winner is None:
            continue

        candidates = all_candidates.get(field_name, [])

        if isinstance(winner, list):
            if not winner:
                continue
            confidences = []
            for fv in winner:
                agreement = sum(1 for c in candidates if c.value == fv.value)
                confidence = calculate_field_confidence(fv, agreement_count=agreement)
                confidences.append(confidence)

                if isinstance(fv.value, SkillEntry):
                    # Patch the confidence onto the SkillEntry itself so
                    # the record's own data agrees with provenance —
                    # there is exactly one place this number is computed.
                    fv.value.confidence = confidence

                entries.append(
                    ProvenanceEntry(
                        field=field_name,
                        source=fv.source,
                        method=fv.method,
                        transformation=TRANSFORMATION_LABELS.get(field_name),
                        confidence=confidence,
                    )
                )
            per_field_confidence[field_name] = round(sum(confidences) / len(confidences), 3)
        else:
            agreement = sum(1 for c in candidates if c.value == winner.value)
            confidence = calculate_field_confidence(winner, agreement_count=agreement)
            per_field_confidence[field_name] = confidence
            entries.append(
                ProvenanceEntry(
                    field=field_name,
                    source=winner.source,
                    method=winner.method,
                    transformation=TRANSFORMATION_LABELS.get(field_name),
                    confidence=confidence,
                )
            )

    return entries, per_field_confidence
