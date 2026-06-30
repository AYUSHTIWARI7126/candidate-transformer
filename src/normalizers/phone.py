"""
Phone number normalization to E.164 format.

Uses Google's `phonenumbers` library (the same engine behind
libphonenumber) rather than regex, because phone formats vary wildly
across countries and a hand-rolled regex would silently mis-parse a
meaningful fraction of real-world numbers.
"""
from __future__ import annotations

import phonenumbers
from phonenumbers import NumberParseException

from src.utils.logger import get_logger

logger = get_logger(__name__)


def normalize_phone(raw: str | None, default_region: str | None = None) -> str | None:
    """
    Normalize a raw phone string to E.164 format (e.g. "+14155550182").

    Args:
        raw: The raw phone string as extracted from a source. May be
            None, empty, or in any common human-typed format.
        default_region: ISO 3166 alpha-2 region to assume *only* when
            the input has no explicit country code and the caller has
            independent evidence of the candidate's region (e.g. a
            location field from the same source). Deliberately has no
            global default: guessing a region for a bare local number
            ("555-0182") with no supporting evidence produces a
            wrong-but-confident phone number, which is exactly the
            failure mode this pipeline exists to avoid. If the input
            has no country code and no default_region is given, an
            ambiguous local number is rejected (returns None) rather
            than silently normalized against an arbitrary guess.

    Returns:
        The E.164-formatted phone string, or None if `raw` is empty,
        ambiguous (no country code, no trustworthy region hint), or
        cannot be parsed as a valid phone number. Never raises and
        never returns a guessed/partial value.
    """
    if not raw or not raw.strip():
        return None

    try:
        parsed = phonenumbers.parse(raw.strip(), default_region)
    except NumberParseException as exc:
        logger.debug("Could not parse phone %r: %s", raw, exc)
        return None

    if not phonenumbers.is_valid_number(parsed):
        logger.debug("Phone %r parsed but is not a valid number", raw)
        return None

    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
