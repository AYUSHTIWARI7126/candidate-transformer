"""Unit tests for src/validation/validator.py."""
from src.validation.validator import validate_output


class TestDefaultSchemaValidation:
    def _valid_default_output(self) -> dict:
        return {
            "candidate_id": "abc123",
            "full_name": "Jane Doe",
            "emails": ["jane@example.com"],
            "phones": [],
            "location": {"city": None, "region": None, "country": None},
            "links": {"linkedin": None, "github": None, "portfolio": None, "other": []},
            "headline": "Engineer",
            "years_experience": None,
            "skills": [],
            "experience": [],
            "education": [],
            "overall_confidence": 0.8,
        }

    def test_well_formed_output_is_valid(self):
        result = validate_output(self._valid_default_output(), is_default_schema=True)

        assert result.is_valid is True
        assert result.errors == []

    def test_missing_required_field_is_caught(self):
        output = self._valid_default_output()
        del output["candidate_id"]

        result = validate_output(output, is_default_schema=True)

        assert result.is_valid is False
        assert any("candidate_id" in e for e in result.errors)

    def test_wrong_type_is_caught(self):
        output = self._valid_default_output()
        output["emails"] = "not-a-list"

        result = validate_output(output, is_default_schema=True)

        assert result.is_valid is False
        assert any("emails" in e for e in result.errors)

    def test_empty_candidate_id_is_caught(self):
        output = self._valid_default_output()
        output["candidate_id"] = ""

        result = validate_output(output, is_default_schema=True)

        assert result.is_valid is False

    def test_confidence_out_of_bounds_is_caught(self):
        output = self._valid_default_output()
        output["overall_confidence"] = 1.5

        result = validate_output(output, is_default_schema=True)

        assert result.is_valid is False
        assert any("overall_confidence" in e for e in result.errors)


class TestCustomSchemaValidation:
    def test_simple_custom_output_is_valid(self):
        output = {"name": "Jane Doe", "primary_email": "jane@example.com"}

        result = validate_output(output, is_default_schema=False)

        assert result.is_valid is True

    def test_nested_custom_output_is_valid(self):
        output = {"contact": {"email": "jane@example.com", "phone": None}}

        result = validate_output(output, is_default_schema=False)

        assert result.is_valid is True

    def test_non_dict_output_is_invalid(self):
        result = validate_output(["not", "a", "dict"], is_default_schema=False)

        assert result.is_valid is False
