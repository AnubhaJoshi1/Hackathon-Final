"""Tool: search_contracts

Search contracts by vendor, type, state, or expiry date range.
Queries the ast_contract table.
"""

from datetime import date, timedelta
from typing import Any

from mcp_server.data.data_source import DataSource
from mcp_server.shared.response import success_response, not_found_response
from mcp_server.shared.validation import validate_input


TOOL_NAME = "search_contracts"
TABLE = "ast_contract"


def handle(params: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """Search for contracts matching the given criteria.

    Args:
        params: Validated input parameters (vendor, contract_type, state, expiring_within_days, limit).
        context: User context. Must contain 'data_source'.

    Returns:
        Structured response with matching contracts.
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

    if "contract_type" in params:
        filters.append({"field": "contract_type", "operator": "=", "value": params["contract_type"]})

    if "state" in params:
        filters.append({"field": "state", "operator": "=", "value": params["state"]})

    limit = params.get("limit", 20)

    # Query data source
    result = data_source.query(table=TABLE, filters=filters, limit=100)

    if "error" in result:
        return result

    records = result.get("result", [])

    # Apply expiring_within_days filter (post-query since it requires date math)
    if "expiring_within_days" in params:
        days = params["expiring_within_days"]
        records = _filter_expiring(records, days)

    if not records:
        return not_found_response("No contracts match the specified criteria.")

    # Apply limit after date filtering
    records = records[:limit]

    # Enrich with vendor names
    records = _enrich_vendor_names(data_source, records)

    message = f"Found {len(records)} contract(s) matching your criteria."
    if "expiring_within_days" in params:
        message = f"Found {len(records)} contract(s) expiring within {params['expiring_within_days']} days."

    return success_response(data=records, message=message)


def _filter_expiring(records: list[dict], days: int) -> list[dict]:
    """Filter contracts expiring within N days from today.

    Args:
        records: Contract records with end_date fields.
        days: Number of days from today.

    Returns:
        Contracts whose end_date is between today and today + days.
    """
    today = date.today()
    cutoff = today + timedelta(days=days)

    expiring = []
    for record in records:
        end_date_str = record.get("end_date", "")
        if not end_date_str:
            continue
        try:
            end_date = date.fromisoformat(end_date_str)
            if today <= end_date <= cutoff:
                record["days_until_expiry"] = (end_date - today).days
                expiring.append(record)
        except ValueError:
            continue

    # Sort by expiry date (soonest first)
    expiring.sort(key=lambda r: r.get("end_date", ""))
    return expiring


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
