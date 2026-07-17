"""AWS Lambda handlers for all 7 MCP tools.

Each handler:
1. Parses the API Gateway event
2. Extracts user identity from JWT claims (requestContext)
3. Validates input
4. Invokes the tool with audit logging
5. Returns API Gateway proxy response

Deploy each function separately as its own Lambda, or use a single Lambda
with routing based on the 'tool' field in the event body.

For hackathon: demonstrates Lambda-readiness.
For production: each becomes an independent Lambda function.
"""

import json
import logging
import os
import sys
from pathlib import Path
from typing import Any

# Ensure project is importable
_project_root = str(Path(__file__).parent.parent.resolve())
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from mcp_server.data.data_source import get_data_source
from mcp_server.shared.audit import AuditContext
from mcp_server.shared.secrets import get_servicenow_credentials
from mcp_server.tools import (
    search_applications,
    get_license_summary,
    search_contracts,
    get_vendor_exposure,
    find_similar_solutions,
    query_cmdb,
    search_technology_usage,
)

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Initialize data source (loaded once per Lambda cold start)
_data_source = get_data_source(os.environ.get("DATA_SOURCE", "mock"))

# Tool mapping
TOOL_MAP = {
    "search_applications": search_applications,
    "get_license_summary": get_license_summary,
    "search_contracts": search_contracts,
    "get_vendor_exposure": get_vendor_exposure,
    "find_similar_solutions": find_similar_solutions,
    "query_cmdb": query_cmdb,
    "search_technology_usage": search_technology_usage,
}


def _build_response(status_code: int, body: dict) -> dict:
    """Build API Gateway proxy response."""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
        },
        "body": json.dumps(body, default=str),
    }


def _extract_caller(event: dict) -> tuple[str | None, list[str]]:
    """Extract caller identity and groups from API Gateway event.

    Args:
        event: API Gateway proxy event.

    Returns:
        Tuple of (caller_identity, caller_groups).
    """
    request_context = event.get("requestContext", {})
    authorizer = request_context.get("authorizer", {})

    # Cognito JWT claims
    claims = authorizer.get("claims", {})
    caller = claims.get("sub") or claims.get("email") or "unknown"
    groups_str = claims.get("cognito:groups", "")
    groups = [g.strip() for g in groups_str.split(",") if g.strip()] if groups_str else []

    return caller, groups


# --- Individual Lambda Handlers ---


def search_applications_handler(event: dict, context: Any = None) -> dict:
    """Lambda handler for search_applications tool."""
    return _handle_tool_event("search_applications", event)


def get_license_summary_handler(event: dict, context: Any = None) -> dict:
    """Lambda handler for get_license_summary tool."""
    return _handle_tool_event("get_license_summary", event)


def search_contracts_handler(event: dict, context: Any = None) -> dict:
    """Lambda handler for search_contracts tool."""
    return _handle_tool_event("search_contracts", event)


def get_vendor_exposure_handler(event: dict, context: Any = None) -> dict:
    """Lambda handler for get_vendor_exposure tool."""
    return _handle_tool_event("get_vendor_exposure", event)


def find_similar_solutions_handler(event: dict, context: Any = None) -> dict:
    """Lambda handler for find_similar_solutions tool."""
    return _handle_tool_event("find_similar_solutions", event)


def query_cmdb_handler(event: dict, context: Any = None) -> dict:
    """Lambda handler for query_cmdb tool."""
    return _handle_tool_event("query_cmdb", event)


def search_technology_usage_handler(event: dict, context: Any = None) -> dict:
    """Lambda handler for search_technology_usage tool."""
    return _handle_tool_event("search_technology_usage", event)


# --- Router Handler (single Lambda, routes by tool name) ---


def router_handler(event: dict, context: Any = None) -> dict:
    """Single Lambda that routes to the correct tool based on request body.

    Expects body: {"tool": "search_applications", "params": {...}}
    """
    try:
        body = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return _build_response(400, {"error": "invalid_json", "message": "Request body is not valid JSON."})

    tool_name = body.get("tool", "")
    if tool_name not in TOOL_MAP:
        return _build_response(400, {
            "error": "invalid_tool",
            "message": f"Unknown tool: '{tool_name}'. Available: {list(TOOL_MAP.keys())}",
        })

    # Rebuild event with params as body for the tool handler
    tool_event = {**event, "body": json.dumps(body.get("params", {}))}
    return _handle_tool_event(tool_name, tool_event)


# --- Core Handler Logic ---


def _handle_tool_event(tool_name: str, event: dict) -> dict:
    """Core handler logic shared by all tool Lambdas.

    Args:
        tool_name: Which tool to invoke.
        event: API Gateway proxy event.

    Returns:
        API Gateway proxy response.
    """
    # Extract caller identity
    caller, groups = _extract_caller(event)

    # Parse request body
    try:
        params = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return _build_response(400, {"error": "invalid_json", "message": "Request body is not valid JSON."})

    # Get tool module
    tool_module = TOOL_MAP.get(tool_name)
    if not tool_module:
        return _build_response(400, {"error": "invalid_tool", "message": f"Unknown tool: {tool_name}"})

    # Build context
    tool_context = {
        "data_source": _data_source,
        "caller": caller,
        "groups": groups,
    }

    # Execute with audit logging
    with AuditContext(tool_name=tool_name, params=params, caller=caller, groups=groups):
        result = tool_module.handle(params, tool_context)

    # Determine status code
    if "error" in result:
        status_map = {
            "validation_error": 400,
            "access_denied": 403,
            "not_found": 404,
            "internal_error": 500,
        }
        status_code = status_map.get(result["error"], 500)
    else:
        status_code = 200

    return _build_response(status_code, result)
