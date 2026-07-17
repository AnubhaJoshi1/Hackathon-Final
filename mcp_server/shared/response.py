"""Standard response formatting for all tools.

Provides consistent success and error response structures
used across all tool handlers.
"""

from typing import Any


def success_response(
    data: list[dict] | dict,
    count: int | None = None,
    message: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a standard success response.

    Args:
        data: The query results (list of records or single record/aggregate).
        count: Number of records returned (auto-calculated for lists).
        message: Optional human-readable summary message.
        metadata: Optional extra metadata (e.g., pagination info).

    Returns:
        Structured success response dict.
    """
    response: dict[str, Any] = {}

    if message:
        response["message"] = message

    if isinstance(data, list):
        response["count"] = count if count is not None else len(data)
        response["results"] = data
    else:
        response["result"] = data
        if count is not None:
            response["count"] = count

    if metadata:
        response["metadata"] = metadata

    return response


def error_response(
    error_code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a standard error response.

    Args:
        error_code: Machine-readable error code (e.g., 'access_denied', 'validation_error').
        message: Human-readable error explanation.
        details: Optional additional error context.

    Returns:
        Structured error response dict.
    """
    response: dict[str, Any] = {
        "error": error_code,
        "message": message,
    }

    if details:
        response["details"] = details

    return response


def access_denied_response(table: str) -> dict[str, Any]:
    """Build a standard access denied response for a denied table.

    Args:
        table: The table name that was denied.

    Returns:
        Structured access denied response.
    """
    return error_response(
        error_code="access_denied",
        message=f"Table '{table}' is not available for queries.",
        details={"table": table},
    )


def not_found_response(message: str = "No records match the query.") -> dict[str, Any]:
    """Build a standard not-found response.

    Args:
        message: Custom not-found message.

    Returns:
        Structured not-found response.
    """
    return error_response(
        error_code="not_found",
        message=message,
    )
