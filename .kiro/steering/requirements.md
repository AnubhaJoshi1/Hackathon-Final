# Requirements — CMDB Insight Prototype

## Functional Requirements

### FR-1: Natural Language Query Interface
- **FR-1.1**: Users can ask questions about CMDB data in plain English
- **FR-1.2**: The system interprets intent and maps it to one or more tool invocations
- **FR-1.3**: The system returns structured, human-readable answers
- **FR-1.4**: Multi-turn conversation is supported (follow-up questions retain context)

### FR-2: Tool — Search Applications
- **FR-2.1**: Search `cmdb_ci_appl` by name (partial match), category, vendor, operational_status, business_criticality
- **FR-2.2**: Return list of matching applications with key fields (name, category, vendor, status, criticality)
- **FR-2.3**: Support pagination (limit/offset) for large result sets
- **FR-2.4**: Input validated against JSON Schema before execution

### FR-3: Tool — Get Application Details
- **FR-3.1**: Given a `sys_id`, return full application record from `cmdb_ci_appl`
- **FR-3.2**: Include linked data: associated licenses (from `alm_license`), contracts (from `ast_contract`), vendor info (from `core_company`)
- **FR-3.3**: Return related records as nested objects in the response

### FR-4: Tool — Search Contracts
- **FR-4.1**: Search `ast_contract` by vendor name, contract_type, state, date range (start_date, end_date)
- **FR-4.2**: Support "expiring soon" queries (contracts ending within N days)
- **FR-4.3**: Return list with key fields (contract_name, vendor, type, state, end_date, total_value)
- **FR-4.4**: Input validated against JSON Schema before execution

### FR-5: Tool — Get License Summary
- **FR-5.1**: Query `alm_license` filtered by vendor, product_name, compliance_status, or linked contract
- **FR-5.2**: Return license records with utilization info (total_allocations, used_allocations, compliance_status)
- **FR-5.3**: Support aggregate view: total licenses, total in use, total non-compliant count
- **FR-5.4**: Input validated against JSON Schema before execution

### FR-6: Tool — Get Vendor Exposure
- **FR-6.1**: Given a vendor name or sys_id, aggregate across all tables:
  - Count of applications from that vendor (`cmdb_ci_appl`)
  - Count and total value of contracts (`ast_contract`)
  - Count and compliance status of licenses (`alm_license`)
- **FR-6.2**: Return a single consolidated vendor exposure report
- **FR-6.3**: Support listing all vendors with their exposure summary (top-N by contract value)

### FR-7: MCP Server Interface
- **FR-7.1**: Expose all 7 tools as MCP tools via stdio transport
- **FR-7.2**: Each tool has a name, description, and JSON Schema input definition
- **FR-7.3**: MCP server invokes the corresponding Lambda (or local function in dev) and returns structured results
- **FR-7.4**: Errors are returned as MCP tool errors (not exceptions)

### FR-8: Chat Web UI
- **FR-8.1**: Login via Cognito Hosted UI (OAuth2 redirect flow)
- **FR-8.2**: Chat input with send button and enter-to-send
- **FR-8.3**: Conversation history displayed as a scrollable message list
- **FR-8.4**: Bot responses rendered with formatted text and data tables where appropriate
- **FR-8.5**: Loading indicator while waiting for response
- **FR-8.6**: Error states displayed inline (auth failure, server error, access denied)
- **FR-8.7**: Logout functionality that clears tokens

### FR-9: Authentication & Authorization
- **FR-9.1**: All API endpoints require a valid Cognito JWT
- **FR-9.2**: JWT `cognito:groups` claim determines which tables a user can query
- **FR-9.3**: Group-to-table mapping is configurable (not hardcoded)
- **FR-9.4**: Unauthorized table access returns a clear 403 error with explanation
- **FR-9.5**: Table deny-list is checked on every request, overrides all group permissions

### FR-10: Table Deny-List
- **FR-10.1**: Deny-list is a configurable JSON array of table names
- **FR-10.2**: Any query targeting a denied table returns an error (not empty results)
- **FR-10.3**: Deny-list is enforced regardless of user group membership
- **FR-10.4**: Deny-list can be updated without code deployment (environment variable or SSM parameter)

### FR-11: Mock Data (Prototype Phase)
- **FR-11.1**: Mock data covers all 4 tables: `cmdb_ci_appl`, `alm_license`, `ast_contract`, `core_company`
- **FR-11.2**: Mock data contains at least 10 records per table with realistic field values
- **FR-11.3**: Records have cross-references (e.g., contracts reference vendors, licenses reference contracts)
- **FR-11.4**: Mock data structure mirrors ServiceNow Table API response format
- **FR-11.5**: Data source is switchable via `DATA_SOURCE` environment variable (`mock` vs `live`)

---

## Non-Functional Requirements

### NFR-1: Performance
- **NFR-1.1**: Tool Lambda cold start < 3 seconds
- **NFR-1.2**: Tool Lambda warm execution < 500ms (mock data)
- **NFR-1.3**: Chat end-to-end response (including Bedrock) < 10 seconds
- **NFR-1.4**: Web UI initial load < 3 seconds

### NFR-2: Security
- **NFR-2.1**: No anonymous access to any endpoint or tool
- **NFR-2.2**: All data transmission over HTTPS (TLS 1.2+)
- **NFR-2.3**: ServiceNow credentials never exposed in logs, responses, or client-side code
- **NFR-2.4**: Input sanitization — no SQL injection, no arbitrary query pass-through
- **NFR-2.5**: Least privilege IAM roles for all Lambdas
- **NFR-2.6**: CORS restricted to the hosted UI domain

### NFR-3: Reliability
- **NFR-3.1**: Graceful error handling — no unhandled exceptions returned to users
- **NFR-3.2**: Bedrock timeout handling — return friendly error if LLM response exceeds threshold
- **NFR-3.3**: Lambda retries disabled for synchronous invocations (no duplicate queries)

### NFR-4: Maintainability
- **NFR-4.1**: Adding a new tool requires only: new Lambda code + schema + Terraform resource
- **NFR-4.2**: Adding a new CMDB table requires only: new mock data file + update to tool logic
- **NFR-4.3**: Shared utilities are reusable across all tools without modification
- **NFR-4.4**: All configuration externalized (env vars, SSM, Terraform variables)

### NFR-5: Observability
- **NFR-5.1**: All Lambda invocations logged to CloudWatch with request ID, tool name, user group, execution time
- **NFR-5.2**: Errors logged with full context (input params, error message, stack trace)
- **NFR-5.3**: No sensitive data (credentials, PII) in logs

### NFR-6: Deployability
- **NFR-6.1**: Single `terraform apply` deploys the full backend stack
- **NFR-6.2**: Web UI deployable via `npm run build` + S3 sync
- **NFR-6.3**: Environment-specific configs via Terraform variables (dev, staging, prod)

---

## Acceptance Criteria (Prototype Demo)

The prototype is considered complete when:

1. An architect can type "Show me all CRM applications" in the Chat Web UI and get a list of matching apps from mock data
2. An architect can ask "What contracts expire in the next 90 days?" and get relevant results
3. An architect can ask "What is our exposure to Oracle?" and get an aggregated vendor report
4. The same queries work via MCP tools in Kiro
5. A user in the `cmdb-viewers` group cannot query `alm_license` (gets 403)
6. A query for a denied table returns a clear error message
7. Login/logout flow works end-to-end in the Web UI
8. All tools validate input and reject malformed requests with helpful errors
