"""
Years-of-experience calculator.

Derives a single years_experience figure from a candidate's merged
ExperienceEntry list. This is deliberately a separate, narrowly-scoped
module rather than inline logic in main.py or the merge engine,
because "sum up date ranges correctly, including overlaps" is its own
small algorithm with its own edge cases worth testing in isolation.

Algorithm: merge overlapping/adjacent (start, end) month-intervals
into a minimal set of non-overlapping intervals, then sum their
lengths. This avoids double-counting a candidate who held two
concurrent roles, or under/over-counting due to summing every entry's
duration independently.
"""
from __future__ import annotations

from datetime import date

from src.schema.canonical import ExperienceEntry
from src.utils.logger import get_logger

logger = get_logger(__name__)


def _to_month_index(yyyy_mm: str) -> int:
    """Convert 'YYYY-MM' into a single comparable integer (year * 12 + month)."""
    year_str, month_str = yyyy_mm.split("-")
    return int(year_str) * 12 + int(month_str)


def calculate_years_experience(
    experience: list[ExperienceEntry], today: date | None = None
) -> float | None:
    """
    Calculate total years of experience from a list of experience entries.

    Args:
        experience: Merged, deduplicated experience entries (the
            record's own `experience` list — already conflict-resolved
            by the merge engine, never raw per-source candidates).
        today: The date to treat as "now" for any entry whose end is
            open (is_current=True). Defaults to the real current date.
            Exposed as a parameter so this function stays pure and
            testable rather than silently depending on wall-clock time.

    Returns:
        Total years of experience, rounded to one decimal place, or
        None if there are no entries with a usable start date. A
        missing or unparseable start date on an entry causes that
        entry to be skipped, not the whole calculation to fail or
        guess — consistent with the project's "honest null over
        wrong-but-confident" principle.
    """
    if today is None:
        today = date.today()

    intervals: list[tuple[int, int]] = []
    current_month_index = today.year * 12 + today.month

    for entry in experience:
        if not entry.start:
            continue

        try:
            start_index = _to_month_index(entry.start)
        except (ValueError, AttributeError):
            logger.debug("Skipping experience entry with unparseable start: %r", entry.start)
            continue

        if entry.is_current or not entry.end:
            end_index = current_month_index
        else:
            try:
                end_index = _to_month_index(entry.end)
            except (ValueError, AttributeError):
                logger.debug("Skipping experience entry with unparseable end: %r", entry.end)
                continue

        if end_index < start_index:
            logger.debug("Skipping experience entry with end before start: %s -> %s", entry.start, entry.end)
            continue

        intervals.append((start_index, end_index))

    if not intervals:
        return None

    merged_months = _merge_intervals_and_sum_months(intervals)

    return round(merged_months / 12, 1)


def _merge_intervals_and_sum_months(intervals: list[tuple[int, int]]) -> int:
    """
    Merge overlapping/adjacent (start, end) month-index intervals and
    return the total number of months covered, counting each month
    exactly once regardless of how many roles overlapped it.
    """
    sorted_intervals = sorted(intervals)
    merged: list[list[int]] = []

    for start, end in sorted_intervals:
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])

    return sum(end - start for start, end in merged)
