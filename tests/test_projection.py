"""Unit tests for src/projection/engine.py and config_loader.py."""
import pytest

from src.projection.config_loader import ConfigValidationError, ProjectionConfig, load_config
from src.projection.engine import ProjectionError, project
from src.schema.canonical import CanonicalRecord, ProvenanceEntry, SkillEntry


def _sample_record() -> CanonicalRecord:
    return CanonicalRecord(
        candidate_id="abc123",
        full_name="Jane Doe",
        emails=["jane@example.com"],
        phones=["+14155550100"],
        headline="Engineer",
        skills=[SkillEntry(name="Python", confidence=0.9, sources=["resume_pdf"])],
        provenance=[ProvenanceEntry(field="full_name", source="resume_pdf", method="direct_mapping", transformation=None, confidence=0.9)],
        overall_confidence=0.85,
    )


class TestDefaultProjection:
    def test_default_config_includes_all_top_level_fields(self):
        record = _sample_record()
        config = ProjectionConfig()

        output = project(record, config)

        for key in ("candidate_id", "full_name", "emails", "phones", "skills", "provenance", "overall_confidence"):
            assert key in output

    def test_canonical_record_is_not_mutated_by_projection(self):
        record = _sample_record()
        config = ProjectionConfig()

        project(record, config)

        # The record's own attributes must be untouched after projection.
        assert record.full_name == "Jane Doe"
        assert record.emails == ["jane@example.com"]

    def test_provenance_excluded_when_config_says_so(self):
        record = _sample_record()
        config = ProjectionConfig(include_provenance=False)

        output = project(record, config)

        assert "provenance" not in output

    def test_confidence_excluded_when_config_says_so(self):
        record = _sample_record()
        config = ProjectionConfig(include_confidence=False)

        output = project(record, config)

        assert "overall_confidence" not in output


class TestCustomFieldProjection:
    def test_field_renaming_via_from_key(self):
        record = _sample_record()
        config = load_config(None)
        config = ProjectionConfig(fields=[_field("emails[0]", "primary_email")])

        output = project(record, config)

        assert output["primary_email"] == "jane@example.com"

    def test_skills_list_projection_extracts_names_only(self):
        record = _sample_record()
        config = ProjectionConfig(fields=[_field("skills[].name", "skill_names")])

        output = project(record, config)

        assert output["skill_names"] == ["Python"]

    def test_same_record_projects_differently_under_different_configs(self):
        record = _sample_record()
        default_output = project(record, ProjectionConfig())
        custom_output = project(record, ProjectionConfig(fields=[_field("full_name", "name")]))

        assert "candidate_id" in default_output
        assert "candidate_id" not in custom_output
        assert custom_output["name"] == "Jane Doe"

    def test_on_missing_omit_drops_empty_fields(self):
        record = _sample_record()
        record.headline = None
        config = ProjectionConfig(fields=[_field("headline", "headline")], on_missing="omit")

        output = project(record, config)

        assert "headline" not in output

    def test_on_missing_null_keeps_empty_fields_as_null(self):
        record = _sample_record()
        record.headline = None
        config = ProjectionConfig(fields=[_field("headline", "headline")], on_missing="null")

        output = project(record, config)

        assert output["headline"] is None

    def test_on_missing_error_raises_for_required_field(self):
        record = _sample_record()
        record.headline = None
        config = ProjectionConfig(fields=[_field("headline", "headline", required=True)], on_missing="error")

        with pytest.raises(ProjectionError):
            project(record, config)


class TestConfigLoader:
    def test_no_config_path_returns_default(self):
        config = load_config(None)

        assert config.fields == []
        assert config.on_missing == "null"

    def test_missing_config_file_raises(self):
        with pytest.raises(ConfigValidationError):
            load_config("/nonexistent/config.json")

    def test_invalid_on_missing_value_raises(self, tmp_path):
        bad_config = tmp_path / "bad.json"
        bad_config.write_text('{"on_missing": "explode"}')

        with pytest.raises(ConfigValidationError):
            load_config(str(bad_config))

    def test_field_spec_without_path_raises(self, tmp_path):
        bad_config = tmp_path / "bad.json"
        bad_config.write_text('{"fields": [{"from": "x"}]}')

        with pytest.raises(ConfigValidationError):
            load_config(str(bad_config))


def _field(path: str, output_key: str, required: bool = False):
    from src.projection.config_loader import FieldSpec

    return FieldSpec(path=path, output_key=output_key, required=required)
