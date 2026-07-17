"""Acceptance Tests — CMDB Insight Phase 0 Spike.

These tests map directly to the stakeholder acceptance criteria from:
- .kiro/specs/phase0-spike/requirements.md (AC-01 through AC-08)
- docs/REQUIREMENTS_SERVICENOW_ARCHITECTS.md (AC-01 through AC-10)

Run with: python -m pytest tests/test_acceptance.py -v

Each test is self-contained and verifies a specific stakeholder requirement.
A passing test suite means the prototype meets the demo criteria.
"""

import json
import pytest
from datetime import date, timedelta

from mcp_server.data.data_source import get_data_source
from mcp_server.tools import (
    search_applications,
    get_license_summary,
    search_contracts,
    get_vendor_exposure,
    find_similar_solutions,
    query_cmdb,
)


# --- Fixtures ---


@pytest.fixture
def data_source():
    """Provide a mock data source for all tests."""
    return get_data_source("mock")


@pytest.fixture
def context(data_source):
    """Provide the tool context dict."""
    return {"data_source": data_source}


# =============================================================================
# AC-01: Architect can search for applications by category
# Stakeholder says: "Show me all CRM applications" → gets list from mock data
# =============================================================================


class TestAC01_SearchApplicationsByCategory:
    """AC-01: Search applications by category returns correct results."""

    def test_crm_category_returns_results(self, context):
        """CRM category search returns at least 1 application."""
        result = search_applications.handle({"category": "CRM"}, context)
        assert "error" not in result
        assert result["count"] >= 1

    def test_crm_results_have_required_fields(self, context):
        """Results include key fields architects need."""
        result = search_applications.handle({"category": "CRM"}, context)
        required_fields = ["name", "category", "vendor_name", "operational_status", "business_criticality"]
        for record in result["results"]:
            for field in required_fields:
                assert field in record, f"Missing field '{field}' in result"

    def test_security_category_returns_results(self, context):
        """Security category returns security tools."""
        result = search_applications.handle({"category": "Security"}, context)
        assert "error" not in result
        assert result["count"] >= 1
        for r in result["results"]:
            assert r["category"] == "Security"

    def test_name_partial_match_works(self, context):
        """Partial name search finds matching applications."""
        result = search_applications.handle({"name": "Oracle"}, context)
        assert "error" not in result
        assert result["count"] >= 1
        assert any("Oracle" in r["name"] for r in result["results"])

    def test_vendor_filter_works(self, context):
        """Filtering by vendor name returns only that vendor's apps."""
        result = search_applications.handle({"vendor": "Microsoft"}, context)
        assert "error" not in result
        assert result["count"] >= 1
        for r in result["results"]:
            assert r["vendor_name"] == "Microsoft"

    def test_operational_status_filter(self, context):
        """Filtering by status returns only matching apps."""
        result = search_applications.handle({"operational_status": "Retired"}, context)
        assert "error" not in result
        assert result["count"] >= 1
        for r in result["results"]:
            assert r["operational_status"] == "Retired"


# =============================================================================
# AC-02: Architect can search contracts by expiry
# Stakeholder says: "What contracts expire in the next 90 days?" → gets results
# =============================================================================


class TestAC02_ContractExpirySearch:
    """AC-02: Contract expiry search returns correct results."""

    def test_expiring_within_days_returns_results(self, context):
        """Contracts expiring within 365 days returns some results."""
        result = search_contracts.handle({"expiring_within_days": 365}, context)
        assert "error" not in result
        assert result["count"] >= 1

    def test_expiring_contracts_have_correct_dates(self, context):
        """All returned contracts have end_date within the specified range."""
        days = 365
        result = search_contracts.handle({"expiring_within_days": days}, context)
        today = date.today()
        cutoff = today + timedelta(days=days)

        for record in result["results"]:
            end_date = date.fromisoformat(record["end_date"])
            assert today <= end_date <= cutoff, (
                f"Contract '{record['contract_name']}' end_date {end_date} "
                f"is not between {today} and {cutoff}"
            )

    def test_expiring_contracts_sorted_by_date(self, context):
        """Results are sorted by expiry date (soonest first)."""
        result = search_contracts.handle({"expiring_within_days": 365}, context)
        dates = [r["end_date"] for r in result["results"]]
        assert dates == sorted(dates)

    def test_vendor_filter_with_expiry(self, context):
        """Can combine vendor and expiry filters."""
        result = search_contracts.handle(
            {"vendor": "Oracle", "expiring_within_days": 365}, context
        )
        # Should either find results or return not_found — not an error
        assert result.get("error") in (None, "not_found")

    def test_contract_type_filter(self, context):
        """Contract type filter returns correct types."""
        result = search_contracts.handle({"contract_type": "Subscription"}, context)
        assert "error" not in result
        for r in result["results"]:
            assert r["contract_type"] == "Subscription"

    def test_state_filter(self, context):
        """Contract state filter works."""
        result = search_contracts.handle({"state": "Expired"}, context)
        assert "error" not in result
        assert result["count"] >= 1
        for r in result["results"]:
            assert r["state"] == "Expired"


# =============================================================================
# AC-03: Architect can get vendor exposure report
# Stakeholder says: "What is our exposure to Oracle?" → aggregated report
# =============================================================================


class TestAC03_VendorExposure:
    """AC-03: Vendor exposure report is accurate and comprehensive."""

    def test_single_vendor_returns_report(self, context):
        """Named vendor query returns structured exposure report."""
        result = get_vendor_exposure.handle({"vendor_name": "Oracle"}, context)
        assert "error" not in result
        report = result["result"]
        assert "vendor" in report
        assert "applications" in report
        assert "contracts" in report
        assert "licenses" in report
        assert "total_spend" in report

    def test_vendor_report_has_correct_vendor(self, context):
        """Report identifies the correct vendor."""
        result = get_vendor_exposure.handle({"vendor_name": "Oracle"}, context)
        assert result["result"]["vendor"]["name"] == "Oracle"

    def test_vendor_report_applications_counted(self, context):
        """Applications count matches actual apps from that vendor."""
        result = get_vendor_exposure.handle({"vendor_name": "Oracle"}, context)
        assert result["result"]["applications"]["count"] >= 1

    def test_vendor_report_contracts_have_values(self, context):
        """Contract section includes financial values."""
        result = get_vendor_exposure.handle({"vendor_name": "Oracle"}, context)
        contracts = result["result"]["contracts"]
        assert contracts["total_value"] > 0
        assert contracts["annual_value"] > 0

    def test_vendor_report_total_spend_calculated(self, context):
        """Total spend section aggregates correctly."""
        result = get_vendor_exposure.handle({"vendor_name": "Oracle"}, context)
        spend = result["result"]["total_spend"]
        assert spend["total_annual"] > 0
        assert spend["total_annual"] == spend["annual_contract_value"] + spend["license_cost"]

    def test_top_vendors_ranked_by_value(self, context):
        """Top-N vendors are ranked by total contract value descending."""
        result = get_vendor_exposure.handle({"top_n": 5}, context)
        assert "error" not in result
        assert result["count"] == 5
        values = [v["total_contract_value"] for v in result["results"]]
        assert values == sorted(values, reverse=True)

    def test_unknown_vendor_returns_not_found(self, context):
        """Non-existent vendor returns not_found error."""
        result = get_vendor_exposure.handle({"vendor_name": "NonExistentVendor"}, context)
        assert result["error"] == "not_found"


# =============================================================================
# AC-04: Architect can find similar solutions
# Stakeholder says: "Find solutions similar to a customer portal" → ranked matches
# =============================================================================


class TestAC04_SimilarSolutions:
    """AC-04: Similar solutions finder returns relevant matches."""

    def test_customer_portal_finds_matches(self, context):
        """Searching for 'customer portal' finds relevant applications."""
        result = find_similar_solutions.handle(
            {"capability_description": "customer portal for self-service"}, context
        )
        assert "error" not in result
        assert result["count"] >= 1

    def test_results_ranked_by_relevance(self, context):
        """Results are sorted by relevance score descending."""
        result = find_similar_solutions.handle(
            {"capability_description": "customer portal for self-service"}, context
        )
        scores = [r["relevance_score"] for r in result["results"]]
        assert scores == sorted(scores, reverse=True)

    def test_results_include_explanation(self, context):
        """Each result includes a match explanation."""
        result = find_similar_solutions.handle(
            {"capability_description": "security monitoring and threat detection"}, context
        )
        assert "error" not in result
        for r in result["results"]:
            assert "match_explanation" in r
            assert "matched_keywords" in r

    def test_limit_respected(self, context):
        """Limit parameter caps the number of results."""
        result = find_similar_solutions.handle(
            {"capability_description": "enterprise software management", "limit": 3}, context
        )
        assert result["count"] <= 3

    def test_empty_keywords_handled(self, context):
        """Description with only stop words returns helpful error."""
        result = find_similar_solutions.handle(
            {"capability_description": "a the is"}, context
        )
        assert result["error"] == "not_found"


# =============================================================================
# AC-05: Denied table returns clear error
# Stakeholder says: Generic query against denied table returns access_denied
# =============================================================================


class TestAC05_DenyList:
    """AC-05: Table deny-list enforced with clear error messages."""

    def test_denied_table_returns_access_denied(self, context):
        """Querying a denied table returns access_denied error."""
        result = query_cmdb.handle({"table": "sys_user"}, context)
        assert result["error"] == "access_denied"
        assert "sys_user" in result["message"]

    def test_denied_table_sys_user_group(self, context):
        """sys_user_group is also denied."""
        result = query_cmdb.handle({"table": "sys_user_group"}, context)
        assert result["error"] == "access_denied"

    def test_denied_table_cmdb_ci_server(self, context):
        """cmdb_ci_server is denied."""
        result = query_cmdb.handle({"table": "cmdb_ci_server"}, context)
        assert result["error"] == "access_denied"

    def test_denied_table_case_insensitive(self, context):
        """Deny-list check is case-insensitive."""
        result = query_cmdb.handle({"table": "SYS_USER"}, context)
        assert result["error"] == "access_denied"

    def test_allowed_table_works(self, context):
        """Non-denied tables query successfully."""
        result = query_cmdb.handle({"table": "cmdb_ci_appl", "limit": 3}, context)
        assert "error" not in result
        assert result["count"] == 3

    def test_error_message_is_clear(self, context):
        """Error message explicitly names the denied table."""
        result = query_cmdb.handle({"table": "cmdb_ci_ip_address"}, context)
        assert result["error"] == "access_denied"
        assert "cmdb_ci_ip_address" in result["message"]


# =============================================================================
# AC-06: Invalid input returns descriptive validation error
# Stakeholder says: All tools validate input and reject malformed requests
# =============================================================================


class TestAC06_InputValidation:
    """AC-06: Input validation returns helpful error messages."""

    def test_query_cmdb_missing_table(self, context):
        """query_cmdb without required 'table' field returns validation error."""
        result = query_cmdb.handle({}, context)
        assert result["error"] == "validation_error"
        assert "table" in result["message"].lower()

    def test_find_similar_missing_description(self, context):
        """find_similar_solutions without description returns validation error."""
        result = find_similar_solutions.handle({}, context)
        assert result["error"] == "validation_error"

    def test_find_similar_description_too_short(self, context):
        """Description shorter than minLength rejected."""
        result = find_similar_solutions.handle({"capability_description": "ab"}, context)
        assert result["error"] == "validation_error"

    def test_invalid_enum_value_rejected(self, context):
        """Invalid enum value for operational_status is rejected."""
        result = search_applications.handle(
            {"operational_status": "InvalidStatus"}, context
        )
        assert result["error"] == "validation_error"

    def test_invalid_contract_type_rejected(self, context):
        """Invalid contract_type enum value rejected."""
        result = search_contracts.handle({"contract_type": "FakeType"}, context)
        assert result["error"] == "validation_error"

    def test_limit_over_max_rejected(self, context):
        """Limit exceeding maximum (100) is rejected."""
        result = search_applications.handle({"limit": 200}, context)
        assert result["error"] == "validation_error"

    def test_limit_below_min_rejected(self, context):
        """Limit below minimum (1) is rejected."""
        result = search_applications.handle({"limit": 0}, context)
        assert result["error"] == "validation_error"


# =============================================================================
# AC-07: All tools callable via MCP (verified by MCP server registration)
# =============================================================================


class TestAC07_MCPRegistration:
    """AC-07: All tools are registered and callable via MCP server."""

    def test_mcp_server_imports(self):
        """MCP server module imports without errors."""
        from mcp_server.server import mcp as mcp_server
        assert mcp_server is not None

    @pytest.mark.asyncio
    async def test_all_six_tools_registered(self):
        """All 6 tools are registered in the MCP server."""
        from mcp_server.server import mcp as mcp_server
        tools = await mcp_server.list_tools()
        tool_names = [t.name for t in tools]
        assert len(tools) == 7
        expected = [
            "search_applications_tool",
            "get_license_summary_tool",
            "search_contracts_tool",
            "get_vendor_exposure_tool",
            "find_similar_solutions_tool",
            "query_cmdb_tool",
            "search_technology_usage_tool",
        ]
        for name in expected:
            assert name in tool_names, f"Tool '{name}' not registered in MCP server"

    @pytest.mark.asyncio
    async def test_tools_have_descriptions(self):
        """Each tool has a non-empty description."""
        from mcp_server.server import mcp as mcp_server
        tools = await mcp_server.list_tools()
        for tool in tools:
            assert tool.description, f"Tool '{tool.name}' has no description"
            assert len(tool.description) > 20, f"Tool '{tool.name}' description too short"


# =============================================================================
# AC-08: Row limit enforced on all queries
# Stakeholder says: Max 100 records returned per query
# =============================================================================


class TestAC08_RowLimitEnforcement:
    """AC-08: Row limit (100) is enforced on all queries."""

    def test_generic_query_enforces_limit(self, context):
        """query_cmdb never returns more than 100 records."""
        result = query_cmdb.handle({"table": "cmdb_ci_appl", "limit": 100}, context)
        assert "error" not in result
        assert result["count"] <= 100

    def test_search_applications_limit_default(self, context):
        """Default limit is 20."""
        result = search_applications.handle({}, context)
        assert "error" not in result
        assert result["count"] <= 20

    def test_search_applications_custom_limit(self, context):
        """Custom limit is respected."""
        result = search_applications.handle({"limit": 5}, context)
        assert "error" not in result
        assert result["count"] <= 5

    def test_data_source_enforces_max_100(self, data_source):
        """Data source layer caps at 100 regardless of requested limit."""
        result = data_source.query("cmdb_ci_appl", limit=500)
        assert result["count"] <= 100


# =============================================================================
# FR-10 (Production): Read-only operations — no write capabilities
# =============================================================================


class TestFR10_ReadOnly:
    """FR-10: All tools are read-only — no write operations exposed."""

    def test_no_create_tool(self):
        """No create/write tool exists."""
        from mcp_server import tools
        tool_modules = dir(tools)
        write_keywords = ["create", "update", "delete", "write", "modify", "patch"]
        for module in tool_modules:
            for keyword in write_keywords:
                assert keyword not in module.lower(), (
                    f"Found potentially writable tool module: {module}"
                )

    def test_data_source_has_no_write_methods(self, data_source):
        """DataSource only exposes query method — no write methods."""
        write_methods = ["insert", "update", "delete", "create", "write", "patch"]
        for method in write_methods:
            assert not hasattr(data_source, method), (
                f"DataSource has write method: {method}"
            )


# =============================================================================
# NFR-08 (Production): Performance — response under threshold
# =============================================================================


class TestNFR08_Performance:
    """NFR-08: Tool responses complete within acceptable time."""

    def test_search_applications_under_2_seconds(self, context):
        """search_applications responds in under 2 seconds."""
        import time
        start = time.time()
        search_applications.handle({"category": "CRM"}, context)
        elapsed = time.time() - start
        assert elapsed < 2.0, f"Took {elapsed:.2f}s — exceeds 2s threshold"

    def test_vendor_exposure_under_2_seconds(self, context):
        """get_vendor_exposure (cross-table aggregation) under 2 seconds."""
        import time
        start = time.time()
        get_vendor_exposure.handle({"vendor_name": "Oracle"}, context)
        elapsed = time.time() - start
        assert elapsed < 2.0, f"Took {elapsed:.2f}s — exceeds 2s threshold"

    def test_find_similar_under_2_seconds(self, context):
        """find_similar_solutions (full-text scan) under 2 seconds."""
        import time
        start = time.time()
        find_similar_solutions.handle(
            {"capability_description": "customer portal self service management"}, context
        )
        elapsed = time.time() - start
        assert elapsed < 2.0, f"Took {elapsed:.2f}s — exceeds 2s threshold"


# =============================================================================
# License Compliance (FR-02 from production requirements)
# =============================================================================


class TestLicenseCompliance:
    """FR-02: License compliance visibility."""

    def test_non_compliant_licenses_found(self, context):
        """Can find non-compliant licenses."""
        result = get_license_summary.handle({"compliance_status": "Non-compliant"}, context)
        assert "error" not in result
        assert result["count"] >= 1

    def test_over_allocated_licenses_found(self, context):
        """Can find over-allocated licenses."""
        result = get_license_summary.handle({"compliance_status": "Over-allocated"}, context)
        assert "error" not in result
        assert result["count"] >= 1

    def test_aggregate_shows_compliance_gaps(self, context):
        """Aggregate summary reveals compliance issues."""
        result = get_license_summary.handle({"include_aggregate": True}, context)
        assert "error" not in result
        aggregate = result["metadata"]["aggregate"]
        assert aggregate["non_compliant_count"] >= 1
        assert aggregate["total_licenses"] > 0
        assert aggregate["utilization_percent"] > 0

    def test_vendor_license_filter(self, context):
        """Can filter licenses by vendor."""
        result = get_license_summary.handle({"vendor": "Microsoft"}, context)
        assert "error" not in result
        assert result["count"] >= 1
        for r in result["results"]:
            assert r["vendor_name"] == "Microsoft"


# =============================================================================
# FR-04 (Production): Technology Usage Query
# =============================================================================


class TestFR04_TechnologyUsage:
    """FR-04: Technology usage visibility — products, versions, counts, EOL status."""

    def test_search_by_category_database(self, context):
        """Can find database products."""
        from mcp_server.tools import search_technology_usage
        result = search_technology_usage.handle({"category": "Database"}, context)
        assert "error" not in result
        assert result["count"] >= 1
        for r in result["results"]:
            assert r.get("category") == "Database"

    def test_search_by_product_name(self, context):
        """Partial name search works."""
        from mcp_server.tools import search_technology_usage
        result = search_technology_usage.handle({"product_name": "Java"}, context)
        assert "error" not in result
        assert result["count"] >= 1
        assert any("Java" in r["name"] for r in result["results"])

    def test_search_by_vendor(self, context):
        """Vendor filter returns only that vendor's products."""
        from mcp_server.tools import search_technology_usage
        result = search_technology_usage.handle({"vendor": "Microsoft"}, context)
        assert "error" not in result
        assert result["count"] >= 1
        for r in result["results"]:
            assert r["vendor_name"] == "Microsoft"

    def test_includes_version_info(self, context):
        """Results include version and is_current fields."""
        from mcp_server.tools import search_technology_usage
        result = search_technology_usage.handle({"product_name": "Windows"}, context)
        assert "error" not in result
        for r in result["results"]:
            assert "version" in r
            assert "is_current" in r

    def test_includes_support_status(self, context):
        """Results include support_status field."""
        from mcp_server.tools import search_technology_usage
        result = search_technology_usage.handle({}, context)
        assert "error" not in result
        for r in result["results"]:
            assert r.get("support_status") in ("Supported", "Within 1 Year", "Approaching EOL", "End of Life", "Unknown")

    def test_includes_install_details(self, context):
        """Results include installation breakdown."""
        from mcp_server.tools import search_technology_usage
        result = search_technology_usage.handle({"product_name": "Oracle"}, context)
        assert "error" not in result
        for r in result["results"]:
            assert "installations" in r
            assert "total" in r["installations"]
            assert "by_environment" in r["installations"]

    def test_exclude_obsolete(self, context):
        """include_obsolete=false filters out non-current versions."""
        from mcp_server.tools import search_technology_usage
        result = search_technology_usage.handle({"include_obsolete": False}, context)
        assert "error" not in result
        for r in result["results"]:
            assert r.get("is_current") is True

    def test_include_obsolete_shows_old_versions(self, context):
        """include_obsolete=true includes non-current versions."""
        from mcp_server.tools import search_technology_usage
        result = search_technology_usage.handle({"include_obsolete": True}, context)
        assert "error" not in result
        has_obsolete = any(r.get("is_current") is False for r in result["results"])
        assert has_obsolete, "Expected at least one obsolete product"

    def test_unknown_vendor_returns_not_found(self, context):
        """Non-existent vendor returns not_found."""
        from mcp_server.tools import search_technology_usage
        result = search_technology_usage.handle({"vendor": "NonExistentVendor"}, context)
        assert result["error"] == "not_found"

    def test_limit_respected(self, context):
        """Limit parameter caps results."""
        from mcp_server.tools import search_technology_usage
        result = search_technology_usage.handle({"limit": 3}, context)
        assert "error" not in result
        assert result["count"] <= 3

    def test_mcp_server_has_7_tools(self):
        """MCP server now registers 7 tools (including search_technology_usage)."""
        import asyncio
        from mcp_server.server import mcp as mcp_server
        tools = asyncio.run(mcp_server.list_tools())
        tool_names = [t.name for t in tools]
        assert len(tools) == 7
        assert "search_technology_usage_tool" in tool_names
