"""
Merge engine: combines multiple sources' MappedSource field values into
a single CanonicalRecord, applying deterministic conflict resolution.

Rules (documented in the design doc, reproduced here for reference):
    1. One source has a value, the other doesn't -> take the value.
    2. Both sources agree -> take either (they're identical).
    3. Both sources conflict -> the higher-priority source wins.
    4. Equal-priority conflict -> the longer/more complete value wins.
    5. Neither has a value -> output None. Never invent a value.

Multi-valued fields (emails, phones, skills, experience, education)
are unioned across sources rather than "won" by one source — every
distinct value contributed by any source is kept, deduplicated.

Source priority is fixed and explicit, not learned or inferred:
    resume_pdf  >  recruiter_csv
A resume is self-authored by the candidate and is treated as more
authoritative than third-party-entered recruiter data.
"""
from __future__ import annotations

from src.mapper.canonical_mapper import MappedSource
from src.schema.canonical import CanonicalRecord, EducationEntry, ExperienceEntry, FieldValue, SkillEntry
from src.utils.logger import get_logger

logger = get_logger(__name__)

# Lower index = higher priority. Any source not listed here is treated
# as lowest priority (appended at the end), so adding a new source type
# never breaks this list — it just needs an explicit position to be
# preferred over existing sources.
SOURCE_PRIORITY: list[str] = ["resume_pdf", "recruiter_csv"]

# Fields that are "single-valued" — exactly one winning value survives
# the merge, decided by the conflict rules above.
SINGLE_VALUED_FIELDS = {"full_name", "headline", "link_linkedin", "link_github", "link_portfolio"}

# Fields that are "multi-valued" — every distinct value from every
# source survives, deduplicated.
MULTI_VALUED_FIELDS = {"emails", "phones", "skills", "experience", "education"}


def _source_rank(source_name: str) -> int:
    """Lower is higher priority. Unknown sources rank last."""
    try:
        return SOURCE_PRIORITY.index(source_name)
    except ValueError:
        return len(SOURCE_PRIORITY)


def _resolve_single_valued(field_name: str, candidates: list[FieldValue]) -> FieldValue | None:
    """
    Apply the single-value conflict resolution rules to a list of
    candidate FieldValues for one canonical field, across all sources.

    Returns the winning FieldValue, or None if there were no candidates.
    """
    if not candidates:
        return None

    if len(candidates) == 1:
        return candidates[0]

    # Rule 2: if all candidates agree on value, it doesn't matter which
    # we keep — but we still prefer the highest-priority source's
    # FieldValue so its `method`/`raw_value` metadata is the one kept.
    distinct_values = {c.value for c in candidates}
    if len(distinct_values) == 1:
        return min(candidates, key=lambda c: _source_rank(c.source))

    # Rule 3: real conflict — sort by (source priority, then value
    # length descending as the tiebreaker for Rule 4) and take the best.
    ranked = sorted(candidates, key=lambda c: (_source_rank(c.source), -len(str(c.value))))
    winner = ranked[0]

    logger.info(
        "Conflict on field '%s': %s",
        field_name,
        {c.source: c.value for c in candidates} | {"winner": winner.source},
    )
    return winner


def _dedupe_strings(candidates: list[FieldValue]) -> list[FieldValue]:
    """Deduplicate string-valued FieldValues by their value, keeping first occurrence."""
    seen: dict[str, FieldValue] = {}
    for c in candidates:
        if c.value not in seen:
            seen[c.value] = c
    # Sorted by value for deterministic output ordering.
    return [seen[k] for k in sorted(seen.keys())]


def _merge_skills(candidates: list[FieldValue]) -> list[FieldValue]:
    """
    Merge SkillEntry FieldValues across sources, unioning sources for
    any skill that appears from more than one source.

    Returns the winning FieldValue per distinct skill name (not the
    raw SkillEntry) so callers — including the provenance builder —
    only ever see what actually survived the merge.
    """
    merged: dict[str, FieldValue] = {}
    contributing_sources: dict[str, set[str]] = {}

    for c in candidates:
        skill: SkillEntry = c.value
        contributing_sources.setdefault(skill.name, set()).add(c.source)
        # Keep the FieldValue from the highest-priority source for each
        # skill name; we'll patch in the full source list afterward.
        if skill.name not in merged or _source_rank(c.source) < _source_rank(merged[skill.name].source):
            merged[skill.name] = c

    winners: list[FieldValue] = []
    for name in sorted(merged.keys()):
        winner = merged[name]
        combined_entry = SkillEntry(
            name=name, confidence=0.0, sources=sorted(contributing_sources[name])
        )
        winners.append(
            FieldValue(value=combined_entry, source=winner.source, method=winner.method, raw_value=winner.raw_value)
        )

    return winners


def _merge_experience(candidates: list[FieldValue]) -> list[FieldValue]:
    """
    Merge ExperienceEntry FieldValues across sources, deduplicating by
    (company, title) so the same role reported by two sources doesn't
    appear twice. When both sources report the same role, prefer the
    entry from the higher-priority source.

    Returns the winning FieldValue per distinct role, so provenance
    only describes roles that actually appear in the final output.
    """
    by_key: dict[tuple[str | None, str | None], FieldValue] = {}
    for c in candidates:
        entry: ExperienceEntry = c.value
        key = (entry.company, entry.title)
        if key not in by_key or _source_rank(c.source) < _source_rank(by_key[key].source):
            by_key[key] = c

    # Sort current role first, then by start date descending (most recent first).
    return sorted(
        by_key.values(),
        key=lambda fv: (not fv.value.is_current, fv.value.start or ""),
        reverse=False,
    )


def _merge_education(candidates: list[FieldValue]) -> list[FieldValue]:
    """
    Merge EducationEntry FieldValues, deduplicating by institution.

    Returns the winning FieldValue per distinct institution, so
    provenance only describes education entries that actually appear
    in the final output.
    """
    by_institution: dict[str | None, FieldValue] = {}
    for c in candidates:
        entry: EducationEntry = c.value
        if entry.institution not in by_institution:
            by_institution[entry.institution] = c
        elif _source_rank(c.source) < _source_rank(by_institution[entry.institution].source):
            by_institution[entry.institution] = c

    return list(by_institution.values())


def merge_sources(
    mapped_sources: list[MappedSource], candidate_id: str
) -> tuple[CanonicalRecord, dict[str, list[FieldValue]], dict[str, FieldValue | list[FieldValue]]]:
    """
    Merge multiple sources' mapped field values into one CanonicalRecord.

    Args:
        mapped_sources: One MappedSource per input source (CSV, PDF, ...).
        candidate_id: Pre-computed identifier for this candidate
            (derived from email by the caller — see main.py).

    Returns:
        A 3-tuple:
            1. The merged CanonicalRecord.
            2. all_candidates: canonical field name -> every FieldValue
               considered during merging (winners and losers alike).
               Needed downstream to score source agreement.
            3. winning_values: canonical field name -> the FieldValue
               (single-valued fields) or list[FieldValue] (multi-valued
               fields) that actually survived into the record. This is
               the exact shape the provenance builder expects.
    """
    all_candidates: dict[str, list[FieldValue]] = {}
    for source in mapped_sources:
        for field_name, values in source.field_values.items():
            all_candidates.setdefault(field_name, []).extend(values)

    record = CanonicalRecord(candidate_id=candidate_id)
    winning_values: dict[str, FieldValue | list[FieldValue]] = {}

    for field_name in SINGLE_VALUED_FIELDS:
        winner = _resolve_single_valued(field_name, all_candidates.get(field_name, []))
        if winner is not None:
            setattr(record, field_name, winner.value)
            winning_values[field_name] = winner

    emails_winners = _dedupe_strings(all_candidates.get("emails", []))
    record.emails = [fv.value for fv in emails_winners]
    winning_values["emails"] = emails_winners

    phones_winners = _dedupe_strings(all_candidates.get("phones", []))
    record.phones = [fv.value for fv in phones_winners]
    winning_values["phones"] = phones_winners

    skills_winners = _merge_skills(all_candidates.get("skills", []))
    record.skills = [fv.value for fv in skills_winners]
    winning_values["skills"] = skills_winners

    experience_winners = _merge_experience(all_candidates.get("experience", []))
    record.experience = [fv.value for fv in experience_winners]
    winning_values["experience"] = experience_winners

    education_winners = _merge_education(all_candidates.get("education", []))
    record.education = [fv.value for fv in education_winners]
    winning_values["education"] = education_winners

    return record, all_candidates, winning_values
