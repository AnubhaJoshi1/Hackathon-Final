"""LangGraph tool wrappers for existing CMDB Insight tool handlers.

Wraps each of the 6 existing tool handlers as LangGraph-compatible tools
using the @tool decorator from langchain_core.
"""

from typing import Any, Optional

from langchain_core.tools import tool

from mcp_server.data.data_source import get_data_source
from mcp_server.tools import (
    search_applications,
    get_license_summary,
    search_contracts,
    get_vendor_exposure,
    find_similar_solutions,
    query_cmdb,
    search_technology_usage,
)

# Shared data source instance (initialized once, reused across all tool calls)
_data_source = get_data_source("mock")


def _get_context() -> dict[str, Any]:
    """Build the context dict for tool handlers."""
    return {"data_source": _data_source}


@tool
def search_applications_tool(
    name: Optional[str] = None,
    category: Optional[str] = None,
    vendor: Optional[str] = None,
    operational_status: Optional[str] = None,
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
    import json

    params = {k: v for k, v in {
        "name": name,
        "category": category,
        "vendor": vendor,
        "operational_status": operational_status,
        "limit": limit,
    }.items() if v is not None}

    result = search_applications.handle(params, _get_context())
    return json.dumps(result, indent=2, default=str)


@tool
def get_license_summary_tool(
    vendor: Optional[str] = None,
    product_name: Optional[str] = None,
    compliance_status: Optional[str] = None,
    include_aggregate: bool = False,
) -> str:
    """Query license positions showing entitlements, usage, and compliance status.

    Args:
        vendor: Vendor name to filter licenses by (partial match, case-insensitive).
        product_name: Product name to filter by (partial match, case-insensitive).
        compliance_status: Filter by compliance status (Compliant, Non-compliant, or Over-allocated).
        include_aggregate: Include aggregate summary with totals and compliance counts.
    """
    import json

    params = {k: v for k, v in {
        "vendor": vendor,
        "product_name": product_name,
        "compliance_status": compliance_status,
        "include_aggregate": include_aggregate,
    }.items() if v is not None}

    result = get_license_summary.handle(params, _get_context())
    return json.dumps(result, indent=2, default=str)


@tool
def search_contracts_tool(
    vendor: Optional[str] = None,
    contract_type: Optional[str] = None,
    state: Optional[str] = None,
    expiring_within_days: Optional[int] = None,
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
    import json

    params = {k: v for k, v in {
        "vendor": vendor,
        "contract_type": contract_type,
        "state": state,
        "expiring_within_days": expiring_within_days,
        "limit": limit,
    }.items() if v is not None}

    result = search_contracts.handle(params, _get_context())
    return json.dumps(result, indent=2, default=str)


@tool
def get_vendor_exposure_tool(
    vendor_name: Optional[str] = None,
    top_n: int = 10,
) -> str:
    """Get consolidated vendor exposure report — applications, contracts, licenses, total spend.

    If vendor_name is provided, returns a detailed exposure report for that vendor.
    If omitted, returns top-N vendors ranked by total contract value.

    Args:
        vendor_name: Vendor name to get exposure report for (partial match).
        top_n: Number of top vendors to return when vendor_name is not specified (default 10).
    """
    import json

    params = {k: v for k, v in {
        "vendor_name": vendor_name,
        "top_n": top_n,
    }.items() if v is not None}

    result = get_vendor_exposure.handle(params, _get_context())
    return json.dumps(result, indent=2, default=str)


@tool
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
    import json

    params = {
        "capability_description": capability_description,
        "limit": limit,
    }

    result = find_similar_solutions.handle(params, _get_context())
    return json.dumps(result, indent=2, default=str)


@tool
def query_cmdb_tool(
    table: str,
    filters: Optional[list[dict[str, str]]] = None,
    fields: Optional[list[str]] = None,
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
    import json

    params: dict[str, Any] = {"table": table, "limit": limit}
    if filters is not None:
        params["filters"] = filters
    if fields is not None:
        params["fields"] = fields

    result = query_cmdb.handle(params, _get_context())
    return json.dumps(result, indent=2, default=str)


@tool
def search_technology_usage_tool(
    product_name: Optional[str] = None,
    category: Optional[str] = None,
    technology_type: Optional[str] = None,
    vendor: Optional[str] = None,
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
    import json

    params = {k: v for k, v in {
        "product_name": product_name,
        "category": category,
        "technology_type": technology_type,
        "vendor": vendor,
        "include_obsolete": include_obsolete,
        "limit": limit,
    }.items() if v is not None}

    result = search_technology_usage.handle(params, _get_context())
    return json.dumps(result, indent=2, default=str)


# All tools as a list (used by the agent)
ALL_TOOLS = [
    search_applications_tool,
    get_license_summary_tool,
    search_contracts_tool,
    get_vendor_exposure_tool,
    find_similar_solutions_tool,
    query_cmdb_tool,
    search_technology_usage_tool,
]
