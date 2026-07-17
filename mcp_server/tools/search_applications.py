"""Tool: search_applications

Search CMDB for business applications by name, category, vendor, or status.
Queries the cmdb_ci_appl table.
"""

from typing import Any

from mcp_server.data.data_source import DataSource
from mcp_server.shared.response import success_response, not_found_response
from mcp_server.shared.validation import validate_input


TOOL_NAME = "search_applications"
TABLE = "cmdb_ci_appl"


def handle(params: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """Search for business applications matching the given criteria.

    Args:
        params: Validated input parameters (name, category, vendor, operational_status, limit).
        context: User context (claims, data_source). Must contain 'data_source'.

    Returns:
        Structured response with matching applications.
    """
    # Validate input
    validation_error = validate_input(TOOL_NAME, params)
    if validation_error:
        return validation_error

    data_source: DataSource = context["data_source"]

    # Build filters from params
    filters: list[dict[str, str]] = []

    if "name" in params:
        filters.append({"field": "name", "operator": "LIKE", "value": params["name"]})

    if "category" in params:
        filters.append({"field": "category", "operator": "=", "value": params["category"]})

    if "operational_status" in params:
        filters.append({"field": "operational_status", "operator": "=", "value": params["operational_status"]})

    if "vendor" in params:
        # Vendor could be a name — we need to resolve it to sys_ids
        vendor_name = params["vendor"]
        vendor_ids = _resolve_vendor_ids(data_source, vendor_name)
        if vendor_ids:
            filters.append({"field": "vendor", "operator": "IN", "value": ",".join(vendor_ids)})
        else:
            # No matching vendors — return empty
            return not_found_response(f"No vendor found matching '{vendor_name}'.")

    limit = params.get("limit", 20)

    # Query data source
    result = data_source.query(table=TABLE, filters=filters, limit=limit)

    # Check for errors from data source
    if "error" in result:
        return result

    records = result.get("result", [])
    if not records:
        return not_found_response("No applications match the specified criteria.")

    # Enrich with vendor names
    records = _enrich_vendor_names(data_source, records)

    return success_response(
        data=records,
        message=f"Found {len(records)} application(s) matching your criteria.",
    )


def _resolve_vendor_ids(data_source: DataSource, vendor_name: str) -> list[str]:
    """Resolve a vendor name to sys_ids via partial match.

    Args:
        data_source: The data source to query.
        vendor_name: Partial or full vendor name.

    Returns:
        List of matching vendor sys_ids.
    """
    vendor_result = data_source.query(
        table="core_company",
        filters=[{"field": "name", "operator": "LIKE", "value": vendor_name}],
        fields=["sys_id"],
    )
    if "error" in vendor_result:
        return []
    return [v["sys_id"] for v in vendor_result.get("result", [])]


def _enrich_vendor_names(data_source: DataSource, records: list[dict]) -> list[dict]:
    """Replace vendor sys_id references with vendor names.

    Args:
        data_source: The data source to query vendor names.
        records: Application records with vendor sys_id fields.

    Returns:
        Records with vendor_name field added.
    """
    # Get all vendors for lookup
    vendor_result = data_source.query(
        table="core_company",
        fields=["sys_id", "name"],
        limit=100,
    )
    if "error" in vendor_result:
        return records

    vendor_map = {v["sys_id"]: v["name"] for v in vendor_result.get("result", [])}

    for record in records:
        vendor_id = record.get("vendor", "")
        record["vendor_name"] = vendor_map.get(vendor_id, "Unknown")

    return records
