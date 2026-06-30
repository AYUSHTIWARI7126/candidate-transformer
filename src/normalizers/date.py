"""
Date normalization to canonical YYYY-MM format.

Resumes express dates in dozens of human formats ("Jan 2022", "2022",
"January, 2022"). We normalize all of these to "YYYY-MM" so downstream
consumers can sort and diff dates without re-parsing free text.

"Present" / "Current" are handled specially: they don't normalize to
a date at all, they set `is_current=True` on the caller's side (see
NormalizedDate.is_current). Storing "Present" as a date string would
make date arithmetic impossible downstream.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from dateutil import parser as dateutil_parser
from dateutil.parser import ParserError

from src.utils.logger import get_logger

logger = get_logger(__name__)

CURRENT_MARKERS = {"present", "current", "now", "ongoing"}

# Confidence penalty applied when only a year was given and we had to
# default the month. Used by the confidence calculator downstream.
YEAR_ONLY_PENALTY = 0.2

# Anchor date used to fill in any field dateutil can't determine from
# the input (e.g. day-of-month, which we don't care about anyway since
# our canonical format is YYYY-MM). Fixed rather than datetime.now()
# to keep parsing deterministic and independent of when the pipeline runs.
_DEFAULT_ANCHOR = datetime(2000, 1, 1)


@dataclass(frozen=True)
class NormalizedDate:
    """
    Result of normalizing a raw date string.

    Attributes:
        value: "YYYY-MM" string, or None if the input was empty/unparseable.
        is_current: True if the input was a "Present"-style marker.
        month_was_inferred: True if the input had no month and we
            defaulted to "01" — signals the confidence calculator to
            apply a penalty.
    """
    value: str | None
    is_current: bool = False
    month_was_inferred: bool = False


def normalize_date(raw: str | None) -> NormalizedDate:
    """
    Normalize a raw date string to canonical YYYY-MM.

    Args:
        raw: The raw date string, e.g. "Jan 2022", "2022", "Present".

    Returns:
        A NormalizedDate. Never raises; unparseable input yields
        value=None rather than a guessed date.
    """
    if not raw or not raw.strip():
        return NormalizedDate(value=None)

    cleaned = raw.strip()

    if cleaned.lower() in CURRENT_MARKERS:
        return NormalizedDate(value=None, is_current=True)

    # If the string is just a 4-digit year, dateutil would default to
    # today's month/day, which is wrong — we want to default to "01"
    # explicitly and flag that the month was inferred.
    if cleaned.isdigit() and len(cleaned) == 4:
        return NormalizedDate(value=f"{cleaned}-01", month_was_inferred=True)

    try:
        parsed = dateutil_parser.parse(cleaned, default=_DEFAULT_ANCHOR)
    except (ParserError, ValueError, OverflowError) as exc:
        logger.debug("Could not parse date %r: %s", raw, exc)
        return NormalizedDate(value=None)

    return NormalizedDate(value=parsed.strftime("%Y-%m"))
