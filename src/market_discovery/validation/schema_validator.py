"""Validate dictionaries against the project's frozen JSON Schemas."""

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker, ValidationError


DRAFT_2020_12 = "https://json-schema.org/draft/2020-12/schema"


class SchemaValidationError(ValueError):
    """An instance does not satisfy a named project schema."""


def validate_against_schema(instance: dict[str, Any], schema_name: str, schemas_root: Path | str) -> None:
    """Validate without modifying the supplied instance."""
    if Path(schema_name).name != schema_name or not schema_name.endswith(".schema.json"):
        raise ValueError(f"Invalid schema name: {schema_name!r}")

    schema_path = Path(schemas_root) / schema_name
    try:
        with schema_path.open("r", encoding="utf-8") as schema_file:
            schema = json.load(schema_file)
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Schema not found: {schema_path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON schema file {schema_path}: {exc}") from exc

    if schema.get("$schema") != DRAFT_2020_12:
        raise ValueError(f"Schema {schema_name} must declare JSON Schema Draft 2020-12")
    Draft202012Validator.check_schema(schema)

    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    try:
        validator.validate(instance)
    except ValidationError as exc:
        raise SchemaValidationError(
            f"{schema_name} validation failed at {exc.json_path}: {exc.message}"
        ) from exc
