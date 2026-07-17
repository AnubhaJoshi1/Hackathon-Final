"""Tool: query_cmdb

Generic CMDB table query with filters — respects deny-list and row limits.
This is the most flexible tool, allowing queries against any allowed table.
"""

from typing import Any

from mcp_server.data.data_source import DataSource
from mcp_server.shared.deny_list import is_table_denied
from mcp_server.shared.response import success_response, access_denied_response, not_found_response
from mcp_server.shared.validation import validate_input


TOOL_NAME = "query_cmdb"


def handle(params: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """Execute a generic CMDB table query with filters.

    Args:
        params: Validated input parameters (table, filters, fields, limit).
        context: User context. Must contain 'data_source'.

    Returns:
        Structured response with query results or error.
    """
    # Validate input
    validation_error = validate_input(TOOL_NAME, params)
    if validation_error:
        return validation_error

    table = params["table"]

    # Check deny-list at tool level (first line of defense)
    if is_table_denied(table):
        return access_denied_response(table)

    data_source: DataSource = context["data_source"]

    # Extract query parameters
    filters = params.get("filters")
    fields = params.get("fields")
    limit = params.get("limit", 20)

    # Query data source (which also checks deny-list as defense-in-depth)
    result = data_source.query(
        table=table,
        filters=filters,
        fields=fields,
        limit=limit,
    )

    # Check for errors from data source
    if "error" in result:
        return result

    records = result.get("result", [])
    if not records:
        return not_found_response(f"No records found in table '{table}' matching the specified filters.")

    metadata = result.get("metadata")

    return success_response(
        data=records,
        message=f"Found {len(records)} record(s) in table '{table}'.",
        metadata=metadata,
    )
