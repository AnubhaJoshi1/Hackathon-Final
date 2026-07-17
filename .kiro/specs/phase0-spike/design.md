# Design — Phase 0: Architectural Spike

## Overview

A locally-runnable MCP server that exposes 7 CMDB query tools, backed by mock JSON data. No AWS deployment, no auth enforcement, no live ServiceNow — just proof that NL → tool selection → structured response works end-to-end in Kiro.

---

## Component Architecture (Spike)

```
┌─────────────────────────────────────┐
│         Kiro IDE (MCP Client)       │
│   Architect types NL question       │
│   Kiro's LLM selects tool + params  │
└──────────────────┬──────────────────┘
                   │ stdio (JSON-RPC)
                   ▼
┌─────────────────────────────────────┐
│         MCP Server (Python)         │
│   - Registers 7 tools              │
│   - Receives tool calls             │
│   - Routes to tool handler          │
│   - Returns JSON results            │
└──────────────────┬──────────────────┘
                   │ direct function call
                   ▼
┌─────────────────────────────────────┐
│         Tool Handlers               │
│   - validate input (JSON Schema)    │
│   - check deny-list                 │
│   - query mock data                 │
│   - format + return response        │
└──────────────────┬──────────────────┘
                   │
                   ▼
┌─────────────────────────────────────┐
│         Mock Data Store             │
│   JSON files loaded into memory     │
│   at server startup                 │
└─────────────────────────────────────┘
```

---

## Key Design Decisions

### D-01: MCP Server Framework
- Use the official `mcp` Python SDK (`mcp[cli]` package)
- stdio transport (Kiro connects via stdin/stdout)
- Each tool registered with name, description, and JSON Schema input
- Single process — no need for Lambda invocation in spike

### D-02: Tool Handlers as Plain Functions
- Each tool is a Python function in its own module
- Same function signature: `def handle(params: dict, context: dict) -> dict`
- `params` = validated input from JSON Schema
- `context` = user claims placeholder (empty dict for spike, populated later for auth)
- Returns a dict that the MCP server serializes to JSON
- This maps directly to Lambda handlers later — one function = one future Lambda

### D-03: Mock Data as In-Memory JSON
- JSON files loaded once at server startup into a shared data store
- Each file represents one ServiceNow table
- Structure: `{ "result": [ { record }, { record }, ... ] }` (mirrors Table API response)
- Tools query this in-memory store using Python list filtering
- No database, no file I/O per request

### D-04: Data Source Abstraction
- A `DataSource` interface with two implementations:
  - `MockDataSource` — reads from in-memory JSON (spike)
  - `ServiceNowDataSource` — calls ServiceNow REST API (future)
- Tools call `data_source.query(table, filters, fields, limit)` — don't know which backend
- Switched via `DATA_SOURCE` environment variable

### D-05: Input Validation via JSON Schema
- Each tool has a `schema.json` file defining its input parameters
- Validation happens before the handler runs
- Use `jsonschema` library for validation
- Invalid input → return structured error (not exception)

### D-06: Table Deny-List
- Loaded from `config/deny_list.json` (or environment variable)
- Checked in the Generic CMDB Query tool and in the data source layer
- If denied: return `{ "error": "access_denied", "message": "Table X is not available for queries" }`

### D-07: Similar Solutions Finder — Simple Approach
- For spike: keyword/text matching against app `name`, `short_description`, `category` fields
- No embeddings or vector search for prototype
- Rank by number of keyword matches
- Future: could use Bedrock embeddings for semantic similarity

### D-08: Lambda Handlers
- Each tool has a Lambda-ready handler that parses API Gateway proxy events
- Router handler allows single-Lambda deployment (routes by `tool` field in body)
- JWT claims extracted from `requestContext.authorizer.claims` (caller identity + groups)
- Returns API Gateway proxy response format (statusCode, headers, body)

### D-09: Structured Audit Logging
- Every tool invocation logged as JSON (simulates CloudTrail)
- Fields: timestamp, tool_name, caller_identity, caller_groups, parameters (sanitized), result_status, execution_time_ms
- `AuditContext` context manager wraps tool calls for automatic timing and logging
- Sensitive parameters (tokens, secrets) redacted before logging
- Written to `audit_log.jsonl` (file-based for prototype, CloudWatch/CloudTrail in production)

### D-10: Secrets Manager (Mocked)
- Same interface as production: `get_secret(name) → dict`
- Stores ServiceNow OAuth credentials (client_id, client_secret, instance_url)
- Reads from environment variables with fallback to mock store
- Production swap: uncomment boto3 Secrets Manager implementation (4 lines)

### D-11: Mock ServiceNow API
- FastAPI server at localhost:8001 mimicking ServiceNow REST Table API
- Same endpoint pattern: `GET /api/now/table/{table_name}`
- Supports ServiceNow encoded query syntax (`field=value^field2LIKEvalue2`)
- Proves tools can call an HTTP API (not just read files)
- `ServiceNowDataSource` uses httpx to call this endpoint

---

## Project Structure

```
cmdb-insight/
├── .kiro/
│   ├── steering/                    # Guardrail files (product, tech, architecture, requirements)
│   └── specs/
│       ├── phase0-spike/            # MCP tools spec
│       └── chat-agent/             # Chat Agent spec
├── docs/
│   ├── REQUIREMENTS_SERVICENOW_ARCHITECTS.md
│   └── REQUIREMENTS-CHAT-AGENT.md
├── mcp_server/
│   ├── __init__.py
│   ├── server.py                    # MCP server entry point (7 tools registered)
│   ├── lambda_handlers.py           # AWS Lambda handlers (7 individual + router)
│   ├── config/
│   │   └── deny_list.json           # Table deny-list
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── search_applications.py   # SR-02
│   │   ├── get_license_summary.py   # SR-03
│   │   ├── search_contracts.py      # SR-04
│   │   ├── get_vendor_exposure.py   # SR-05
│   │   ├── find_similar_solutions.py # SR-06
│   │   ├── query_cmdb.py           # SR-07 (generic)
│   │   └── search_technology_usage.py # FR-04
│   ├── schemas/                     # JSON Schema per tool (7 files)
│   ├── data/
│   │   ├── __init__.py
│   │   ├── data_source.py           # Abstract interface + factory
│   │   ├── mock_data_source.py      # Mock implementation (in-memory JSON)
│   │   └── servicenow_data_source.py # Live HTTP client (httpx, implemented)
│   ├── mock_data/                   # 7 tables (124 records total)
│   │   ├── cmdb_ci_appl.json
│   │   ├── alm_license.json
│   │   ├── ast_contract.json
│   │   ├── core_company.json
│   │   ├── cmdb_ci_service.json
│   │   ├── cmdb_software_product_model.json
│   │   └── cmdb_sam_sw_install.json
│   └── shared/
│       ├── __init__.py
│       ├── validation.py            # JSON Schema validation
│       ├── deny_list.py             # Deny-list checking
│       ├── response.py             # Standard response formatting
│       ├── audit.py                # Structured audit logging (CloudTrail simulation)
│       └── secrets.py              # Mock Secrets Manager client
├── mock_servicenow_api/
│   └── server.py                    # FastAPI mimicking ServiceNow REST Table API (port 8001)
├── chat-agent/
│   └── orchestrator/                # LangGraph ReAct agent + FastAPI + chat UI
├── web-ui/                          # React + TypeScript app (needs Node.js)
├── tests/                           # 88 automated tests
├── pyproject.toml
└── README.md
```

---

## Tool Specifications

### Tool 1: `search_applications`
| Attribute | Value |
|-----------|-------|
| Description | Search CMDB for business applications by name, category, vendor, or status |
| Table | `cmdb_ci_appl` |
| Input params | `name` (optional, partial match), `category` (optional), `vendor` (optional), `operational_status` (optional), `limit` (optional, default 20, max 100) |
| Output | List of matching application records with key fields |

### Tool 2: `get_license_summary`
| Attribute | Value |
|-----------|-------|
| Description | Query license positions showing entitlements, usage, and compliance status |
| Table | `alm_license` |
| Input params | `vendor` (optional), `product_name` (optional), `compliance_status` (optional), `include_aggregate` (optional, boolean) |
| Output | List of license records + optional aggregate summary |

### Tool 3: `search_contracts`
| Attribute | Value |
|-----------|-------|
| Description | Search contracts by vendor, type, state, or expiry date range |
| Table | `ast_contract` |
| Input params | `vendor` (optional), `contract_type` (optional), `state` (optional), `expiring_within_days` (optional, integer), `limit` (optional, default 20, max 100) |
| Output | List of matching contract records |

### Tool 4: `get_vendor_exposure`
| Attribute | Value |
|-----------|-------|
| Description | Get consolidated vendor exposure report — applications, contracts, licenses, total spend |
| Tables | `core_company`, `cmdb_ci_appl`, `ast_contract`, `alm_license` |
| Input params | `vendor_name` (optional — if omitted, returns top-N vendors), `top_n` (optional, default 10) |
| Output | Single vendor report or ranked list of vendors with exposure metrics |

### Tool 5: `find_similar_solutions`
| Attribute | Value |
|-----------|-------|
| Description | Find existing applications that provide similar capabilities to a described need |
| Table | `cmdb_ci_appl` |
| Input params | `capability_description` (required, free text), `limit` (optional, default 5, max 20) |
| Output | Ranked list of matching applications with relevance explanation |

### Tool 6: `query_cmdb`
| Attribute | Value |
|-----------|-------|
| Description | Generic CMDB table query with filters — respects deny-list and row limits |
| Table | Any allowed table |
| Input params | `table` (required), `filters` (optional, array of {field, operator, value}), `fields` (optional, array of field names to return), `limit` (optional, default 20, max 100) |
| Output | List of matching records from specified table |

### Tool 7: `search_technology_usage`
| Attribute | Value |
|-----------|-------|
| Description | Search technology products in use — versions, install counts, vendors, and end-of-support dates |
| Tables | `cmdb_software_product_model`, `cmdb_sam_sw_install` |
| Input params | `product_name` (optional, partial match), `category` (optional), `technology_type` (optional), `vendor` (optional), `include_obsolete` (optional, boolean, default true), `limit` (optional, default 20, max 100) |
| Output | List of technology products with version, vendor, support status, installation details by environment |

---

## Data Source Interface

```python
class DataSource(ABC):
    @abstractmethod
    def query(
        self,
        table: str,
        filters: list[dict] | None = None,
        fields: list[str] | None = None,
        limit: int = 20
    ) -> dict:
        """
        Query a CMDB table.
        
        Args:
            table: ServiceNow table name
            filters: List of {"field": str, "operator": str, "value": str}
            fields: List of field names to return (None = all)
            limit: Max records to return (enforced max 100)
            
        Returns:
            {"result": [...records...], "count": int}
        """
        ...
```

Operators supported: `=`, `!=`, `LIKE`, `>`, `<`, `>=`, `<=`, `IN`

---

## Error Response Format

All tools return errors in a consistent structure:

```json
{
  "error": "error_code",
  "message": "Human-readable explanation",
  "details": { }
}
```

Error codes:
| Code | When |
|------|------|
| `validation_error` | Input doesn't match JSON Schema |
| `access_denied` | Table is on deny-list |
| `not_found` | No records match the query |
| `row_limit_exceeded` | Query would return > 100 rows (returns first 100 + warning) |

---

## Dependencies (Python)

```
mcp[cli] >= 1.0
jsonschema >= 4.0
pydantic >= 2.0
httpx >= 0.27 (installed but unused in spike — for future ServiceNow calls)
```

---

## MCP Server Configuration (for Kiro)

Users add this to their MCP config (`.kiro/settings/mcp.json`):

```json
{
  "mcpServers": {
    "cmdb-insight": {
      "command": "python",
      "args": ["-m", "mcp_server.server"],
      "cwd": "<path-to-project>",
      "env": {
        "DATA_SOURCE": "mock"
      }
    }
  }
}
```

---

## Future Migration Path (Spike → Phase 1)

| Spike | Phase 1 |
|-------|---------|
| Local MCP server (stdio) | AgentCore Gateway (remote, HTTPS) |
| No auth | CUSTOM_JWT + IAM dual auth |
| Mock data | Live ServiceNow API |
| All-in-one process | Separate Lambda per tool |
| Local config | Terraform-managed infrastructure |
| No VPC | Lambda in VPC + Secrets Manager VPC endpoint |

The key abstractions (DataSource, tool handlers, schemas) carry forward unchanged.
