"""
Command-line entry point for the Multi-Source Candidate Data Transformer.

Usage:
    python main.py --csv samples/recruiter.csv --resume samples/resume.pdf
    python main.py --csv samples/recruiter.csv --resume samples/resume.pdf --config config/example_custom.json
    python main.py --csv samples/recruiter.csv --resume samples/resume.pdf --output output/result.json

This module's only job is orchestration: wire the pipeline stages
together in order and handle CLI argument parsing / output writing.
All actual logic lives in src/ — main.py should stay thin enough to
read top to bottom in under a minute.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from src.confidence.calculator import calculate_overall_confidence
from src.derived.years_experience import calculate_years_experience
from src.mapper.canonical_mapper import map_csv_source, map_resume_source
from src.merger.merge_engine import merge_sources
from src.parsers.csv_parser import RecruiterCSVParser
from src.parsers.pdf_parser import ResumePDFParser
from src.projection.config_loader import ConfigValidationError, load_config
from src.projection.engine import ProjectionError, project
from src.provenance.builder import build_provenance
from src.utils.logger import get_logger
from src.validation.validator import validate_output

logger = get_logger(__name__)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Define and parse CLI arguments."""
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="Transform multi-source candidate data into one canonical, explainable profile.",
    )
    parser.add_argument("--csv", help="Path to the recruiter CSV file.")
    parser.add_argument("--resume", help="Path to the resume PDF file.")
    parser.add_argument("--config", default=None, help="Path to a runtime projection config JSON (default: built-in default schema).")
    parser.add_argument("--output", default=None, help="Path to write the output JSON. If omitted, prints to stdout.")
    return parser.parse_args(argv)


def derive_candidate_id(emails: list[str], full_name: str | None) -> str:
    """
    Derive a stable candidate_id.

    Email is preferred since it's the most stable unique identifier
    across sources (see design doc). If no email is available, we
    fall back to a hash of the full name — clearly worse, but still
    deterministic, which matters more than "looking nicer" here.
    """
    if emails:
        basis = emails[0]
    elif full_name:
        basis = full_name
    else:
        basis = "unknown_candidate"

    digest = hashlib.sha256(basis.encode("utf-8")).hexdigest()
    return digest[:16]


def derive_candidate_id_from_mapped_sources(mapped_sources: list) -> str:
    """
    Derive a stable candidate_id directly from the mapped sources,
    before merging — this avoids running the merge engine twice just
    to discover the email (which would also duplicate the merge
    engine's conflict-resolution log lines).

    Preference order: highest-priority source's email, then any
    source's email, then any source's full_name, then a fixed fallback.
    """
    from src.merger.merge_engine import SOURCE_PRIORITY

    emails_by_source: dict[str, str] = {}
    names_by_source: dict[str, str] = {}

    for source in mapped_sources:
        for fv in source.field_values.get("emails", []):
            emails_by_source.setdefault(fv.source, fv.value)
        for fv in source.field_values.get("full_name", []):
            names_by_source.setdefault(fv.source, fv.value)

    for source_name in SOURCE_PRIORITY:
        if source_name in emails_by_source:
            return derive_candidate_id([emails_by_source[source_name]], None)

    if emails_by_source:
        return derive_candidate_id([next(iter(emails_by_source.values()))], None)

    for source_name in SOURCE_PRIORITY:
        if source_name in names_by_source:
            return derive_candidate_id([], names_by_source[source_name])

    if names_by_source:
        return derive_candidate_id([], next(iter(names_by_source.values())))

    return derive_candidate_id([], None)


def run_pipeline(csv_path: str | None, resume_path: str | None, config_path: str | None) -> dict:
    """
    Run the full pipeline end-to-end and return the validated output dict.

    Raises:
        ConfigValidationError: invalid runtime config.
        ProjectionError: on_missing="error" and a required field is absent.
    """
    mapped_sources = []

    if csv_path:
        parsed = RecruiterCSVParser().parse(csv_path)
        if not parsed.success:
            logger.warning("Recruiter CSV source unavailable: %s", parsed.error)
        mapped_sources.append(map_csv_source(parsed))

    if resume_path:
        parsed = ResumePDFParser().parse(resume_path)
        if not parsed.success:
            logger.warning("Resume PDF source unavailable: %s", parsed.error)
        mapped_sources.append(map_resume_source(parsed))

    if not mapped_sources:
        logger.warning("No sources provided at all — output will be an empty profile.")

    candidate_id = derive_candidate_id_from_mapped_sources(mapped_sources)
    record, all_candidates, winning_values = merge_sources(mapped_sources, candidate_id=candidate_id)

    record.years_experience = calculate_years_experience(record.experience)

    provenance, per_field_confidence = build_provenance(winning_values, all_candidates)
    record.provenance = provenance
    record.overall_confidence = calculate_overall_confidence(per_field_confidence)

    config = load_config(config_path)
    output = project(record, config)

    is_default_schema = len(config.fields) == 0
    validation_result = validate_output(output, is_default_schema=is_default_schema)
    if not validation_result.is_valid:
        for error in validation_result.errors:
            logger.error("Validation error: %s", error)

    return output


def main(argv: list[str] | None = None) -> int:
    """CLI entry point. Returns a process exit code."""
    args = parse_args(argv)

    if not args.csv and not args.resume:
        logger.error("At least one of --csv or --resume must be provided.")
        return 1

    try:
        output = run_pipeline(args.csv, args.resume, args.config)
    except ConfigValidationError as exc:
        logger.error("Invalid config: %s", exc)
        return 1
    except ProjectionError as exc:
        logger.error("Projection error: %s", exc)
        return 1

    output_json = json.dumps(output, indent=2, ensure_ascii=False)

    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(output_json, encoding="utf-8")
        logger.info("Output written to %s", args.output)
    else:
        print(output_json)

    return 0


if __name__ == "__main__":
    sys.exit(main())
