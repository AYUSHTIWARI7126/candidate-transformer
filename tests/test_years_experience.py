"""Unit tests for src/derived/years_experience.py."""
from datetime import date

from src.derived.years_experience import calculate_years_experience
from src.schema.canonical import ExperienceEntry

FIXED_TODAY = date(2026, 6, 30)


class TestYearsExperience:
    def test_no_experience_returns_none(self):
        assert calculate_years_experience([], today=FIXED_TODAY) is None

    def test_single_completed_role(self):
        entries = [ExperienceEntry(start="2019-06", end="2021-12")]

        result = calculate_years_experience(entries, today=FIXED_TODAY)

        # 2019-06 to 2021-12 = (2021*12+12) - (2019*12+6) = 30 months = 2.5 years
        assert result == 2.5

    def test_current_role_measured_against_today(self):
        entries = [ExperienceEntry(start="2022-01", is_current=True)]

        result = calculate_years_experience(entries, today=FIXED_TODAY)

        # 2022-01 to 2026-06 = 53 months = ~4.4 years
        assert result == 4.4

    def test_sequential_roles_sum_correctly(self):
        entries = [
            ExperienceEntry(start="2019-06", end="2021-12"),
            ExperienceEntry(start="2022-01", is_current=True),
        ]

        result = calculate_years_experience(entries, today=FIXED_TODAY)

        assert result == 6.9

    def test_overlapping_roles_are_not_double_counted(self):
        """
        Two concurrent roles covering the same period should count
        once, not be summed independently.
        """
        entries = [
            ExperienceEntry(start="2020-01", end="2022-01"),
            ExperienceEntry(start="2021-01", end="2023-01"),  # overlaps the first
        ]

        result = calculate_years_experience(entries, today=FIXED_TODAY)

        # Union of [2020-01, 2022-01] and [2021-01, 2023-01] = [2020-01, 2023-01] = 36 months = 3.0 years
        assert result == 3.0

    def test_entry_with_missing_start_is_skipped_not_fatal(self):
        entries = [
            ExperienceEntry(start=None, end="2021-12"),
            ExperienceEntry(start="2022-01", is_current=True),
        ]

        result = calculate_years_experience(entries, today=FIXED_TODAY)

        # Only the second entry counts; first is skipped, not guessed.
        assert result == 4.4

    def test_entry_with_end_before_start_is_skipped(self):
        entries = [ExperienceEntry(start="2022-01", end="2020-01")]

        result = calculate_years_experience(entries, today=FIXED_TODAY)

        assert result is None

    def test_result_is_deterministic_given_fixed_today(self):
        entries = [ExperienceEntry(start="2019-06", end="2021-12")]

        first = calculate_years_experience(entries, today=FIXED_TODAY)
        second = calculate_years_experience(entries, today=FIXED_TODAY)

        assert first == second
