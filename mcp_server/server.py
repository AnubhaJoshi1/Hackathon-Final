"""CMDB Insight MCP Server.

Exposes 6 CMDB query tools via the Model Context Protocol (stdio transport).
Uses FastMCP from the official mcp Python SDK.
"""

import json
import logging
from typing import Any

from mcp.server.fastmcp import FastMCP

from mcp_server.data.data_source import get_data_source
from mcp_server.shared.audit import log_invocation
from mcp_server.tools import (
    search_applications,
    get_license_summary,
    search_contracts,
    get_vendor_exposure,
    find_similar_solutions,
    query_cmdb,
    search_technology_usage,
)

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

# Initialize MCP server
mcp = FastMCP(
    name="cmdb-insight",
    instructions=(
        "You are a CMDB Insight assistant. You help enterprise architects query "
        "the ServiceNow CMDB to find information about business applications, "
        "licenses, contracts, and vendor exposure. All operations are read-only. "
        "Use the available tools to answer questions about the technology landscape."
    ),
)

# Initialize data source at module level (loaded once)
_data_source = get_data_source()


def _get_context() -> dict[str, Any]:
    """Build the context dict passed to tool handlers."""
    return {"data_source": _data_source}


# --- Tool Registration ---


@mcp.tool()
def search_applications_tool(
    name: str | None = None,
    category: str | None = None,
    vendor: str | None = None,
    operational_status: str | None = None,
    limit: int = 20,
) -> str:
    """Search CMDB for business applications by name, category, vendor, or status.

    Args:
        name: Application name to search for (partial match, case-insensitive).
        category: Application category (e.g., CRM, ERP, Security, DevOps, Productivity, Infrastructure).
        vendor: Vendor name to filter by (partial match, case-insensitive).
        operational_status: Operational status filter (Operational, Retired, or Pipeline).
        limit: Maximum number of results to return (default 20, max 100).
    """
    params = _build_params(
        name=name,
        category=category,
        vendor=vendor,
        operational_status=operational_status,
        limit=limit,
    )
    result = search_applications.handle(params, _get_context())
    log_invocation(tool_name="search_applications", params=params, caller_identity="mcp-kiro-user", result_status="error" if "error" in result else "success", error_code=result.get("error"))
    return json.dumps(result, indent=2, default=str)


@mcp.tool()
def get_license_summary_tool(
    vendor: str | None = None,
    product_name: str | None = None,
    compliance_status: str | None = None,
    include_aggregate: bool = False,
) -> str:
    """Query license positions showing entitlements, usage, and compliance status.

    Args:
        vendor: Vendor name to filter licenses by (partial match, case-insensitive).
        product_name: Product name to filter by (partial match, case-insensitive).
        compliance_status: Filter by compliance status (Compliant, Non-compliant, or Over-allocated).
        include_aggregate: Include aggregate summary with totals and compliance counts.
    """
    params = _build_params(
        vendor=vendor,
        product_name=product_name,
        compliance_status=compliance_status,
        include_aggregate=include_aggregate,
    )
    result = get_license_summary.handle(params, _get_context())
    log_invocation(tool_name="get_license_summary", params=params, caller_identity="mcp-kiro-user", result_status="error" if "error" in result else "success", error_code=result.get("error"))
    return json.dumps(result, indent=2, default=str)


@mcp.tool()
def search_contracts_tool(
    vendor: str | None = None,
    contract_type: str | None = None,
    state: str | None = None,
    expiring_within_days: int | None = None,
    limit: int = 20,
) -> str:
    """Search contracts by vendor, type, state, or expiry date range.

    Args:
        vendor: Vendor name to filter contracts by (partial match, case-insensitive).
        contract_type: Contract type filter (Service, License, Maintenance, or Subscription).
        state: Contract state filter (Active, Expired, Pending, or Cancelled).
        expiring_within_days: Find contracts expiring within this many days from today.
        limit: Maximum number of results to return (default 20, max 100).
    """
    params = _build_params(
        vendor=vendor,
        contract_type=contract_type,
        state=state,
        expiring_within_days=expiring_within_days,
        limit=limit,
    )
    result = search_contracts.handle(params, _get_context())
    log_invocation(tool_name="search_contracts", params=params, caller_identity="mcp-kiro-user", result_status="error" if "error" in result else "success", error_code=result.get("error"))
    return json.dumps(result, indent=2, default=str)


@mcp.tool()
def get_vendor_exposure_tool(
    vendor_name: str | None = None,
    top_n: int = 10,
) -> str:
    """Get consolidated vendor exposure report — applications, contracts, licenses, total spend.

    If vendor_name is provided, returns a detailed exposure report for that vendor.
    If omitted, returns top-N vendors ranked by total contract value.

    Args:
        vendor_name: Vendor name to get exposure report for (partial match).
        top_n: Number of top vendors to return when vendor_name is not specified (default 10).
    """
    params = _build_params(
        vendor_name=vendor_name,
        top_n=top_n,
    )
    result = get_vendor_exposure.handle(params, _get_context())
    log_invocation(tool_name="get_vendor_exposure", params=params, caller_identity="mcp-kiro-user", result_status="error" if "error" in result else "success", error_code=result.get("error"))
    return json.dumps(result, indent=2, default=str)


@mcp.tool()
def find_similar_solutions_tool(
    capability_description: str,
    limit: int = 5,
) -> str:
    """Find existing applications that provide similar capabilities to a described need.

    Given a description of a capability you need, this tool searches existing
    applications to find ones that may already provide similar functionality.
    Helps avoid duplicate procurements and identifies reuse opportunities.

    Args:
        capability_description: Free text description of the capability or solution you are looking for.
        limit: Maximum number of similar solutions to return (default 5, max 20).
    """
    params = _build_params(
        capability_description=capability_description,
        limit=limit,
    )
    result = find_similar_solutions.handle(params, _get_context())
    log_invocation(tool_name="find_similar_solutions", params=params, caller_identity="mcp-kiro-user", result_status="error" if "error" in result else "success", error_code=result.get("error"))
    return json.dumps(result, indent=2, default=str)


@mcp.tool()
def query_cmdb_tool(
    table: str,
    filters: list[dict[str, str]] | None = None,
    fields: list[str] | None = None,
    limit: int = 20,
) -> str:
    """Generic CMDB table query with filters — respects deny-list and row limits.

    Allows querying any permitted CMDB table with custom filters.
    Some tables are restricted by the deny-list and cannot be queried.

    Args:
        table: ServiceNow table name to query (e.g., cmdb_ci_appl, alm_license, ast_contract, core_company).
        filters: Array of filter conditions. Each filter has: field, operator (=, !=, LIKE, >, <, >=, <=, IN), value.
        fields: List of field names to include in results (omit for all fields).
        limit: Maximum number of results to return (default 20, max 100).
    """
    params: dict[str, Any] = {"table": table}
    if filters is not None:
        params["filters"] = filters
    if fields is not None:
        params["fields"] = fields
    params["limit"] = limit

    result = query_cmdb.handle(params, _get_context())
    log_invocation(tool_name="query_cmdb", params=params, caller_identity="mcp-kiro-user", result_status="error" if "error" in result else "success", error_code=result.get("error"))
    return json.dumps(result, indent=2, default=str)


@mcp.tool()
def search_technology_usage_tool(
    product_name: str | None = None,
    category: str | None = None,
    technology_type: str | None = None,
    vendor: str | None = None,
    include_obsolete: bool = True,
    limit: int = 20,
) -> str:
    """Search technology products in use — versions, install counts, vendors, and end-of-support dates.

    Helps identify outdated technologies, consolidation opportunities, and end-of-life risks.

    Args:
        product_name: Product name to search for (partial match, case-insensitive). e.g., 'Oracle', 'Java', 'Windows'.
        category: Technology category filter (e.g., Database, Runtime, Operating System, Middleware, Container Platform, ERP).
        technology_type: Technology type filter (e.g., RDBMS, Language Runtime, OS, Application Server, Container Orchestration).
        vendor: Vendor name to filter by (partial match, case-insensitive).
        include_obsolete: Include products where is_current=false (outdated versions still installed). Default: true.
        limit: Maximum number of results to return (default 20, max 100).
    """
    params = _build_params(
        product_name=product_name,
        category=category,
        technology_type=technology_type,
        vendor=vendor,
        include_obsolete=include_obsolete,
        limit=limit,
    )
    result = search_technology_usage.handle(params, _get_context())
    log_invocation(tool_name="search_technology_usage", params=params, caller_identity="mcp-kiro-user", result_status="error" if "error" in result else "success", error_code=result.get("error"))
    return json.dumps(result, indent=2, default=str)


# --- Helpers ---


def _build_params(**kwargs: Any) -> dict[str, Any]:
    """Build params dict, excluding None values."""
    return {k: v for k, v in kwargs.items() if v is not None}


def _call_tool(tool_name: str, tool_module, params: dict[str, Any]) -> str:
    """Call a tool with audit logging."""
    result = tool_module.handle(params, _get_context())
    log_invocation(
        tool_name=tool_name,
        params=params,
        caller_identity="mcp-kiro-user",
        result_status="error" if "error" in result else "success",
        error_code=result.get("error"),
    )
    return json.dumps(result, indent=2, default=str)


# --- Entry Point ---


def main() -> None:
    """Run the MCP server with stdio transport."""
    logger.info("Starting CMDB Insight MCP server...")
    logger.info(f"Data source: {type(_data_source).__name__}")
    logger.info(f"Available tables: {_data_source.get_available_tables() if hasattr(_data_source, 'get_available_tables') else 'N/A'}")
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
