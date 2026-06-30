"""Unit tests for src/confidence/calculator.py."""
from src.confidence.calculator import calculate_field_confidence, calculate_overall_confidence
from src.schema.canonical import FieldValue


class TestFieldConfidence:
    def test_direct_mapping_scores_higher_than_heuristic_extraction(self):
        direct = FieldValue(value="Engineer", source="recruiter_csv", method="direct_mapping")
        heuristic = FieldValue(value="Engineer", source="resume_pdf", method="heuristic_extraction")

        assert calculate_field_confidence(direct) > calculate_field_confidence(heuristic)

    def test_agreement_across_sources_boosts_confidence(self):
        fv = FieldValue(value="Engineer", source="resume_pdf", method="heuristic_extraction")

        single_source_score = calculate_field_confidence(fv, agreement_count=1)
        multi_source_score = calculate_field_confidence(fv, agreement_count=2)

        assert multi_source_score > single_source_score

    def test_agreement_boost_is_capped_at_one(self):
        fv = FieldValue(value="x", source="recruiter_csv", method="direct_mapping")

        score = calculate_field_confidence(fv, agreement_count=10)

        assert score <= 1.0

    def test_unknown_method_uses_default_weight(self):
        fv = FieldValue(value="x", source="some_new_source", method="mystery_method")

        score = calculate_field_confidence(fv)

        assert 0.0 < score <= 1.0


class TestOverallConfidence:
    def test_empty_input_returns_zero(self):
        assert calculate_overall_confidence({}) == 0.0

    def test_all_high_confidence_fields_yield_high_overall(self):
        result = calculate_overall_confidence({"full_name": 0.95, "emails": 0.95, "skills": 0.95})

        assert result > 0.9

    def test_important_field_being_low_pulls_overall_down(self):
        high_only = calculate_overall_confidence({"full_name": 0.95})
        high_plus_low_important_field = calculate_overall_confidence({"full_name": 0.95, "emails": 0.1})

        assert high_plus_low_important_field < high_only

    def test_result_is_bounded_between_zero_and_one(self):
        result = calculate_overall_confidence({"full_name": 1.0, "skills": 1.0})

        assert 0.0 <= result <= 1.0
