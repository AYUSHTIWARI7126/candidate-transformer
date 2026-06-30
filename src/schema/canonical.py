"""
Canonical internal schema for a candidate record.

This is the single internal representation that every pipeline stage
reads from and writes to. It is deliberately separate from the output
JSON shape — the projection layer (src/projection/engine.py) is the
only place that knows about the user-facing/output format.

Design note: every field that can come from multiple sources carries
its value alongside a `FieldValue` wrapper so we can track *where*
each piece of data came from and *how confident* we are in it,
without polluting the merge/normalization logic with that bookkeeping.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass(frozen=True)
class FieldValue:
    """
    A single candidate value for a field, tagged with where it came from.

    This is the atomic unit the merge engine operates on. Before merging,
    each source contributes zero or more FieldValue instances per field.
    After merging, exactly one FieldValue (or a list, for multi-valued
    fields like skills/emails) survives into the canonical record.

    Attributes:
        value: The normalized value itself (already normalized by the
            time it reaches this wrapper — FieldValue does not normalize).
        source: Which input source produced this value, e.g. "recruiter_csv"
            or "resume_pdf".
        method: How the value was extracted, e.g. "direct_mapping",
            "regex_extraction", "inferred".
        raw_value: The original, pre-normalization value, kept for
            debugging and provenance display.
    """
    value: Any
    source: str
    method: str
    raw_value: Any = None


@dataclass
class ExperienceEntry:
    """One job/role entry in a candidate's work history."""
    company: Optional[str] = None
    title: Optional[str] = None
    start: Optional[str] = None       # YYYY-MM or None
    end: Optional[str] = None         # YYYY-MM or None
    is_current: bool = False
    summary: Optional[str] = None


@dataclass
class EducationEntry:
    """One education entry in a candidate's history."""
    institution: Optional[str] = None
    degree: Optional[str] = None
    field: Optional[str] = None
    end_year: Optional[int] = None


@dataclass
class SkillEntry:
    """A single canonicalized skill with confidence and source tracking."""
    name: str
    confidence: float
    sources: list[str] = field(default_factory=list)


@dataclass
class ProvenanceEntry:
    """
    Explains where one output field's value came from.

    This is what makes the pipeline explainable: for any field in the
    final output, you can find the matching ProvenanceEntry and answer
    "where did this come from, how was it extracted, how confident
    are we, and was it transformed?"
    """
    field: str
    source: str
    method: str
    transformation: Optional[str]
    confidence: float


@dataclass
class CanonicalRecord:
    """
    The fully merged, normalized, internal representation of one candidate.

    This is built once per candidate by the pipeline (parse -> normalize ->
    map -> merge -> score -> attach provenance) and is never mutated by the
    projection layer. The projection engine reads from this record but
    produces a *new* output dict — it does not write back into this object.
    """
    candidate_id: str
    full_name: Optional[str] = None
    emails: list[str] = field(default_factory=list)
    phones: list[str] = field(default_factory=list)

    location_city: Optional[str] = None
    location_region: Optional[str] = None
    location_country: Optional[str] = None  # ISO 3166 alpha-2

    link_linkedin: Optional[str] = None
    link_github: Optional[str] = None
    link_portfolio: Optional[str] = None
    links_other: list[str] = field(default_factory=list)

    headline: Optional[str] = None
    years_experience: Optional[float] = None

    skills: list[SkillEntry] = field(default_factory=list)
    experience: list[ExperienceEntry] = field(default_factory=list)
    education: list[EducationEntry] = field(default_factory=list)

    provenance: list[ProvenanceEntry] = field(default_factory=list)
    overall_confidence: float = 0.0
