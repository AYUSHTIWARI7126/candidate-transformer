"""Unit tests for src/normalizers/*."""
from src.normalizers.country import normalize_country
from src.normalizers.date import normalize_date
from src.normalizers.email import normalize_email
from src.normalizers.phone import normalize_phone
from src.normalizers.skills import canonicalize_skill, canonicalize_skill_list


class TestPhoneNormalizer:
    def test_normalizes_us_number_with_explicit_country_code(self):
        assert normalize_phone("+1 415 555 0182") == "+14155550182"

    def test_normalizes_with_default_region_when_given(self):
        assert normalize_phone("(415) 555-0182", default_region="US") == "+14155550182"

    def test_ambiguous_number_without_region_returns_none(self):
        # No country code, no default_region supplied -> must not guess.
        assert normalize_phone("(415) 555-0182") is None

    def test_invalid_phone_returns_none(self):
        assert normalize_phone("not a phone number") is None

    def test_none_input_returns_none(self):
        assert normalize_phone(None) is None

    def test_empty_string_returns_none(self):
        assert normalize_phone("   ") is None


class TestEmailNormalizer:
    def test_lowercases_and_trims(self):
        assert normalize_email("  Alice.Smith@Example.COM  ") == "alice.smith@example.com"

    def test_rejects_malformed_email(self):
        assert normalize_email("not-an-email") is None

    def test_rejects_double_at(self):
        assert normalize_email("alice@@example.com") is None

    def test_none_input_returns_none(self):
        assert normalize_email(None) is None


class TestDateNormalizer:
    def test_parses_month_year(self):
        result = normalize_date("Jan 2022")
        assert result.value == "2022-01"
        assert result.month_was_inferred is False

    def test_year_only_defaults_month_and_flags_inference(self):
        result = normalize_date("2022")
        assert result.value == "2022-01"
        assert result.month_was_inferred is True

    def test_present_marker_sets_is_current(self):
        result = normalize_date("Present")
        assert result.value is None
        assert result.is_current is True

    def test_unparseable_date_returns_none_value(self):
        result = normalize_date("not a date at all !!")
        assert result.value is None
        assert result.is_current is False

    def test_none_input_returns_none_value(self):
        result = normalize_date(None)
        assert result.value is None


class TestSkillCanonicalizer:
    def test_known_alias_maps_to_canonical_name(self):
        canonical, was_known = canonicalize_skill("JS")
        assert canonical == "JavaScript"
        assert was_known is True

    def test_unknown_skill_preserved_not_dropped(self):
        canonical, was_known = canonicalize_skill("SomeRandomTool")
        assert canonical == "SomeRandomTool"
        assert was_known is False

    def test_lowercase_unknown_skill_is_title_cased(self):
        canonical, was_known = canonicalize_skill("somelowercasetool")
        assert canonical == "Somelowercasetool"
        assert was_known is False

    def test_list_deduplicates_aliases_to_one_canonical_entry(self):
        result = canonicalize_skill_list(["JS", "JavaScript", "js"])
        assert result == [("JavaScript", True)]

    def test_list_is_sorted_deterministically(self):
        result = canonicalize_skill_list(["Python", "AWS", "Docker"])
        names = [name for name, _ in result]
        assert names == sorted(names)

    def test_empty_strings_in_list_are_skipped(self):
        result = canonicalize_skill_list(["Python", "", "   "])
        assert result == [("Python", True)]


class TestCountryNormalizer:
    def test_full_name_resolves_to_alpha2(self):
        assert normalize_country("India") == "IN"

    def test_abbreviation_resolves_to_alpha2(self):
        assert normalize_country("USA") == "US"

    def test_already_valid_alpha2_passes_through(self):
        assert normalize_country("GB") == "GB"

    def test_unresolvable_country_passed_through_as_is(self):
        assert normalize_country("Atlantis") == "Atlantis"

    def test_none_input_returns_none(self):
        assert normalize_country(None) is None
