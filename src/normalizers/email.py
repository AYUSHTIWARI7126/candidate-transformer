"""
Email normalization.

Email "normalization" here is intentionally narrow: lowercase and
strip whitespace, then validate basic structural shape. We do not
attempt to verify deliverability (DNS/MX lookups) — that's a network
call with its own failure modes and is out of scope for a
deterministic, offline pipeline.
"""
from __future__ import annotations

import re

EMAIL_SHAPE_PATTERN = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")


def normalize_email(raw: str | None) -> str | None:
    """
    Normalize a raw email string: trim, lowercase, validate shape.

    Args:
        raw: The raw email string as extracted from a source.

    Returns:
        The lowercased, trimmed email if it matches a valid email
        shape, otherwise None. We never invent or guess-correct a
        malformed email (e.g. "alice@@example.com" stays rejected
        rather than being silently fixed).
    """
    if not raw or not raw.strip():
        return None

    candidate = raw.strip().lower()

    if not EMAIL_SHAPE_PATTERN.match(candidate):
        return None

    return candidate
