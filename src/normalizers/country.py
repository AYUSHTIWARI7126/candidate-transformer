"""
Country normalization to ISO 3166 alpha-2 codes.

Uses `pycountry` for lookup rather than a hand-maintained dict, since
pycountry already encodes the full ISO 3166 standard including common
variant names ("USA", "United States", "U.S.A.").
"""
from __future__ import annotations

import pycountry

from src.utils.logger import get_logger

logger = get_logger(__name__)

# A few common informal names/abbreviations that pycountry's fuzzy
# search doesn't reliably catch. Kept small and explicit rather than
# trying to enumerate every possible variant.
MANUAL_ALIASES: dict[str, str] = {
    "usa": "US",
    "u.s.a.": "US",
    "u.s.": "US",
    "united states of america": "US",
    "uk": "GB",
    "u.k.": "GB",
    "great britain": "GB",
    "uae": "AE",
}


def normalize_country(raw: str | None) -> str | None:
    """
    Normalize a raw country string to its ISO 3166 alpha-2 code.

    Args:
        raw: Raw country name as extracted from a source, e.g.
            "United States", "USA", "India".

    Returns:
        The two-letter ISO code (e.g. "US", "IN"), or None if `raw`
        is empty. If the country cannot be resolved, the original
        (trimmed) string is returned as-is rather than None — an
        unrecognized country name is still useful information to a
        recruiter, even if we can't normalize it. The confidence
        calculator treats a non-two-letter result as lower confidence.
    """
    if not raw or not raw.strip():
        return None

    cleaned = raw.strip()
    lookup_key = cleaned.lower()

    if lookup_key in MANUAL_ALIASES:
        return MANUAL_ALIASES[lookup_key]

    # Already a valid alpha-2 code.
    if len(cleaned) == 2:
        country = pycountry.countries.get(alpha_2=cleaned.upper())
        if country:
            return country.alpha_2

    try:
        matches = pycountry.countries.search_fuzzy(cleaned)
    except LookupError:
        logger.debug("Could not resolve country %r", raw)
        return cleaned

    if matches:
        return matches[0].alpha_2

    return cleaned
