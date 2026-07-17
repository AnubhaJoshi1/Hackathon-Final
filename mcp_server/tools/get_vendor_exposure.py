"""Tool: get_vendor_exposure

Get consolidated vendor exposure report — applications, contracts, licenses, total spend.
Aggregates across all 4 CMDB tables.
"""

from typing import Any

from mcp_server.data.data_source import DataSource
from mcp_server.shared.response import success_response, not_found_response
from mcp_server.shared.validation import validate_input


TOOL_NAME = "get_vendor_exposure"


def handle(params: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """Get vendor exposure report.

    If vendor_name is provided, returns detailed exposure for that vendor.
    If omitted, returns top-N vendors ranked by total contract value.

    Args:
        params: Validated input parameters (vendor_name, top_n).
        context: User context. Must contain 'data_source'.

    Returns:
        Structured vendor exposure report.
    """
    # Validate input
    validation_error = validate_input(TOOL_NAME, params)
    if validation_error:
        return validation_error

    data_source: DataSource = context["data_source"]

    if "vendor_name" in params:
        return _single_vendor_report(data_source, params["vendor_name"])
    else:
        top_n = params.get("top_n", 10)
        return _top_vendors_report(data_source, top_n)


def _single_vendor_report(data_source: DataSource, vendor_name: str) -> dict[str, Any]:
    """Build exposure report for a single vendor.

    Args:
        data_source: Data source to query.
        vendor_name: Vendor name (partial match).

    Returns:
        Detailed vendor exposure report.
    """
    # Find vendor(s)
    vendor_result = data_source.query(
        table="core_company",
        filters=[{"field": "name", "operator": "LIKE", "value": vendor_name}],
    )
    if "error" in vendor_result:
        return vendor_result

    vendors = vendor_result.get("result", [])
    if not vendors:
        return not_found_response(f"No vendor found matching '{vendor_name}'.")

    # Use first matching vendor
    vendor = vendors[0]
    vendor_id = vendor["sys_id"]

    # Get applications
    apps_result = data_source.query(
        table="cmdb_ci_appl",
        filters=[{"field": "vendor", "operator": "=", "value": vendor_id}],
        limit=100,
    )
    apps = apps_result.get("result", []) if "error" not in apps_result else []

    # Get contracts
    contracts_result = data_source.query(
        table="ast_contract",
        filters=[{"field": "vendor", "operator": "=", "value": vendor_id}],
        limit=100,
    )
    contracts = contracts_result.get("result", []) if "error" not in contracts_result else []

    # Get licenses
    licenses_result = data_source.query(
        table="alm_license",
        filters=[{"field": "vendor", "operator": "=", "value": vendor_id}],
        limit=100,
    )
    licenses = licenses_result.get("result", []) if "error" not in licenses_result else []

    # Compute aggregates
    total_contract_value = sum(c.get("total_value", 0) for c in contracts)
    total_annual_value = sum(c.get("annual_value", 0) for c in contracts)
    active_contracts = [c for c in contracts if c.get("state") == "Active"]
    total_license_cost = sum(lic.get("cost", 0) for lic in licenses)
    non_compliant_licenses = [
        lic for lic in licenses
        if lic.get("compliance_status") in ("Non-compliant", "Over-allocated")
    ]

    report = {
        "vendor": {
            "name": vendor["name"],
            "sys_id": vendor_id,
            "industry": vendor.get("industry", ""),
            "country": vendor.get("country", ""),
        },
        "applications": {
            "count": len(apps),
            "items": [
                {"name": a["name"], "category": a.get("category", ""), "status": a.get("operational_status", "")}
                for a in apps
            ],
        },
        "contracts": {
            "count": len(contracts),
            "active_count": len(active_contracts),
            "total_value": total_contract_value,
            "annual_value": total_annual_value,
            "items": [
                {
                    "name": c["contract_name"],
                    "type": c.get("contract_type", ""),
                    "state": c.get("state", ""),
                    "end_date": c.get("end_date", ""),
                    "annual_value": c.get("annual_value", 0),
                }
                for c in contracts
            ],
        },
        "licenses": {
            "count": len(licenses),
            "total_cost": total_license_cost,
            "non_compliant_count": len(non_compliant_licenses),
            "items": [
                {
                    "product": lic["product_name"],
                    "type": lic.get("license_type", ""),
                    "compliance": lic.get("compliance_status", ""),
                    "utilization": f"{lic.get('used_allocations', 0)}/{lic.get('total_allocations', 0)}",
                }
                for lic in licenses
            ],
        },
        "total_spend": {
            "contract_value": total_contract_value,
            "annual_contract_value": total_annual_value,
            "license_cost": total_license_cost,
            "total_annual": total_annual_value + total_license_cost,
        },
    }

    return success_response(
        data=report,
        message=f"Vendor exposure report for {vendor['name']}.",
    )


def _top_vendors_report(data_source: DataSource, top_n: int) -> dict[str, Any]:
    """Build ranked list of vendors by total contract value.

    Args:
        data_source: Data source to query.
        top_n: Number of top vendors to return.

    Returns:
        Ranked list of vendors with exposure summary.
    """
    # Get all vendors
    vendor_result = data_source.query(table="core_company", limit=100)
    if "error" in vendor_result:
        return vendor_result

    vendors = vendor_result.get("result", [])

    # Get all contracts and licenses
    contracts_result = data_source.query(table="ast_contract", limit=100)
    contracts = contracts_result.get("result", []) if "error" not in contracts_result else []

    apps_result = data_source.query(table="cmdb_ci_appl", limit=100)
    apps = apps_result.get("result", []) if "error" not in apps_result else []

    licenses_result = data_source.query(table="alm_license", limit=100)
    licenses = licenses_result.get("result", []) if "error" not in licenses_result else []

    # Build vendor summaries
    vendor_summaries = []
    for vendor in vendors:
        vid = vendor["sys_id"]
        v_contracts = [c for c in contracts if c.get("vendor") == vid]
        v_apps = [a for a in apps if a.get("vendor") == vid]
        v_licenses = [lic for lic in licenses if lic.get("vendor") == vid]

        total_contract_value = sum(c.get("total_value", 0) for c in v_contracts)
        annual_value = sum(c.get("annual_value", 0) for c in v_contracts)
        license_cost = sum(lic.get("cost", 0) for lic in v_licenses)

        vendor_summaries.append({
            "vendor_name": vendor["name"],
            "vendor_id": vid,
            "application_count": len(v_apps),
            "contract_count": len(v_contracts),
            "total_contract_value": total_contract_value,
            "annual_contract_value": annual_value,
            "license_count": len(v_licenses),
            "license_cost": license_cost,
            "total_annual_spend": annual_value + license_cost,
        })

    # Sort by total contract value descending
    vendor_summaries.sort(key=lambda v: v["total_contract_value"], reverse=True)

    # Return top N
    top_vendors = vendor_summaries[:top_n]

    return success_response(
        data=top_vendors,
        message=f"Top {len(top_vendors)} vendors by total contract value.",
    )
