"""Unit tests for src/merger/merge_engine.py."""
from src.mapper.canonical_mapper import MappedSource
from src.merger.merge_engine import merge_sources
from src.schema.canonical import EducationEntry, ExperienceEntry, FieldValue, SkillEntry


def _mapped_source(name: str, **field_values) -> MappedSource:
    """Helper: build a MappedSource with FieldValue-wrapped field values."""
    mapped = MappedSource(source_name=name)
    for field_name, value in field_values.items():
        mapped.field_values[field_name] = [FieldValue(value=value, source=name, method="direct_mapping")]
    return mapped


class TestSingleValuedConflictResolution:
    def test_one_source_present_other_absent_takes_the_value(self):
        csv_source = _mapped_source("recruiter_csv", headline="Engineer")
        pdf_source = MappedSource(source_name="resume_pdf")

        record, _, _ = merge_sources([csv_source, pdf_source], candidate_id="id1")

        assert record.headline == "Engineer"

    def test_higher_priority_source_wins_on_conflict(self):
        csv_source = _mapped_source("recruiter_csv", headline="Engineer")
        pdf_source = _mapped_source("resume_pdf", headline="Senior Engineer")

        record, _, _ = merge_sources([csv_source, pdf_source], candidate_id="id1")

        # resume_pdf has higher priority than recruiter_csv.
        assert record.headline == "Senior Engineer"

    def test_neither_source_has_value_yields_none(self):
        csv_source = MappedSource(source_name="recruiter_csv")
        pdf_source = MappedSource(source_name="resume_pdf")

        record, _, _ = merge_sources([csv_source, pdf_source], candidate_id="id1")

        assert record.headline is None

    def test_identical_values_from_both_sources_no_conflict(self):
        csv_source = _mapped_source("recruiter_csv", full_name="Jane Doe")
        pdf_source = _mapped_source("resume_pdf", full_name="Jane Doe")

        record, _, _ = merge_sources([csv_source, pdf_source], candidate_id="id1")

        assert record.full_name == "Jane Doe"

    def test_merge_is_deterministic_across_repeated_runs(self):
        csv_source = _mapped_source("recruiter_csv", headline="Engineer")
        pdf_source = _mapped_source("resume_pdf", headline="Senior Engineer")

        results = [merge_sources([csv_source, pdf_source], candidate_id="id1")[0].headline for _ in range(5)]

        assert len(set(results)) == 1


class TestMultiValuedMerge:
    def test_emails_from_both_sources_are_unioned_and_deduplicated(self):
        csv_source = MappedSource(source_name="recruiter_csv")
        csv_source.add("emails", "jane@example.com", method="direct_mapping")
        pdf_source = MappedSource(source_name="resume_pdf")
        pdf_source.add("emails", "jane@example.com", method="regex_extraction")
        pdf_source.add("emails", "jane.personal@example.com", method="regex_extraction")

        record, _, _ = merge_sources([csv_source, pdf_source], candidate_id="id1")

        assert sorted(record.emails) == ["jane.personal@example.com", "jane@example.com"]

    def test_skills_from_multiple_sources_merge_sources_list(self):
        csv_source = MappedSource(source_name="recruiter_csv")
        csv_source.add("skills", SkillEntry(name="Python", confidence=0.0, sources=["recruiter_csv"]), method="direct_mapping")
        pdf_source = MappedSource(source_name="resume_pdf")
        pdf_source.add("skills", SkillEntry(name="Python", confidence=0.0, sources=["resume_pdf"]), method="canonical_lookup")

        record, _, _ = merge_sources([csv_source, pdf_source], candidate_id="id1")

        assert len(record.skills) == 1
        assert sorted(record.skills[0].sources) == ["recruiter_csv", "resume_pdf"]

    def test_experience_deduplicated_by_company_and_title(self):
        csv_source = MappedSource(source_name="recruiter_csv")
        csv_source.add(
            "experience",
            ExperienceEntry(company="Acme", title="Engineer", is_current=True),
            method="direct_mapping",
        )
        pdf_source = MappedSource(source_name="resume_pdf")
        pdf_source.add(
            "experience",
            ExperienceEntry(company="Acme", title="Engineer", start="2022-01", is_current=True),
            method="heuristic_extraction",
        )

        record, _, _ = merge_sources([csv_source, pdf_source], candidate_id="id1")

        # Same (company, title) from both sources -> exactly one entry,
        # and it should be the higher-priority (resume_pdf) version
        # since it has the richer start date.
        assert len(record.experience) == 1
        assert record.experience[0].start == "2022-01"

    def test_education_deduplicated_by_institution(self):
        csv_source = MappedSource(source_name="recruiter_csv")
        pdf_source = MappedSource(source_name="resume_pdf")
        pdf_source.add(
            "education",
            EducationEntry(institution="MIT", degree="B.S.", end_year=2020),
            method="heuristic_extraction",
        )

        record, _, _ = merge_sources([csv_source, pdf_source], candidate_id="id1")

        assert len(record.education) == 1
        assert record.education[0].institution == "MIT"


class TestProvenanceConsistency:
    def test_winning_values_match_record_exactly_for_experience(self):
        """
        Regression test for a real bug found during development:
        provenance must never describe an experience entry that was
        deduplicated away during merging.
        """
        csv_source = MappedSource(source_name="recruiter_csv")
        csv_source.add(
            "experience",
            ExperienceEntry(company="Acme", title="Engineer", is_current=True),
            method="direct_mapping",
        )
        pdf_source = MappedSource(source_name="resume_pdf")
        pdf_source.add(
            "experience",
            ExperienceEntry(company="Acme", title="Engineer", start="2022-01", is_current=True),
            method="heuristic_extraction",
        )

        record, _, winning_values = merge_sources([csv_source, pdf_source], candidate_id="id1")

        assert len(winning_values["experience"]) == len(record.experience)
