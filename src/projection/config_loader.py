"""
Runtime config loader.

The runtime config reshapes the *output* projection only — it never
touches the internal CanonicalRecord. This module is responsible for
loading, defaulting, and lightly validating the config structure
before the projection engine consumes it.

Example config shape:
    {
      "fields": [
        {"path": "full_name", "type": "string", "required": true},
        {"path": "emails[0]", "from": "primary_email", "type": "string"},
        {"path": "phones[0]", "type": "string", "normalize": "E164"},
        {"path": "skills[].name", "from": "skills", "type": "string[]"}
      ],
      "include_confidence": true,
      "include_provenance": true,
      "on_missing": "null"
    }
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from src.utils.logger import get_logger

logger = get_logger(__name__)

VALID_ON_MISSING = {"null", "omit", "error"}


@dataclass(frozen=True)
class FieldSpec:
    """One field projection rule from the runtime config."""
    path: str
    output_key: str
    required: bool = False
    type_hint: str | None = None
    normalize: str | None = None


@dataclass(frozen=True)
class ProjectionConfig:
    """Fully parsed and validated runtime configuration."""
    fields: list[FieldSpec] = field(default_factory=list)
    include_confidence: bool = True
    include_provenance: bool = True
    on_missing: str = "null"


class ConfigValidationError(Exception):
    """Raised when a runtime config file is structurally invalid."""


def load_config(filepath: str | None) -> ProjectionConfig:
    """
    Load a runtime projection config from a JSON file.

    Args:
        filepath: Path to the config JSON file. If None, the default
            configuration (all canonical fields, confidence and
            provenance included, missing values as null) is returned.

    Returns:
        A validated ProjectionConfig.

    Raises:
        ConfigValidationError: if the file exists but is malformed
            (invalid JSON, unknown on_missing value, field spec
            missing a required key). This is intentionally a hard
            failure — an invalid config is a user/operator error that
            should be surfaced immediately, not silently downgraded.
    """
    if filepath is None:
        return ProjectionConfig()

    path = Path(filepath)
    if not path.exists():
        raise ConfigValidationError(f"Config file not found: {filepath}")

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigValidationError(f"Config file is not valid JSON: {exc}") from exc

    return _parse_config(raw)


def _parse_config(raw: dict) -> ProjectionConfig:
    """Validate and convert a raw config dict into a ProjectionConfig."""
    on_missing = raw.get("on_missing", "null")
    if on_missing not in VALID_ON_MISSING:
        raise ConfigValidationError(
            f"on_missing must be one of {sorted(VALID_ON_MISSING)}, got {on_missing!r}"
        )

    raw_fields = raw.get("fields", [])
    if not isinstance(raw_fields, list):
        raise ConfigValidationError("'fields' must be a list")

    field_specs: list[FieldSpec] = []
    for i, raw_field in enumerate(raw_fields):
        if "path" not in raw_field:
            raise ConfigValidationError(f"fields[{i}] is missing required key 'path'")

        field_specs.append(
            FieldSpec(
                path=raw_field["path"],
                output_key=raw_field.get("from", raw_field["path"]),
                required=bool(raw_field.get("required", False)),
                type_hint=raw_field.get("type"),
                normalize=raw_field.get("normalize"),
            )
        )

    return ProjectionConfig(
        fields=field_specs,
        include_confidence=bool(raw.get("include_confidence", True)),
        include_provenance=bool(raw.get("include_provenance", True)),
        on_missing=on_missing,
    )
