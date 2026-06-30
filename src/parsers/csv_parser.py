"""
Parser for the structured recruiter CSV source.

Expected columns (case-insensitive, order-independent):
    name, email, phone, current_company, title

Any missing column is simply absent from the resulting fields dict —
this parser never invents a value for a column that isn't there.
"""
from __future__ import annotations

import csv
from pathlib import Path

from src.parsers.base import BaseParser, ParsedSource
from src.utils.logger import get_logger

logger = get_logger(__name__)

# We only take the first data row per file. The assignment models one
# candidate per pipeline run; a CSV with multiple rows is out of scope
# for this version (documented in README as a known limitation).
EXPECTED_COLUMNS = {"name", "email", "phone", "current_company", "title"}


class RecruiterCSVParser(BaseParser):
    """Parses a recruiter-exported CSV into a flat field dict."""

    source_name = "recruiter_csv"

    def parse(self, filepath: str) -> ParsedSource:
        """
        Read the CSV at `filepath` and extract the first candidate row.

        Returns:
            A ParsedSource with `fields` populated from whichever
            expected columns were present and non-empty. On any
            failure (missing file, empty file, decode error), returns
            success=False with a descriptive error instead of raising.
        """
        path = Path(filepath)

        if not path.exists():
            return ParsedSource(
                source_name=self.source_name,
                success=False,
                error=f"File not found: {filepath}",
            )

        try:
            with path.open(newline="", encoding="utf-8-sig") as fh:
                reader = csv.DictReader(fh)

                if reader.fieldnames is None:
                    return ParsedSource(
                        source_name=self.source_name,
                        success=False,
                        error="CSV has no header row",
                    )

                # Normalize header names to lowercase/stripped so we're
                # tolerant of "Email", " email ", "EMAIL", etc.
                normalized_headers = {
                    h: h.strip().lower() for h in reader.fieldnames
                }

                row = next(reader, None)
                if row is None:
                    return ParsedSource(
                        source_name=self.source_name,
                        success=False,
                        error="CSV has a header but no data rows",
                    )

        except (csv.Error, UnicodeDecodeError, OSError) as exc:
            logger.warning("Failed to parse CSV %s: %s", filepath, exc)
            return ParsedSource(
                source_name=self.source_name,
                success=False,
                error=f"Could not read CSV: {exc}",
            )

        fields: dict[str, str] = {}
        for raw_header, value in row.items():
            normalized_name = normalized_headers.get(raw_header, "")
            if normalized_name in EXPECTED_COLUMNS and value and value.strip():
                fields[normalized_name] = value.strip()

        if not fields:
            logger.warning("CSV %s parsed but contained no usable fields", filepath)

        return ParsedSource(source_name=self.source_name, fields=fields, success=True)
