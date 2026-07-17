"""Input validation using JSON Schema.

Loads schemas from the schemas/ directory and validates
tool input parameters against them.
"""

import json
from pathlib import Path
from typing import Any

import jsonschema

# Path to schemas directory
_SCHEMAS_DIR = Path(__file__).parent.parent / "schemas"

# Module-level schema cache
_schema_cache: dict[str, dict] = {}


def load_schema(tool_name: str) -> dict:
    """Load a JSON Schema for a tool by name.

    Args:
        tool_name: Name of the tool (matches schema filename without .json).

    Returns:
        The parsed JSON Schema dict.

    Raises:
        FileNotFoundError: If schema file doesn't exist.
    """
    if tool_name in _schema_cache:
        return _schema_cache[tool_name]

    schema_path = _SCHEMAS_DIR / f"{tool_name}.json"
    if not schema_path.exists():
        raise FileNotFoundError(f"Schema not found for tool: {tool_name}")

    with open(schema_path, "r") as f:
        schema = json.load(f)

    _schema_cache[tool_name] = schema
    return schema


def validate_input(tool_name: str, params: dict[str, Any]) -> dict[str, Any] | None:
    """Validate input parameters against a tool's JSON Schema.

    Args:
        tool_name: Name of the tool whose schema to validate against.
        params: The input parameters dict to validate.

    Returns:
        None if validation passes, or an error dict with details if it fails.
    """
    try:
        schema = load_schema(tool_name)
    except FileNotFoundError as e:
        return {
            "error": "validation_error",
            "message": str(e),
            "details": {"tool": tool_name},
        }

    try:
        jsonschema.validate(instance=params, schema=schema)
        return None  # Validation passed
    except jsonschema.ValidationError as e:
        return {
            "error": "validation_error",
            "message": f"Invalid input: {e.message}",
            "details": {
                "path": list(e.absolute_path),
                "schema_path": list(e.absolute_schema_path),
                "expected": e.schema.get("description", ""),
            },
        }
    except jsonschema.SchemaError as e:
        return {
            "error": "validation_error",
            "message": f"Schema error: {e.message}",
            "details": {"tool": tool_name},
        }


def clear_schema_cache() -> None:
    """Clear the schema cache (useful for testing)."""
    _schema_cache.clear()
