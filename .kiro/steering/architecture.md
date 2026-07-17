# Architecture — CMDB Insight

## System Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              USER LAYER                                      │
├────────────────────────────┬────────────────────────────────────────────────┤
│   Kiro IDE (MCP Client)    │         Chat Web UI (React)                    │
│   Architect asks NL query  │         Architect asks NL query in browser     │
└────────────┬───────────────┴──────────────────────┬─────────────────────────┘
             │ MCP Protocol (stdio)                  │ HTTPS (REST)
             ▼                                       ▼
┌────────────────────────────┐    ┌──────────────────────────────────────────┐
│   MCP Server               │    │   API Gateway (REST)                      │
│   (local process, wraps    │    │   - /chat endpoint                        │
│    Lambda invocations)     │    │   - Cognito Authorizer (JWT validation)   │
└────────────┬───────────────┘    └──────────────────────┬───────────────────┘
             │                                           │
             │  Invoke Lambda (boto3)                    │  Lambda Proxy Integration
             ▼                                           ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         ORCHESTRATION LAYER                                  │
│                                                                              │
│   Chat Orchestrator Lambda                                                   │
│   - Receives NL query + user context (JWT claims)                           │
│   - Calls Bedrock (Claude) with tool definitions                            │
│   - Bedrock selects tool + parameters                                        │
│   - Orchestrator invokes the selected Tool Lambda                           │
│   - Returns structured response to caller                                    │
└──────────────────────────────────┬──────────────────────────────────────────┘
                                   │
                                   │ Invoke Tool Lambda
                                   ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           TOOL LAYER (Lambdas)                               │
│                                                                              │
│  ┌─────────────────┐ ┌──────────────────────┐ ┌─────────────────────────┐  │
│  │ search_          │ │ get_application_     │ │ search_contracts        │  │
│  │ applications     │ │ details              │ │                         │  │
│  └─────────────────┘ └──────────────────────┘ └─────────────────────────┘  │
│  ┌─────────────────┐ ┌──────────────────────┐                              │
│  │ get_license_    │ │ get_vendor_exposure  │                              │
│  │ summary         │ │                      │                              │
│  └─────────────────┘ └──────────────────────┘                              │
│                                                                              │
│  Each tool:                                                                  │
│  1. Validates input against JSON Schema                                      │
│  2. Checks table deny-list                                                   │
│  3. Checks user group permissions (from JWT claims passed by orchestrator)  │
│  4. Queries data source (mock JSON or ServiceNow API)                       │
│  5. Returns structured JSON response                                         │
└──────────────────────────────────┬──────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                          DATA LAYER                                           │
│                                                                              │
│  PROTOTYPE:                          FUTURE (LIVE):                          │
│  ┌─────────────────────────┐        ┌────────────────────────────────────┐  │
│  │ Mock JSON files          │        │ ServiceNow Table API (REST)        │  │
│  │ lambdas/mock_data/       │        │ GET /api/now/table/{table}         │  │
│  │ - cmdb_ci_appl.json     │        │ OAuth 2.0 client credentials       │  │
│  │ - alm_license.json      │        │ Creds from Secrets Manager         │  │
│  │ - ast_contract.json     │        │                                    │  │
│  │ - core_company.json     │        │                                    │  │
│  │ - cmdb_ci_service.json  │        │                                    │  │
│  │ - cmdb_software_product_model.json                                    │  │
│  │ - cmdb_sam_sw_install.json                                            │  │
│  └─────────────────────────┘        └────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Component Responsibilities

### MCP Server (`mcp-server/`)
- Implements the Model Context Protocol (stdio transport)
- Exposes each tool as an MCP tool with name, description, and JSON Schema input
- On tool call: invokes the corresponding Tool Lambda via boto3
- Passes user identity/context to the Lambda
- Returns Lambda response as MCP tool result
- Runs as a local process alongside Kiro

### Chat Orchestrator Lambda
- Single Lambda that handles the `/chat` API Gateway endpoint
- Receives: `{ "message": "...", "conversation_history": [...] }`
- Extracts user identity from Cognito JWT (passed via API Gateway authorizer)
- Calls Amazon Bedrock with:
  - System prompt (you are a CMDB assistant, read-only, etc.)
  - Tool definitions (from tool schemas)
  - User message + conversation history
- Bedrock responds with tool_use → orchestrator invokes the Tool Lambda
- Bedrock responds with text → orchestrator returns it directly
- Supports multi-turn: Bedrock may call multiple tools in sequence
- Returns final answer to the Web UI

### Tool Lambdas (`lambdas/tools/`)
- Each is a standalone Lambda with a single responsibility
- Shared pattern: validate → authorize → query → respond
- Does NOT call Bedrock — pure data retrieval logic
- Uses shared utilities from `lambdas/shared/`

### Shared Utilities (`lambdas/shared/`)
| Module | Purpose |
|--------|---------|
| `auth.py` | Extract and validate user claims, check group permissions |
| `validation.py` | Validate tool input against JSON Schema |
| `data_source.py` | Abstraction layer — routes to mock data or ServiceNow client based on config |
| `servicenow_client.py` | ServiceNow REST API client (GET only, OAuth via httpx) |
| `deny_list.py` | Load and check table deny-list |
| `response.py` | Standard response formatting |
| `audit.py` | Structured audit logging — every invocation logged with caller, tool, params, timing |
| `secrets.py` | Secrets Manager client (mock for prototype, boto3 for production) |

### Lambda Handlers (`lambda_handlers.py`)
- One handler per tool (API Gateway proxy event → tool result → API Gateway response)
- Router handler for single-Lambda deployment (routes by tool name in body)
- Extracts JWT claims (caller identity, groups) from `requestContext.authorizer`
- Wraps tool calls with `AuditContext` for structured logging
- Returns proper HTTP status codes (200, 400, 403, 404, 500)

### Mock ServiceNow API (`mock_servicenow_api/`)
- FastAPI server mimicking ServiceNow REST Table API
- `GET /api/now/table/{table}` with `sysparm_query`, `sysparm_fields`, `sysparm_limit`
- ServiceNow-style encoded query parsing (^-separated conditions)
- Bearer token auth header accepted
- Runs on localhost:8001 for development and hackathon demos

### Web UI (`web-ui/`)
- React SPA hosted on S3 + CloudFront
- Cognito Hosted UI for login (redirects back with tokens)
- Chat interface: message input, conversation history, structured response display
- Calls API Gateway `/chat` endpoint with Bearer token
- Displays responses as formatted text/tables

## Data Flow — End to End

### Flow 1: MCP Tool Call (from Kiro)
```
1. Architect asks: "What Oracle contracts expire this quarter?"
2. Kiro's LLM selects MCP tool: search_contracts
3. MCP Server receives tool call with params: { vendor: "Oracle", expiry_range: "this_quarter" }
4. MCP Server invokes search_contracts Lambda (boto3 invoke)
5. Lambda validates input → checks deny-list → queries mock data → returns results
6. MCP Server returns structured JSON to Kiro
7. Kiro's LLM formats response for the architect
```

### Flow 2: Chat Web UI
```
1. Architect types: "What Oracle contracts expire this quarter?"
2. Web UI sends POST /chat with message + JWT Bearer token
3. API Gateway validates JWT via Cognito Authorizer
4. Chat Orchestrator Lambda receives request
5. Orchestrator calls Bedrock with tool definitions + user message
6. Bedrock responds: tool_use(search_contracts, { vendor: "Oracle", expiry_range: "this_quarter" })
7. Orchestrator invokes search_contracts Lambda with params + user claims
8. Tool Lambda returns results
9. Orchestrator sends tool result back to Bedrock
10. Bedrock generates natural-language summary
11. Orchestrator returns response to Web UI
12. Web UI renders the answer
```

## CMDB Tables — Schema Reference

### `cmdb_ci_appl` (Business Applications)
| Field | Type | Description |
|-------|------|-------------|
| sys_id | string | Unique identifier |
| name | string | Application name |
| short_description | string | Brief description |
| category | string | Application category (e.g., CRM, ERP, Security) |
| subcategory | string | More specific classification |
| vendor | reference → core_company | Vendor/manufacturer |
| version | string | Current version |
| operational_status | choice | Operational, Retired, Pipeline |
| used_for | string | Business function |
| owned_by | reference | Application owner |
| support_group | reference | Support team |
| business_criticality | choice | Critical, High, Medium, Low |
| install_count | integer | Number of installations |

### `alm_license` (Licenses)
| Field | Type | Description |
|-------|------|-------------|
| sys_id | string | Unique identifier |
| product_name | string | Licensed product |
| license_type | choice | Enterprise, Per-seat, Concurrent, Site |
| total_allocations | integer | Total licenses purchased |
| used_allocations | integer | Licenses in use |
| compliance_status | choice | Compliant, Non-compliant, Over-allocated |
| start_date | date | License start |
| end_date | date | License expiry |
| cost | currency | License cost |
| vendor | reference → core_company | License vendor |
| contract | reference → ast_contract | Linked contract |

### `ast_contract` (Contracts)
| Field | Type | Description |
|-------|------|-------------|
| sys_id | string | Unique identifier |
| contract_name | string | Contract title |
| vendor | reference → core_company | Contracting vendor |
| contract_type | choice | Service, License, Maintenance, Subscription |
| state | choice | Active, Expired, Pending, Cancelled |
| start_date | date | Contract start |
| end_date | date | Contract end |
| total_value | currency | Total contract value |
| annual_value | currency | Annual cost |
| renewal_type | choice | Auto-renew, Manual, Non-renewable |
| owner | reference | Contract owner |
| description | string | Contract details |

### `core_company` (Vendors/Companies)
| Field | Type | Description |
|-------|------|-------------|
| sys_id | string | Unique identifier |
| name | string | Company name |
| vendor | boolean | Is this a vendor? |
| industry | string | Industry sector |
| city | string | Headquarters city |
| country | string | Headquarters country |
| website | string | Company URL |
| contact | reference | Primary contact |
| notes | string | Additional info |

### `cmdb_ci_service` (Business Services)
| Field | Type | Description |
|-------|------|-------------|
| sys_id | string | Unique identifier |
| name | string | Service name |
| short_description | string | Brief description |
| operational_status | choice | Operational, Retired, Pipeline |
| owned_by | reference | Service owner |
| support_group | reference | Support team |
| business_criticality | choice | Critical, High, Medium, Low |
| used_for | string | Business function |
| applications | array | Linked application sys_ids |

### `cmdb_software_product_model` (Technology Products)
| Field | Type | Description |
|-------|------|-------------|
| sys_id | string | Unique identifier |
| name | string | Product name |
| version | string | Product version |
| vendor | reference → core_company | Product vendor |
| category | string | Technology category (Database, Runtime, OS, etc.) |
| technology_type | string | Specific type (RDBMS, Language Runtime, etc.) |
| edition | string | Product edition |
| is_current | boolean | Whether this is a current/supported version |
| install_count | integer | Number of installations |
| end_of_support | date | End of vendor support date |

### `cmdb_sam_sw_install` (Software Installations)
| Field | Type | Description |
|-------|------|-------------|
| sys_id | string | Unique identifier |
| software_product | reference → cmdb_software_product_model | Installed product |
| installed_on | string | Server/host identifier |
| version | string | Installed version |
| install_date | date | When installed |
| status | choice | Active, Inactive, Removed |
| environment | string | Production, Development, Staging, etc. |

## Access Control Model

```
┌─────────────────────────────────────────────────┐
│  Cognito User Pool                               │
│                                                  │
│  Groups:                                         │
│  ├── cmdb-admins    → All tables, all tools     │
│  ├── cmdb-architects → All tables, all tools    │
│  ├── cmdb-viewers   → Limited tables, read tools│
│  └── cmdb-restricted → Specific tables only     │
└─────────────────────────────────────────────────┘

Group → Allowed Tables mapping (configurable):
{
  "cmdb-admins": ["*"],
  "cmdb-architects": ["*"],
  "cmdb-viewers": ["cmdb_ci_appl", "core_company"],
  "cmdb-restricted": ["cmdb_ci_appl"]
}
```

Authorization check order in each Tool Lambda:
1. Extract `cognito:groups` from JWT claims (passed by orchestrator)
2. Determine which tables the tool needs to query
3. Check if ANY of the user's groups grant access to ALL required tables
4. Check table deny-list (overrides all group permissions)
5. Proceed or return 403

## Table Deny-List

Stored as environment variable `TABLE_DENY_LIST` (JSON array):
```json
["cmdb_ci_server", "sys_user", "sys_user_group", "cmdb_ci_ip_address"]
```

- Deny-list takes absolute precedence over group permissions
- If a tool attempts to query a denied table, it returns:
  ```json
  { "error": "access_denied", "message": "Table 'sys_user' is not available for queries." }
  ```
- Deny-list is configurable via Terraform variables (not hardcoded)

## Environment Configuration

| Variable | Purpose | Example |
|----------|---------|---------|
| `DATA_SOURCE` | Switch between mock and live | `mock` or `live` |
| `TABLE_DENY_LIST` | JSON array of blocked tables | `["sys_user","cmdb_ci_server"]` |
| `SERVICENOW_INSTANCE` | ServiceNow instance URL (future) | `https://company.service-now.com` |
| `SECRETS_ARN` | ARN of Secrets Manager secret for ServiceNow creds | `arn:aws:secretsmanager:...` |
| `BEDROCK_MODEL_ID` | Bedrock model for orchestrator | `anthropic.claude-3-sonnet-20240229-v1:0` |
| `COGNITO_USER_POOL_ID` | Cognito pool for token validation | `us-east-1_xxxxxxx` |
| `GROUP_TABLE_MAPPING` | JSON mapping of groups to allowed tables | `{"cmdb-admins":["*"]}` |
