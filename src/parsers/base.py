"""
Abstract base for all source parsers.

Why an abstract base class at all: the pipeline needs to treat the CSV
parser and the PDF parser identically from the outside — "give me a
ParsedSource, or tell me you couldn't." This is what lets main.py loop
over sources without caring what kind they are, and what lets us add
a third source type later (e.g. LinkedIn API) without touching any
other module.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ParsedSource:
    """
    The raw, source-specific output of a parser, before normalization
    or canonical mapping.

    Attributes:
        source_name: Identifier for this source, e.g. "recruiter_csv".
        fields: A flat dict of field_name -> raw value, using the
            *source's own* field names (not yet mapped to canonical
            names — that happens in the canonical mapper).
        success: False if parsing failed entirely (e.g. file missing,
            corrupted). When False, `fields` is empty and the pipeline
            treats this source as absent rather than crashing.
        error: Human-readable reason parsing failed, if it did.
    """
    source_name: str
    fields: dict[str, Any] = field(default_factory=dict)
    success: bool = True
    error: str | None = None


class BaseParser(ABC):
    """
    Contract every source parser must implement.

    A parser's only job is: read a file, extract whatever fields it can
    find, and return a ParsedSource. It must never raise — failures are
    reported via ParsedSource.success = False so the pipeline can
    continue with remaining sources (the assignment's robustness
    requirement: a bad source must not crash the run).
    """

    source_name: str = "base"

    @abstractmethod
    def parse(self, filepath: str) -> ParsedSource:
        """
        Parse the given file and return a ParsedSource.

        Implementations must catch their own exceptions and return
        ParsedSource(success=False, error=...) rather than propagating
        the exception, so callers never need to wrap this in try/except.
        """
        raise NotImplementedError
