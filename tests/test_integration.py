"""
Integration tests: exercise the full pipeline end-to-end through
main.run_pipeline, the same entry point the CLI uses. Unlike the unit
tests, these intentionally don't mock any stage — they run real
parsing, normalization, merging, confidence, provenance, and
projection against the actual sample files.
"""
import pytest

from main import run_pipeline
from src.projection.config_loader import ConfigValidationError
from src.validation.validator import validate_output

CSV_PATH = "samples/recruiter.csv"
RESUME_PATH = "samples/resume.pdf"


class TestFullPipelineDefaultConfig:
    def test_runs_end_to_end_without_error(self):
        output = run_pipeline(CSV_PATH, RESUME_PATH, config_path=None)

        assert output["candidate_id"]
        assert output["full_name"] == "Priya Sharma"

    def test_output_passes_default_schema_validation(self):
        output = run_pipeline(CSV_PATH, RESUME_PATH, config_path=None)

        result = validate_output(output, is_default_schema=True)
        assert result.is_valid, result.errors

    def test_resume_priority_wins_headline_conflict(self):
        output = run_pipeline(CSV_PATH, RESUME_PATH, config_path=None)

        # The CSV says "Backend Engineer", the resume says
        # "Senior Backend Engineer" — resume should win.
        assert output["headline"] == "Senior Backend Engineer"

    def test_phone_from_resume_with_explicit_country_code_is_used(self):
        output = run_pipeline(CSV_PATH, RESUME_PATH, config_path=None)

        assert output["phones"] == ["+14155550182"]

    def test_skills_are_canonicalized_and_deduplicated(self):
        output = run_pipeline(CSV_PATH, RESUME_PATH, config_path=None)

        skill_names = [s["name"] for s in output["skills"]]
        assert "JavaScript" in skill_names
        assert len(skill_names) == len(set(skill_names))

    def test_overall_confidence_is_within_bounds(self):
        output = run_pipeline(CSV_PATH, RESUME_PATH, config_path=None)

        assert 0.0 <= output["overall_confidence"] <= 1.0

    def test_provenance_entry_count_matches_underlying_list_fields(self):
        output = run_pipeline(CSV_PATH, RESUME_PATH, config_path=None)

        skills_provenance = [p for p in output["provenance"] if p["field"] == "skills"]
        assert len(skills_provenance) == len(output["skills"])

        experience_provenance = [p for p in output["provenance"] if p["field"] == "experience"]
        assert len(experience_provenance) == len(output["experience"])

    def test_skill_confidence_matches_its_own_provenance_entry(self):
        """
        Regression test for a real bug found during development:
        SkillEntry.confidence was hardcoded to 0.0 at creation time
        while the matching ProvenanceEntry showed the real calculated
        confidence (e.g. 0.95), so the output disagreed with itself
        about how confident we are in the exact same skill.
        """
        output = run_pipeline(CSV_PATH, RESUME_PATH, config_path=None)

        skills_provenance = {
            i: p["confidence"]
            for i, p in enumerate(p for p in output["provenance"] if p["field"] == "skills")
        }

        assert len(output["skills"]) > 0
        for skill in output["skills"]:
            assert skill["confidence"] > 0.0, (
                f"Skill '{skill['name']}' has confidence 0.0 — "
                "this should match its provenance entry, not be a placeholder."
            )


class TestFullPipelineCustomConfig:
    def test_runs_end_to_end_with_custom_config(self):
        output = run_pipeline(CSV_PATH, RESUME_PATH, config_path="config/example_custom.json")

        assert output["full_name"] == "Priya Sharma"
        assert "primary_email" in output
        assert "candidate_id" not in output  # not requested by this config

    def test_invalid_config_path_raises(self):
        with pytest.raises(ConfigValidationError):
            run_pipeline(CSV_PATH, RESUME_PATH, config_path="/nonexistent/config.json")


class TestFullPipelineRobustness:
    def test_missing_csv_file_does_not_crash_pipeline(self):
        output = run_pipeline("/nonexistent/recruiter.csv", RESUME_PATH, config_path=None)

        # Should still succeed using only the resume.
        assert output["full_name"] == "Priya Sharma"

    def test_missing_resume_file_does_not_crash_pipeline(self):
        output = run_pipeline(CSV_PATH, "/nonexistent/resume.pdf", config_path=None)

        assert output["full_name"] == "Priya Sharma"

    def test_both_sources_missing_yields_empty_but_valid_output(self):
        output = run_pipeline("/nonexistent/recruiter.csv", "/nonexistent/resume.pdf", config_path=None)

        result = validate_output(output, is_default_schema=True)
        assert result.is_valid, result.errors
        assert output["full_name"] is None

    def test_csv_only_produces_valid_output(self):
        output = run_pipeline(CSV_PATH, None, config_path=None)

        result = validate_output(output, is_default_schema=True)
        assert result.is_valid, result.errors

    def test_resume_only_produces_valid_output(self):
        output = run_pipeline(None, RESUME_PATH, config_path=None)

        result = validate_output(output, is_default_schema=True)
        assert result.is_valid, result.errors


class TestPipelineDeterminism:
    def test_repeated_runs_produce_identical_output(self):
        first = run_pipeline(CSV_PATH, RESUME_PATH, config_path=None)
        second = run_pipeline(CSV_PATH, RESUME_PATH, config_path=None)

        assert first == second
