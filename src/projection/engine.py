"""
Projection engine: the configurable output layer.

This is the assignment's "required twist." It reads a CanonicalRecord
(built once, never mutated) and a ProjectionConfig, and produces a
fresh output dict shaped exactly as the config specifies. The same
CanonicalRecord can be projected through many different configs
without ever being touched itself — this separation is the core
architectural decision of the whole project (see design doc).

Path syntax supported (deliberately minimal, not a full JSONPath
implementation — see design doc for why a full JSONPath library was
considered overkill for this assignment's scope):
    "full_name"            -> record.full_name
    "emails[0]"             -> record.emails[0]
    "skills[].name"         -> [s.name for s in record.skills]
    "experience[].company"  -> [e.company for e in record.experience]
"""
from __future__ import annotations

import re
from dataclasses import asdict
from typing import Any

from src.normalizers.phone import normalize_phone
from src.projection.config_loader import FieldSpec, ProjectionConfig
from src.schema.canonical import CanonicalRecord
from src.utils.logger import get_logger

logger = get_logger(__name__)

# Maps a canonical record attribute to the dotted/bracketed paths the
# projection config is allowed to reference. This is the *only* place
# that knows how to walk into the record's nested lists.
LIST_FIELDS = {"emails", "phones", "links_other", "skills", "experience", "education"}

_INDEXED_PATH = re.compile(r"^(\w+)\[(\d+)\]$")
_PROJECTED_LIST_PATH = re.compile(r"^(\w+)\[\]\.(\w+)$")

NORMALIZE_FUNCTIONS = {
    "E164": lambda v: normalize_phone(v) if v else v,
}


class ProjectionError(Exception):
    """Raised when on_missing='error' and a required field is absent."""


def _resolve_path(record: CanonicalRecord, path: str) -> Any:
    """
    Resolve a single config path against the canonical record.

    Returns the resolved value, or None if the path points to
    something absent (e.g. emails[2] when there's only one email).
    Never raises for a missing value — only for a malformed path,
    which is treated as a config error elsewhere.
    """
    indexed_match = _INDEXED_PATH.match(path)
    if indexed_match:
        field_name, index_str = indexed_match.groups()
        values = getattr(record, field_name, None)
        if not isinstance(values, list):
            return None
        index = int(index_str)
        return values[index] if 0 <= index < len(values) else None

    projected_match = _PROJECTED_LIST_PATH.match(path)
    if projected_match:
        field_name, sub_attr = projected_match.groups()
        values = getattr(record, field_name, None)
        if not isinstance(values, list):
            return []
        resolved = []
        for item in values:
            if hasattr(item, sub_attr):
                resolved.append(getattr(item, sub_attr))
            elif isinstance(item, dict) and sub_attr in item:
                resolved.append(item[sub_attr])
        return resolved

    # Plain attribute access.
    if hasattr(record, path):
        return getattr(record, path)

    logger.warning("Unrecognized projection path: %r", path)
    return None


def _apply_normalization(value: Any, normalize: str | None) -> Any:
    """Apply a config-specified normalization override to a resolved value."""
    if normalize is None:
        return value
    func = NORMALIZE_FUNCTIONS.get(normalize)
    if func is None:
        logger.warning("Unknown normalize directive %r; leaving value as-is", normalize)
        return value
    return func(value)


def _set_nested(output: dict, dotted_key: str, value: Any) -> None:
    """
    Set `value` into `output` at a dotted key path, creating
    intermediate dicts as needed (e.g. "location.city" -> {"location": {"city": ...}}).
    """
    parts = dotted_key.split(".")
    current = output
    for part in parts[:-1]:
        current = current.setdefault(part, {})
    current[parts[-1]] = value


def _project_default_schema(record: CanonicalRecord, config: ProjectionConfig) -> dict:
    """
    Project the record using the default (no custom fields specified)
    schema — every canonical field, in the assignment's documented shape.
    """
    output: dict[str, Any] = {
        "candidate_id": record.candidate_id,
        "full_name": record.full_name,
        "emails": list(record.emails),
        "phones": list(record.phones),
        "location": {
            "city": record.location_city,
            "region": record.location_region,
            "country": record.location_country,
        },
        "links": {
            "linkedin": record.link_linkedin,
            "github": record.link_github,
            "portfolio": record.link_portfolio,
            "other": list(record.links_other),
        },
        "headline": record.headline,
        "years_experience": record.years_experience,
        "skills": [
            {"name": s.name, "confidence": s.confidence, "sources": s.sources}
            if config.include_confidence
            else {"name": s.name, "sources": s.sources}
            for s in record.skills
        ],
        "experience": [asdict(e) for e in record.experience],
        "education": [asdict(e) for e in record.education],
    }

    if config.include_provenance:
        output["provenance"] = [asdict(p) for p in record.provenance]

    if config.include_confidence:
        output["overall_confidence"] = record.overall_confidence

    return _apply_missing_policy(output, config, required_paths=set())


def _project_custom_fields(record: CanonicalRecord, config: ProjectionConfig) -> dict:
    """Project the record using an explicit list of FieldSpecs from the config."""
    output: dict[str, Any] = {}
    required_keys: set[str] = set()

    for spec in config.fields:
        value = _resolve_path(record, spec.path)
        value = _apply_normalization(value, spec.normalize)
        _set_nested(output, spec.output_key, value)
        if spec.required:
            required_keys.add(spec.output_key)

    if config.include_confidence:
        output["overall_confidence"] = record.overall_confidence

    if config.include_provenance:
        output["provenance"] = [asdict(p) for p in record.provenance]

    return _apply_missing_policy(output, config, required_paths=required_keys)


def _apply_missing_policy(output: dict, config: ProjectionConfig, required_paths: set[str]) -> dict:
    """
    Apply the config's on_missing policy ("null" | "omit" | "error")
    to every top-level key in `output` whose value is None.

    Nested dicts (e.g. "location") are walked one level deep so a
    fully-empty nested object can also be omitted if every sub-key
    is None.
    """
    if config.on_missing == "error":
        for key in required_paths:
            if _is_empty(output.get(key)):
                raise ProjectionError(f"Required field '{key}' is missing from the output")
        return output

    if config.on_missing == "null":
        return output

    # on_missing == "omit"
    return {k: v for k, v in output.items() if not _is_empty(v)}


def _is_empty(value: Any) -> bool:
    """True if a projected value counts as 'missing' for omit/error purposes."""
    if value is None:
        return True
    if isinstance(value, (list, dict)) and len(value) == 0:
        return True
    if isinstance(value, dict) and all(_is_empty(v) for v in value.values()):
        return True
    return False


def project(record: CanonicalRecord, config: ProjectionConfig) -> dict:
    """
    Project a CanonicalRecord into an output dict per the given config.

    This is the single public entry point for the projection layer.
    The record is read-only here — nothing in this module ever
    mutates `record`.

    Args:
        record: The fully merged, normalized canonical record.
        config: The runtime projection configuration.

    Returns:
        The output dict, ready for JSON serialization.

    Raises:
        ProjectionError: if on_missing="error" and a required field
            (per the config) is absent from the projected output.
    """
    if config.fields:
        return _project_custom_fields(record, config)
    return _project_default_schema(record, config)
