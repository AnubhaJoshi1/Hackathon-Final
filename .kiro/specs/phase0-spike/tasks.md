# Tasks — Phase 0: Architectural Spike

## Execution Order

Tasks are ordered by dependency. Each task is self-contained and testable on completion.

---

## Task 1: Project Scaffolding & Dependencies
**Estimated:** 30 minutes  
**Covers:** Project structure, Python config, dependency installation

- [ ] Create directory structure as defined in design.md
- [ ] Create `pyproject.toml` with dependencies: `mcp[cli]`, `jsonschema`, `pydantic`, `httpx`
- [ ] Create `__init__.py` files for all packages
- [ ] Verify: `pip install -e .` succeeds and imports work

---

## Task 2: Mock Data Files
**Estimated:** 1-2 hours  
**Covers:** SR-01 (Mock Data Layer)

- [ ] Create `mcp_server/mock_data/core_company.json` — 10+ vendor records (Oracle, Microsoft, SAP, Salesforce, etc.)
- [ ] Create `mcp_server/mock_data/cmdb_ci_appl.json` — 10+ application records across categories (CRM, ERP, Security, DevOps), referencing vendors by sys_id
- [ ] Create `mcp_server/mock_data/ast_contract.json` — 10+ contracts (mix of Active, Expired, Pending), referencing vendors, varying end_dates for expiry testing
- [ ] Create `mcp_server/mock_data/alm_license.json` — 10+ licenses (mix of Compliant, Non-compliant, Over-allocated), referencing vendors and contracts
- [ ] Ensure cross-references are consistent (vendor sys_ids match across tables)
- [ ] Verify: Each JSON file is valid and parseable

---

## Task 3: Shared Utilities
**Estimated:** 1-2 hours  
**Covers:** SR-09 (Deny-List), SR-10 (Input Validation), response formatting

- [ ] Create `mcp_server/config/deny_list.json` with default denied tables: `["cmdb_ci_server", "sys_user", "sys_user_group", "cmdb_ci_ip_address"]`
- [ ] Implement `mcp_server/shared/deny_list.py` — load deny-list, expose `is_table_denied(table: str) -> bool`
- [ ] Implement `mcp_server/shared/validation.py` — load JSON Schema from file, validate input dict, return errors
- [ ] Implement `mcp_server/shared/response.py` — standard success/error response builders
- [ ] Verify: Unit-testable — deny-list rejects blocked tables, validation catches bad input

---

## Task 4: Data Source Abstraction
**Estimated:** 1 hour  
**Covers:** SR-01 (switchable data source), Design D-04

- [ ] Implement `mcp_server/data/data_source.py` — abstract `DataSource` class with `query(table, filters, fields, limit)` method
- [ ] Implement `mcp_server/data/mock_data_source.py` — loads JSON at init, implements filtering logic (supports operators: `=`, `!=`, `LIKE`, `>`, `<`, `>=`, `<=`, `IN`)
- [ ] Implement `mcp_server/data/servicenow_data_source.py` — stub that raises NotImplementedError (placeholder for Phase 1)
- [ ] Add deny-list check inside `DataSource.query()` as defense-in-depth — reject denied tables at the data layer regardless of which tool calls it
- [ ] Add factory function: `get_data_source(source_type: str) -> DataSource`
- [ ] Verify: `MockDataSource` returns correct filtered results from mock JSON
- [ ] Verify: `query()` against a denied table raises access_denied error even when called directly

---

## Task 5: JSON Schemas for All Tools
**Estimated:** 1 hour  
**Covers:** SR-10 (Input Validation), tool definitions for MCP

- [ ] Create `mcp_server/schemas/search_applications.json` — params: name, category, vendor, operational_status, limit
- [ ] Create `mcp_server/schemas/get_license_summary.json` — params: vendor, product_name, compliance_status, include_aggregate
- [ ] Create `mcp_server/schemas/search_contracts.json` — params: vendor, contract_type, state, expiring_within_days, limit
- [ ] Create `mcp_server/schemas/get_vendor_exposure.json` — params: vendor_name, top_n
- [ ] Create `mcp_server/schemas/find_similar_solutions.json` — params: capability_description, limit
- [ ] Create `mcp_server/schemas/query_cmdb.json` — params: table (required), filters, fields, limit
- [ ] Verify: All schemas are valid JSON Schema draft-07

---

## Task 6: Tool — search_applications
**Estimated:** 45 minutes  
**Covers:** SR-02

- [ ] Implement `mcp_server/tools/search_applications.py`
- [ ] Handler: validate input → query `cmdb_ci_appl` via data source → format response
- [ ] Support partial name match (case-insensitive LIKE)
- [ ] Support filtering by category, vendor (by name or sys_id), operational_status
- [ ] Enforce limit (default 20, max 100)
- [ ] Verify: Returns expected apps from mock data for various filter combinations

---

## Task 7: Tool — get_license_summary
**Estimated:** 45 minutes  
**Covers:** SR-03

- [ ] Implement `mcp_server/tools/get_license_summary.py`
- [ ] Handler: validate input → query `alm_license` via data source → format response
- [ ] Support filtering by vendor, product_name, compliance_status
- [ ] When `include_aggregate=true`: add summary (total_licenses, total_in_use, non_compliant_count)
- [ ] Verify: Returns correct license data and aggregates from mock

---

## Task 8: Tool — search_contracts
**Estimated:** 45 minutes  
**Covers:** SR-04

- [ ] Implement `mcp_server/tools/search_contracts.py`
- [ ] Handler: validate input → query `ast_contract` via data source → format response
- [ ] Support filtering by vendor, contract_type, state
- [ ] Support `expiring_within_days` — calculate cutoff date, filter contracts with end_date before cutoff
- [ ] Enforce limit (default 20, max 100)
- [ ] Verify: "Expiring within 90 days" returns correct subset from mock data

---

## Task 9: Tool — get_vendor_exposure
**Estimated:** 1 hour  
**Covers:** SR-05

- [ ] Implement `mcp_server/tools/get_vendor_exposure.py`
- [ ] If `vendor_name` provided: aggregate apps, contracts (count + total_value), licenses (count + compliance) for that vendor
- [ ] If `vendor_name` omitted: return top-N vendors ranked by total contract value
- [ ] Cross-reference all 4 mock data tables
- [ ] Verify: Aggregation math is correct for known mock data

---

## Task 10: Tool — find_similar_solutions
**Estimated:** 1 hour  
**Covers:** SR-06

- [ ] Implement `mcp_server/tools/find_similar_solutions.py`
- [ ] Tokenize `capability_description` into keywords
- [ ] Score each application by keyword matches in: name, short_description, category, used_for
- [ ] Return top-N ranked by score, with match explanation
- [ ] Enforce limit (default 5, max 20)
- [ ] Verify: "customer portal" matches apps with portal/customer in description

---

## Task 11: Tool — query_cmdb (Generic)
**Estimated:** 1 hour  
**Covers:** SR-07, SR-09

- [ ] Implement `mcp_server/tools/query_cmdb.py`
- [ ] Check table against deny-list FIRST — return error if denied
- [ ] Validate filters format (array of {field, operator, value})
- [ ] Query data source with provided filters and field selection
- [ ] Enforce row limit (default 20, max 100)
- [ ] Verify: Denied table returns access_denied error; valid query returns filtered results

---

## Task 11b: Tool — search_technology_usage
**Estimated:** 1 hour  
**Covers:** SR-04 (Technology Usage Query), FR-04

- [x] Create `mcp_server/mock_data/cmdb_software_product_model.json` — 12 products with versions, vendors, EOL dates
- [x] Create `mcp_server/mock_data/cmdb_sam_sw_install.json` — 12 installations with environments
- [x] Create `mcp_server/mock_data/cmdb_ci_service.json` — 10 business services linked to apps
- [x] Create `mcp_server/schemas/search_technology_usage.json`
- [x] Implement `mcp_server/tools/search_technology_usage.py`
- [x] Register in MCP server (server.py) and LangGraph wrappers (tools.py)
- [x] Add 11 acceptance tests
- [x] Verify: 88 tests passing, 7 tools registered

---

## Task 12: MCP Server Integration
**Estimated:** 1-2 hours  
**Covers:** SR-08

- [ ] Implement `mcp_server/server.py` using `mcp` Python SDK
- [ ] Register all 7 tools with name, description, and JSON Schema from schema files
- [ ] On tool call: validate input → route to correct tool handler → return result
- [ ] Handle errors gracefully (return MCP tool error, not crash)
- [ ] Initialize data source at startup (load mock data once)
- [ ] Verify: Server starts, lists tools, responds to tool calls via stdio

---

## Task 13: Kiro MCP Configuration & End-to-End Test
**Estimated:** 30 minutes  
**Covers:** AC-01 through AC-08

- [ ] Create `.kiro/settings/mcp.json` with cmdb-insight server config
- [ ] Test in Kiro: "Show me all CRM applications" → verify response (AC-01)
- [ ] Test in Kiro: "What contracts expire in the next 90 days?" → verify response (AC-02)
- [ ] Test in Kiro: "What is our exposure to Oracle?" → verify response (AC-03)
- [ ] Test in Kiro: "Find solutions similar to a customer portal" → verify response (AC-04)
- [ ] Test: Generic query against denied table → verify error (AC-05)
- [ ] Test: Invalid input to any tool → verify validation error (AC-06)
- [ ] Test: Query with limit > 100 → verify enforcement (AC-08)

---

## Task 14: Lambda Handlers
**Estimated:** 1 hour  
**Covers:** Lambda-readiness for AWS deployment

- [x] Create `mcp_server/lambda_handlers.py` — individual handler per tool + router handler
- [x] Parse API Gateway proxy events (body, requestContext, authorizer claims)
- [x] Extract caller identity and groups from JWT claims
- [x] Return proper API Gateway proxy responses (status codes, CORS headers)
- [x] Verify: All handlers return correct responses for valid/invalid inputs

---

## Task 15: Structured Audit Logging
**Estimated:** 30 minutes  
**Covers:** CloudTrail simulation, traceability

- [x] Create `mcp_server/shared/audit.py` — structured JSON audit logger
- [x] AuditContext context manager for automatic timing
- [x] Log: timestamp, tool, caller, groups, params (sanitized), status, execution_time_ms
- [x] Write to audit_log.jsonl (file-based, simulates CloudTrail)
- [x] Verify: Every tool call produces an audit record with correct caller identity

---

## Task 16: Mock Secrets Manager
**Estimated:** 30 minutes  
**Covers:** Credentials management pattern

- [x] Create `mcp_server/shared/secrets.py` — same interface as boto3 Secrets Manager
- [x] Store ServiceNow credentials (client_id, client_secret, instance_url)
- [x] Store Bedrock config (model_id, region)
- [x] Environment variable override support
- [x] Verify: get_secret() and get_servicenow_credentials() return expected values

---

## Task 17: Mock ServiceNow REST API
**Estimated:** 1 hour  
**Covers:** Proves HTTP-based data access

- [x] Create `mock_servicenow_api/server.py` — FastAPI mimicking ServiceNow Table API
- [x] GET /api/now/table/{table} with sysparm_query, sysparm_fields, sysparm_limit
- [x] ServiceNow encoded query parsing (^-separated, operators: =, !=, LIKE, IN, >, <)
- [x] Implement ServiceNowDataSource (httpx client calling the mock API)
- [x] Verify: All 7 tools work end-to-end over HTTP (Tool → httpx → Mock API → Response)

---

## Summary

| Task | Time Estimate | Dependencies |
|------|--------------|--------------|
| 1. Project Scaffolding | 30 min | None |
| 2. Mock Data | 1-2 hr | Task 1 |
| 3. Shared Utilities | 1-2 hr | Task 1 |
| 4. Data Source Abstraction | 1 hr | Tasks 2, 3 |
| 5. JSON Schemas | 1 hr | Task 1 |
| 6. search_applications | 45 min | Tasks 3, 4, 5 |
| 7. get_license_summary | 45 min | Tasks 3, 4, 5 |
| 8. search_contracts | 45 min | Tasks 3, 4, 5 |
| 9. get_vendor_exposure | 1 hr | Tasks 3, 4, 5 |
| 10. find_similar_solutions | 1 hr | Tasks 3, 4, 5 |
| 11. query_cmdb (generic) | 1 hr | Tasks 3, 4, 5 |
| 11b. search_technology_usage | 1 hr | Tasks 3, 4, 5 |
| 12. MCP Server | 1-2 hr | Tasks 6-11b |
| 13. E2E Test in Kiro | 30 min | Task 12 |
| 14. Lambda Handlers | 1 hr | Tasks 6-11b |
| 15. Audit Logging | 30 min | Task 14 |
| 16. Mock Secrets Manager | 30 min | Task 1 |
| 17. Mock ServiceNow API | 1 hr | Task 4 |
| **Total** | **~15-18 hours** | |

---

## Execution Notes

- Tasks 6-11 (individual tools) can be built in parallel once Tasks 3-5 are done
- Task 12 (MCP server) depends on all tools being ready
- Task 13 is the final validation — tests all acceptance criteria
- If any tool takes longer, it can be stubbed and completed later without blocking the MCP server
