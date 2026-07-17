"""Tool: search_technology_usage

Search technology products in use — versions, install counts, vendors,
and end-of-support dates. Queries cmdb_software_product_model and
cmdb_sam_sw_install tables.

Maps to production FR-04: Technology Usage Query.
"""

from datetime import date
from typing import Any

from mcp_server.data.data_source import DataSource
from mcp_server.shared.response import success_response, not_found_response
from mcp_server.shared.validation import validate_input


TOOL_NAME = "search_technology_usage"
TABLE_PRODUCTS = "cmdb_software_product_model"
TABLE_INSTALLS = "cmdb_sam_sw_install"


def handle(params: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    """Search technology products in use with version and install details.

    Args:
        params: Validated input parameters.
        context: User context. Must contain 'data_source'.

    Returns:
        Structured response with technology usage data.
    """
    # Validate input
    validation_error = validate_input(TOOL_NAME, params)
    if validation_error:
        return validation_error

    data_source: DataSource = context["data_source"]

    # Build filters for product model table
    filters: list[dict[str, str]] = []

    if "product_name" in params:
        filters.append({"field": "name", "operator": "LIKE", "value": params["product_name"]})

    if "category" in params:
        filters.append({"field": "category", "operator": "=", "value": params["category"]})

    if "technology_type" in params:
        filters.append({"field": "technology_type", "operator": "=", "value": params["technology_type"]})

    if "vendor" in params:
        vendor_name = params["vendor"]
        vendor_ids = _resolve_vendor_ids(data_source, vendor_name)
        if vendor_ids:
            filters.append({"field": "vendor", "operator": "IN", "value": ",".join(vendor_ids)})
        else:
            return not_found_response(f"No vendor found matching '{vendor_name}'.")

    include_obsolete = params.get("include_obsolete", True)
    if not include_obsolete:
        filters.append({"field": "is_current", "operator": "=", "value": "true"})

    limit = params.get("limit", 20)

    # Query product models
    result = data_source.query(table=TABLE_PRODUCTS, filters=filters, limit=limit)

    if "error" in result:
        return result

    products = result.get("result", [])
    if not products:
        return not_found_response("No technology products match the specified criteria.")

    # Enrich with vendor names and installation details
    products = _enrich_vendor_names(data_source, products)
    products = _enrich_install_details(data_source, products)
    products = _add_support_status(products)

    return success_response(
        data=products,
        message=f"Found {len(products)} technology product(s) in use.",
    )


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
    """Replace vendor sys_id with vendor name."""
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


def _enrich_install_details(data_source: DataSource, products: list[dict]) -> list[dict]:
    """Add installation counts by environment from cmdb_sam_sw_install."""
    install_result = data_source.query(table=TABLE_INSTALLS, limit=100)
    if "error" in install_result:
        return products

    installs = install_result.get("result", [])

    for product in products:
        product_id = product.get("sys_id", "")
        product_installs = [i for i in installs if i.get("software_product") == product_id]

        product["installations"] = {
            "total": len(product_installs),
            "by_environment": {},
        }

        # Count by environment
        for inst in product_installs:
            env = inst.get("environment", "Unknown")
            product["installations"]["by_environment"][env] = (
                product["installations"]["by_environment"].get(env, 0) + 1
            )

    return products


def _add_support_status(products: list[dict]) -> list[dict]:
    """Add support status based on end_of_support date."""
    today = date.today()

    for product in products:
        eos = product.get("end_of_support", "")
        if not eos:
            product["support_status"] = "Unknown"
            continue

        try:
            eos_date = date.fromisoformat(eos)
            days_remaining = (eos_date - today).days

            if days_remaining < 0:
                product["support_status"] = "End of Life"
                product["days_past_eol"] = abs(days_remaining)
            elif days_remaining <= 180:
                product["support_status"] = "Approaching EOL"
                product["days_until_eol"] = days_remaining
            elif days_remaining <= 365:
                product["support_status"] = "Within 1 Year"
                product["days_until_eol"] = days_remaining
            else:
                product["support_status"] = "Supported"
                product["days_until_eol"] = days_remaining
        except ValueError:
            product["support_status"] = "Unknown"

    return products
