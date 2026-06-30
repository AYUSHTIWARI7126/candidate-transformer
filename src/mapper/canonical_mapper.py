"""
Canonical mapper: translates a single source's raw fields into a set
of normalized FieldValue objects keyed by canonical field name.

This is the *only* module that knows the mapping between a source's
own field names (e.g. CSV's "current_company") and our canonical
schema names (e.g. "experience[0].company"). Every other module
downstream — merge, confidence, provenance, projection — works
exclusively in canonical field names and never needs to know which
source originally used which label.

Each source produces a `MappedSource`: a dict of canonical field name
-> list of FieldValue (a list because some fields, like skills or
emails, are inherently multi-valued even from a single source).
"""
from __future__ import annotations

from dataclasses import dataclass, field as dc_field

from src.normalizers.country import normalize_country
from src.normalizers.date import normalize_date
from src.normalizers.email import normalize_email
from src.normalizers.phone import normalize_phone
from src.normalizers.skills import canonicalize_skill_list
from src.parsers.base import ParsedSource
from src.schema.canonical import EducationEntry, ExperienceEntry, FieldValue, SkillEntry
from src.utils.logger import get_logger

logger = get_logger(__name__)


@dataclass
class MappedSource:
    """
    One source's contribution to the canonical record, after
    normalization, before merging with other sources.
    """
    source_name: str
    field_values: dict[str, list[FieldValue]] = dc_field(default_factory=dict)

    def add(self, canonical_field: str, value, method: str, raw_value=None) -> None:
        """Append a FieldValue for `canonical_field`, skipping None values."""
        if value is None:
            return
        self.field_values.setdefault(canonical_field, []).append(
            FieldValue(value=value, source=self.source_name, method=method, raw_value=raw_value)
        )


def map_csv_source(parsed: ParsedSource) -> MappedSource:
    """
    Map a parsed recruiter CSV source into canonical field values.

    CSV fields are a direct, structured mapping — every value here
    gets method="direct_mapping" since there's no inference involved,
    just a column-name translation and a normalization pass.
    """
    mapped = MappedSource(source_name=parsed.source_name)

    if not parsed.success:
        return mapped

    fields = parsed.fields

    if "name" in fields:
        mapped.add("full_name", fields["name"], method="direct_mapping")

    if "email" in fields:
        normalized = normalize_email(fields["email"])
        mapped.add("emails", normalized, method="direct_mapping", raw_value=fields["email"])

    if "phone" in fields:
        normalized = normalize_phone(fields["phone"])
        mapped.add("phones", normalized, method="direct_mapping", raw_value=fields["phone"])

    if "title" in fields:
        mapped.add("headline", fields["title"], method="direct_mapping")

    if "current_company" in fields:
        entry = ExperienceEntry(company=fields["current_company"], title=fields.get("title"), is_current=True)
        mapped.add("experience", entry, method="direct_mapping")

    return mapped


def map_resume_source(parsed: ParsedSource) -> MappedSource:
    """
    Map a parsed resume PDF source into canonical field values.

    Resume fields come from regex/heuristic extraction, so most values
    here use method="regex_extraction" rather than "direct_mapping" —
    this distinction matters to the confidence calculator, since a
    regex-extracted value is inherently less certain than a value read
    from a known CSV column.
    """
    mapped = MappedSource(source_name=parsed.source_name)

    if not parsed.success:
        return mapped

    fields = parsed.fields

    if "full_name" in fields:
        mapped.add("full_name", fields["full_name"], method="heuristic_extraction")

    if "email" in fields:
        normalized = normalize_email(fields["email"])
        mapped.add("emails", normalized, method="regex_extraction", raw_value=fields["email"])

    if "phone" in fields:
        normalized = normalize_phone(fields["phone"])
        mapped.add("phones", normalized, method="regex_extraction", raw_value=fields["phone"])

    if "linkedin" in fields:
        mapped.add("link_linkedin", fields["linkedin"], method="regex_extraction")

    if "github" in fields:
        mapped.add("link_github", fields["github"], method="regex_extraction")

    if "headline" in fields:
        mapped.add("headline", fields["headline"], method="heuristic_extraction")

    if "skills_raw" in fields:
        raw_skills = [s.strip() for s in fields["skills_raw"].replace("\n", ",").split(",")]
        canonical_skills = canonicalize_skill_list(raw_skills)
        for name, was_known in canonical_skills:
            confidence_method = "canonical_lookup" if was_known else "uncanonicalized_passthrough"
            entry = SkillEntry(name=name, confidence=0.0, sources=[parsed.source_name])
            mapped.add("skills", entry, method=confidence_method)

    if "experience_raw" in fields:
        for entry in _parse_experience_block(fields["experience_raw"]):
            mapped.add("experience", entry, method="heuristic_extraction")

    if "education_raw" in fields:
        for entry in _parse_education_block(fields["education_raw"]):
            mapped.add("education", entry, method="heuristic_extraction")

    return mapped


def _parse_experience_block(raw_block: str) -> list[ExperienceEntry]:
    """
    Heuristically parse the resume's "Experience" section text into
    structured entries.

    Expected line shape (one entry per pair of lines):
        "<Title>, <Company> — <Start> to <End/Present>"
        "<one-line summary>"

    This is intentionally simple pattern matching rather than an NLP
    model — see design doc for the rationale. Lines that don't match
    the expected shape are skipped rather than guessed at.
    """
    entries: list[ExperienceEntry] = []
    lines = [l.strip() for l in raw_block.splitlines() if l.strip()]

    i = 0
    while i < len(lines):
        line = lines[i]
        if "—" in line or " to " in line:
            entry = _parse_experience_header(line)
            if entry:
                # The next line, if it isn't itself a header, is the summary.
                if i + 1 < len(lines) and not ("—" in lines[i + 1] or " to " in lines[i + 1]):
                    entry.summary = lines[i + 1]
                    i += 1
                entries.append(entry)
        i += 1

    return entries


def _parse_experience_header(line: str) -> ExperienceEntry | None:
    """Parse one '<Title>, <Company> — <Start> to <End>' header line."""
    if "—" not in line:
        return None

    role_part, date_part = line.split("—", 1)
    role_tokens = [t.strip() for t in role_part.split(",", 1)]
    title = role_tokens[0] if role_tokens else None
    company = role_tokens[1] if len(role_tokens) > 1 else None

    date_part = date_part.strip()
    if " to " in date_part:
        start_raw, end_raw = date_part.split(" to ", 1)
    else:
        start_raw, end_raw = date_part, None

    start = normalize_date(start_raw)
    end = normalize_date(end_raw) if end_raw else normalize_date(None)

    return ExperienceEntry(
        company=company,
        title=title,
        start=start.value,
        end=end.value,
        is_current=end.is_current,
    )


def _parse_education_block(raw_block: str) -> list[EducationEntry]:
    """
    Heuristically parse the resume's "Education" section text.

    Expected line shape:
        "<Degree> in <Field>, <Institution> — <End Year>"
    """
    entries: list[EducationEntry] = []

    for line in raw_block.splitlines():
        line = line.strip()
        if not line:
            continue

        end_year = None
        main_part = line
        if "—" in line:
            main_part, year_part = line.rsplit("—", 1)
            year_part = year_part.strip()
            if year_part.isdigit():
                end_year = int(year_part)

        parts = [p.strip() for p in main_part.split(",")]
        degree_field = parts[0] if parts else None
        institution = parts[1] if len(parts) > 1 else None

        degree, field_of_study = None, None
        if degree_field and " in " in degree_field:
            degree, field_of_study = (p.strip() for p in degree_field.split(" in ", 1))
        else:
            degree = degree_field

        entries.append(
            EducationEntry(
                institution=institution,
                degree=degree,
                field=field_of_study,
                end_year=end_year,
            )
        )

    return entries
