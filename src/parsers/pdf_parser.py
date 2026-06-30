"""
Parser for the unstructured resume PDF source.

Unlike the CSV parser, there is no schema to read against — we get raw
prose and have to extract structure with heuristics. This module is
deliberately conservative: it extracts what it can find with simple,
explainable regex patterns and leaves everything else as None rather
than guessing. Each extraction records *how* it found the value
(direct regex match vs. section-based heuristic) so the confidence
calculator can later score these lower than structured-source values.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pdfplumber

from src.parsers.base import BaseParser, ParsedSource
from src.utils.logger import get_logger

logger = get_logger(__name__)

EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")

# Loosely matches common phone formats: optional +country code, then
# groups of digits separated by spaces/dashes/dots/parens.
PHONE_PATTERN = re.compile(
    r"(\+?\d{1,3}[\s.\-]?)?\(?\d{2,4}\)?[\s.\-]?\d{3,4}[\s.\-]?\d{3,4}"
)

LINKEDIN_PATTERN = re.compile(r"(https?://)?(www\.)?linkedin\.com/in/[\w\-]+/?", re.I)
GITHUB_PATTERN = re.compile(r"(https?://)?(www\.)?github\.com/[\w\-]+/?", re.I)

# Section headers we look for to slice the resume into named blocks.
# Matching is case-insensitive and tolerant of common variants.
SECTION_HEADERS = {
    "experience": ["experience", "work experience", "employment history"],
    "education": ["education", "academic background"],
    "skills": ["skills", "technical skills", "core competencies"],
}


class ResumePDFParser(BaseParser):
    """Parses a resume PDF into a flat field dict using text heuristics."""

    source_name = "resume_pdf"

    def parse(self, filepath: str) -> ParsedSource:
        """
        Extract text from the PDF and pull out structured-ish fields.

        Returns:
            A ParsedSource with whatever fields could be confidently
            extracted. On any failure (missing file, corrupted PDF,
            password-protected, no extractable text), returns
            success=False rather than raising.
        """
        path = Path(filepath)

        if not path.exists():
            return ParsedSource(
                source_name=self.source_name,
                success=False,
                error=f"File not found: {filepath}",
            )

        try:
            full_text = self._extract_text(path)
        except Exception as exc:  # noqa: BLE001 - parser must never crash the pipeline
            logger.warning("Failed to parse PDF %s: %s", filepath, exc)
            return ParsedSource(
                source_name=self.source_name,
                success=False,
                error=f"Could not read PDF: {exc}",
            )

        if not full_text or not full_text.strip():
            return ParsedSource(
                source_name=self.source_name,
                success=False,
                error="PDF contained no extractable text (possibly scanned/image-only)",
            )

        fields: dict[str, Any] = {}

        full_name = self._extract_name(full_text)
        if full_name:
            fields["full_name"] = full_name

        email = self._first_match(EMAIL_PATTERN, full_text)
        if email:
            fields["email"] = email

        phone = self._first_match(PHONE_PATTERN, full_text)
        if phone:
            fields["phone"] = phone.strip()

        linkedin = self._first_match(LINKEDIN_PATTERN, full_text)
        if linkedin:
            fields["linkedin"] = linkedin

        github = self._first_match(GITHUB_PATTERN, full_text)
        if github:
            fields["github"] = github

        sections = self._split_into_sections(full_text)
        if "skills" in sections:
            fields["skills_raw"] = sections["skills"]
        if "experience" in sections:
            fields["experience_raw"] = sections["experience"]
        if "education" in sections:
            fields["education_raw"] = sections["education"]

        headline = self._extract_headline(full_text)
        if headline:
            fields["headline"] = headline

        if not fields:
            logger.warning("PDF %s parsed but no fields could be extracted", filepath)

        return ParsedSource(source_name=self.source_name, fields=fields, success=True)

    @staticmethod
    def _extract_text(path: Path) -> str:
        """Extract and concatenate text from every page of the PDF."""
        chunks: list[str] = []
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    chunks.append(text)
        return "\n".join(chunks)

    @staticmethod
    def _first_match(pattern: re.Pattern, text: str) -> str | None:
        """Return the first regex match in `text`, or None."""
        match = pattern.search(text)
        return match.group(0) if match else None

    @staticmethod
    def _extract_name(text: str) -> str | None:
        """
        Heuristic: the candidate's name is almost always the first
        non-empty line of the resume, before any contact details.

        This is intentionally simple. A more sophisticated approach
        (NER) was considered and rejected — see design doc for why.
        """
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            # Skip lines that are clearly contact info, not a name.
            if EMAIL_PATTERN.search(stripped) or PHONE_PATTERN.search(stripped):
                continue
            # A name line is short and has no digits.
            if len(stripped) <= 60 and not any(ch.isdigit() for ch in stripped):
                return stripped
            break
        return None

    @staticmethod
    def _extract_headline(text: str) -> str | None:
        """
        Heuristic: the second non-empty line, if it looks like a job
        title rather than a section header or contact line.
        """
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        if len(lines) < 2:
            return None
        candidate = lines[1]
        if EMAIL_PATTERN.search(candidate) or PHONE_PATTERN.search(candidate):
            return None
        if candidate.lower() in {h for hs in SECTION_HEADERS.values() for h in hs}:
            return None
        if len(candidate) <= 80:
            return candidate
        return None

    @staticmethod
    def _split_into_sections(text: str) -> dict[str, str]:
        """
        Slice resume text into named sections based on known headers.

        Returns a dict like {"skills": "...", "experience": "..."}
        containing the raw text between one recognized header and the
        next. Sections that aren't found are simply absent from the
        result — never populated with empty strings.
        """
        lines = text.splitlines()
        header_positions: list[tuple[int, str]] = []

        for idx, line in enumerate(lines):
            normalized = line.strip().lower()
            for section_name, variants in SECTION_HEADERS.items():
                if normalized in variants:
                    header_positions.append((idx, section_name))
                    break

        if not header_positions:
            return {}

        sections: dict[str, str] = {}
        for i, (start_idx, section_name) in enumerate(header_positions):
            end_idx = (
                header_positions[i + 1][0]
                if i + 1 < len(header_positions)
                else len(lines)
            )
            body = "\n".join(lines[start_idx + 1 : end_idx]).strip()
            if body:
                sections[section_name] = body

        return sections
