"""
Output validation layer.

Validates the *projected* output dict — not the internal canonical
record — since validation must adapt to whatever shape the runtime
config asked for. This module checks structural correctness (types,
nesting) and produces specific, actionable error messages rather than
a generic "invalid output" failure.
"""
from __future__ import annotations

from dataclasses import dataclass

from src.utils.logger import get_logger

logger = get_logger(__name__)

# Expected type for each top-level field in the *default* schema.
# Used only when validating default-schema output; custom-projected
# output is validated more loosely (see validate_output below) since
# its shape is determined entirely by the user's config.
DEFAULT_SCHEMA_TYPES: dict[str, type | tuple[type, ...]] = {
    "candidate_id": str,
    "full_name": (str, type(None)),
    "emails": list,
    "phones": list,
    "location": dict,
    "links": dict,
    "headline": (str, type(None)),
    "years_experience": (int, float, type(None)),
    "skills": list,
    "experience": list,
    "education": list,
}


@dataclass
class ValidationResult:
    """Outcome of validating one output dict."""
    is_valid: bool
    errors: list[str]


def validate_output(output: dict, is_default_schema: bool) -> ValidationResult:
    """
    Validate a projected output dict.

    Args:
        output: The dict produced by the projection engine.
        is_default_schema: True if this output used the default
            (no custom fields) projection, which lets us check it
            against the full known schema. Custom-projected output
            only gets generic structural checks, since its shape is
            user-defined and we don't know in advance what's "right."

    Returns:
        A ValidationResult with `is_valid` and a list of human-
        readable error strings (empty if valid).
    """
    errors: list[str] = []

    if not isinstance(output, dict):
        return ValidationResult(is_valid=False, errors=["Output is not a JSON object"])

    if is_default_schema:
        errors.extend(_validate_against_default_schema(output))
    else:
        errors.extend(_validate_generic_structure(output))

    errors.extend(_validate_confidence_bounds(output))

    return ValidationResult(is_valid=len(errors) == 0, errors=errors)


def _validate_against_default_schema(output: dict) -> list[str]:
    """Check every default-schema field is present with the expected type."""
    errors: list[str] = []

    for field_name, expected_type in DEFAULT_SCHEMA_TYPES.items():
        if field_name not in output:
            errors.append(f"Missing required field: '{field_name}'")
            continue

        value = output[field_name]
        if not isinstance(value, expected_type):
            errors.append(
                f"Field '{field_name}' has wrong type: expected {expected_type}, got {type(value).__name__}"
            )

    if "candidate_id" in output and not output["candidate_id"]:
        errors.append("Field 'candidate_id' must not be empty")

    return errors


def _validate_generic_structure(output: dict) -> list[str]:
    """
    Loose structural validation for custom-projected output: just
    make sure every value is JSON-serializable-shaped (no surprises
    like a leftover Python object that escaped projection).
    """
    errors: list[str] = []
    allowed_leaf_types = (str, int, float, bool, type(None))

    def _check(value, path: str) -> None:
        if isinstance(value, dict):
            for k, v in value.items():
                _check(v, f"{path}.{k}")
        elif isinstance(value, list):
            for i, item in enumerate(value):
                _check(item, f"{path}[{i}]")
        elif not isinstance(value, allowed_leaf_types):
            errors.append(f"Field '{path}' contains a non-JSON-serializable value: {type(value).__name__}")

    for key, value in output.items():
        _check(value, key)

    return errors


def _validate_confidence_bounds(output: dict) -> list[str]:
    """If overall_confidence is present, ensure it's within [0, 1]."""
    errors: list[str] = []
    if "overall_confidence" in output:
        value = output["overall_confidence"]
        if not isinstance(value, (int, float)) or not (0.0 <= value <= 1.0):
            errors.append(f"'overall_confidence' must be a number in [0, 1], got {value!r}")
    return errors
