"""Tool: get_license_summary

Query license positions showing entitlements, usage, and compliance status.
Queries the alm_license table.
"""

from typing import Any

from mcp_server.data.data_source import DataSource
from mcp_server.shared.response import success_response, not_found_response
from mcp_server.shared.validation import validate_input


TOOL_NAME = "get_license_summary"
TABLE = "alm_license"


def handle(params: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """Query license positions with optional filtering and aggregation.

    Args:
        params: Validated input parameters (vendor, product_name, compliance_status, include_aggregate).
        context: User context. Must contain 'data_source'.

    Returns:
        Structured response with license records and optional aggregate summary.
    """
    # Validate input
    validation_error = validate_input(TOOL_NAME, params)
    if validation_error:
        return validation_error

    data_source: DataSource = context["data_source"]

    # Build filters
    filters: list[dict[str, str]] = []

    if "vendor" in params:
        vendor_name = params["vendor"]
        vendor_ids = _resolve_vendor_ids(data_source, vendor_name)
        if vendor_ids:
            filters.append({"field": "vendor", "operator": "IN", "value": ",".join(vendor_ids)})
        else:
            return not_found_response(f"No vendor found matching '{vendor_name}'.")

    if "product_name" in params:
        filters.append({"field": "product_name", "operator": "LIKE", "value": params["product_name"]})

    if "compliance_status" in params:
        filters.append({"field": "compliance_status", "operator": "=", "value": params["compliance_status"]})

    # Query data source
    result = data_source.query(table=TABLE, filters=filters, limit=100)

    if "error" in result:
        return result

    records = result.get("result", [])
    if not records:
        return not_found_response("No licenses match the specified criteria.")

    # Enrich with vendor names
    records = _enrich_vendor_names(data_source, records)

    # Build response
    include_aggregate = params.get("include_aggregate", False)

    if include_aggregate:
        aggregate = _compute_aggregate(records)
        return success_response(
            data=records,
            message=f"Found {len(records)} license(s).",
            metadata={"aggregate": aggregate},
        )

    return success_response(
        data=records,
        message=f"Found {len(records)} license(s) matching your criteria.",
    )


def _compute_aggregate(records: list[dict]) -> dict[str, Any]:
    """Compute aggregate license summary.

    Args:
        records: List of license records.

    Returns:
        Aggregate summary dict.
    """
    total_licenses = len(records)
    total_allocations = sum(r.get("total_allocations", 0) for r in records)
    total_used = sum(r.get("used_allocations", 0) for r in records)
    total_cost = sum(r.get("cost", 0) for r in records)
    non_compliant_count = sum(
        1 for r in records if r.get("compliance_status") in ("Non-compliant", "Over-allocated")
    )
    compliant_count = total_licenses - non_compliant_count

    return {
        "total_licenses": total_licenses,
        "total_allocations": total_allocations,
        "total_used": total_used,
        "utilization_percent": round((total_used / total_allocations * 100), 1) if total_allocations > 0 else 0,
        "compliant_count": compliant_count,
        "non_compliant_count": non_compliant_count,
        "total_cost": total_cost,
    }


def _resolve_vendor_ids(data_source: DataSource, vendor_name: str) -> list[str]:
    """Resolve a vendor name to sys_ids via partial match."""
    vendor_result = data_source.query(
        table="core_company",
        filters=[{"field": "name", "operator": "LIKE", "value": vendor_name}],
        fields=["sys_id"],
    )
    if "error" in vendor_result:
        return []
    return [v["sys_id"] for v in vendor_result.get("result", [])]


def _enrich_vendor_names(data_source: DataSource, records: list[dict]) -> list[dict]:
    """Replace vendor sys_id references with vendor names."""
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
