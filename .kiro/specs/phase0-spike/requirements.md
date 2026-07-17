# Requirements — Phase 0: Architectural Spike

**Scope:** Prove end-to-end natural-language CMDB query flow with mock data in 3-4 days.  
**North-star reference:** #[[file:docs/REQUIREMENTS_SERVICENOW_ARCHITECTS.md]]

---

## Goal

Demonstrate that an architect can ask a natural-language question in Kiro, have the LLM select the right tool, invoke it against mock CMDB data, and receive a useful structured answer — all without writing ServiceNow queries or installing anything beyond Kiro.

---

## Functional Requirements (Spike Scope)

### SR-01: Mock Data Layer
- Mock data for tables: `cmdb_ci_appl`, `alm_license`, `ast_contract`, `core_company`
- At least 10 records per table with realistic values
- Cross-references between tables (contracts → vendors, licenses → contracts, apps → vendors)
- Structure mirrors ServiceNow Table API JSON response format
- Switchable via `DATA_SOURCE=mock` environment variable

### SR-02: Tool — Solution Landscape Query
- Search applications by name (partial match), category, vendor, operational_status
- Return: name, category, vendor, status, business_criticality, short_description
- Maps to production FR-01

### SR-03: Tool — License Position Query
- Search licenses by vendor, product_name, compliance_status
- Return: product_name, license_type, total_allocations, used_allocations, compliance_status
- Support aggregate: total count, in-use count, non-compliant count
- Maps to production FR-02

### SR-04: Tool — Contract Query
- Search contracts by vendor, contract_type, state, end_date range
- Support "expiring within N days" filter
- Return: contract_name, vendor, type, state, end_date, total_value
- Maps to production FR-03

### SR-05: Tool — Vendor Exposure Query
- Given vendor name, aggregate: app count, contract count + total value, license count + compliance
- Return single consolidated report
- Support "list all vendors" with top-N by contract value
- Maps to production FR-05

### SR-06: Tool — Similar Solutions Finder
- Given a capability description (free text), find applications with matching category/description
- Return ranked list of potential matches
- Maps to production FR-06

### SR-07: Tool — Generic CMDB Query
- Accept: table name, filters (field/operator/value), fields to return, limit
- Enforce table deny-list (return error for denied tables)
- Enforce row limit (max 100)
- Maps to production FR-07

### SR-08: MCP Server (Local, stdio)
- Expose all 7 tools via MCP protocol (stdio transport)
- Each tool has: name, description, JSON Schema input definition
- Runs locally alongside Kiro — no gateway needed for spike
- Errors returned as MCP tool errors
- Maps to production FR-08 (simplified — no remote gateway)

### SR-09: Table Deny-List
- Configurable JSON list of tables that cannot be queried
- Enforced in Generic CMDB Query tool and any tool that accepts table names
- Returns clear error message (not empty results)
- Maps to production FR-07 guardrails + NFR-12

### SR-10: Input Validation
- All tools validate input against JSON Schema before execution
- Invalid input returns descriptive error with expected format
- Maps to production NFR-12

---

## Non-Functional Requirements (Spike Scope)

### SNR-01: No Auth Required (Spike Only)
- Auth is **skipped** for the spike — all tools are open
- Architecture retains hooks for adding auth later (user_claims parameter accepted but not enforced)

### SNR-02: Local Execution
- Everything runs locally — no AWS deployment required for spike
- Lambdas are invokable as plain Python functions locally
- MCP server runs as a local process (stdio)

### SNR-03: Python 3.12+
- All tool code in Python 3.12+
- Type hints, docstrings on public functions
- `httpx` for HTTP client (future ServiceNow calls — not needed for mock)

### SNR-04: Row Limit
- All queries enforce max 100 records returned

### SNR-05: Prototype Speed
- End-to-end query response (mock data) < 2 seconds locally

---

## Out of Scope (Spike)

- AWS deployment (Lambda, API Gateway, Cognito, VPC)
- Authentication / authorization enforcement
- Live ServiceNow connection
- AgentCore Gateway
- IAM-based machine auth
- CloudTrail / audit logging
- Web UI (Chat Agent — separate spec later)
- CI/CD pipeline

---

## Acceptance Criteria (Spike Demo)

| # | Criterion |
|---|-----------|
| AC-01 | Architect asks "Show me all CRM applications" in Kiro → gets list from mock data |
| AC-02 | Architect asks "What contracts expire in the next 90 days?" → gets filtered results |
| AC-03 | Architect asks "What is our exposure to Oracle?" → gets aggregated vendor report |
| AC-04 | Architect asks "Find solutions similar to a customer portal" → gets ranked matches |
| AC-05 | Generic query against a denied table returns clear error |
| AC-06 | Invalid tool input returns descriptive validation error |
| AC-07 | All 7 tools callable via MCP from Kiro |
| AC-08 | Row limit (100) enforced on all queries |
