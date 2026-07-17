# MCP Tool Architecture — How It Works

---

## What is MCP?

**Model Context Protocol** — an open standard that lets AI assistants (like Kiro) call external tools. Think of it like a USB port for AI: any AI client that speaks MCP can plug into any MCP server and use its tools, without custom integration per tool.

---

## The Flow (Step by Step)

```
┌─────────────────────────────────────────────────────────────────────┐
│  YOU (in Kiro)                                                       │
│  "What is our exposure to Oracle?"                                   │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               │ 1. Kiro's built-in LLM reads your question
                               │    and decides which MCP tool to call
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│  KIRO (MCP Client)                                                   │
│                                                                      │
│  Thinks: "This is a vendor exposure question.                        │
│           I should call get_vendor_exposure_tool                      │
│           with vendor_name='Oracle'"                                 │
│                                                                      │
│  Sends tool call via stdin/stdout (JSON-RPC)                         │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               │ 2. JSON message over stdio pipe:
                               │    { "tool": "get_vendor_exposure_tool",
                               │      "params": {"vendor_name": "Oracle"} }
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│  MCP SERVER (Python process running locally)                         │
│  File: mcp_server/server.py                                          │
│                                                                      │
│  - Started by Kiro automatically when you open the workspace         │
│  - Registers 6 tools (name + description + input schema)             │
│  - Receives the tool call                                            │
│  - Routes to the correct tool handler                                │
│  - Returns the result                                                │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               │ 3. Calls the tool handler function
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│  TOOL HANDLER (Python function)                                      │
│  File: mcp_server/tools/get_vendor_exposure.py                       │
│                                                                      │
│  handle(params, context):                                            │
│    1. Validate input against JSON Schema                             │
│    2. Check deny-list (is this table allowed?)                       │
│    3. Query the data source                                          │
│    4. Aggregate results across tables                                │
│    5. Return structured JSON response                                │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               │ 4. Queries mock data (or live ServiceNow in future)
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│  DATA SOURCE                                                         │
│  File: mcp_server/data/mock_data_source.py                           │
│                                                                      │
│  Prototype: JSON files loaded in memory                              │
│  Production: ServiceNow REST API (GET only, OAuth)                   │
│                                                                      │
│  Files: mcp_server/mock_data/                                        │
│    - core_company.json     (12 vendors)                              │
│    - cmdb_ci_appl.json     (15 applications)                         │
│    - ast_contract.json     (14 contracts)                            │
│    - alm_license.json      (14 licenses)                             │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               │ 5. Returns filtered data
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│  RESPONSE flows back up the chain:                                   │
│                                                                      │
│  Data Source → Tool Handler → MCP Server → Kiro → Formatted answer  │
│                                                                      │
│  "Oracle has 2 apps, 2 contracts worth £2.76M, 2 licenses..."       │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Where Everything Lives on Disk

```
mcp_server/
├── server.py                 ← MCP server entry point (registers tools, handles protocol)
│
├── tools/                    ← THE 6 TOOLS (one file each)
│   ├── search_applications.py     Tool 1: Find apps by name/category/vendor
│   ├── get_license_summary.py     Tool 2: License compliance & utilisation
│   ├── search_contracts.py        Tool 3: Contracts by vendor/expiry/type
│   ├── get_vendor_exposure.py     Tool 4: Aggregated vendor report
│   ├── find_similar_solutions.py  Tool 5: Find duplicate capabilities
│   └── query_cmdb.py             Tool 6: Generic table query
│
├── schemas/                  ← INPUT SCHEMAS (what each tool accepts)
│   ├── search_applications.json
│   ├── get_license_summary.json
│   ├── search_contracts.json
│   ├── get_vendor_exposure.json
│   ├── find_similar_solutions.json
│   └── query_cmdb.json
│
├── data/                     ← DATA ACCESS LAYER
│   ├── data_source.py             Abstract interface + factory
│   ├── mock_data_source.py        Reads from JSON (prototype)
│   └── servicenow_data_source.py  Calls ServiceNow API (future)
│
├── mock_data/                ← THE DATA (mirrors ServiceNow tables)
│   ├── core_company.json         Vendors
│   ├── cmdb_ci_appl.json         Applications
│   ├── ast_contract.json         Contracts
│   └── alm_license.json          Licenses
│
├── shared/                   ← SHARED UTILITIES
│   ├── deny_list.py              Table deny-list enforcement
│   ├── validation.py             JSON Schema input validation
│   └── response.py               Standard response formatting
│
└── config/
    └── deny_list.json        ← BLOCKED TABLES (sys_user, etc.)
```

---

## The 6 Tools — What Each Does

| # | Tool | Purpose | Tables Queried |
|---|------|---------|---------------|
| 1 | `search_applications` | Find business applications by name, category, vendor, status | cmdb_ci_appl, core_company |
| 2 | `get_license_summary` | License entitlements, utilisation, compliance gaps | alm_license, core_company |
| 3 | `search_contracts` | Find contracts by vendor, type, state, expiry date | ast_contract, core_company |
| 4 | `get_vendor_exposure` | Consolidated report: apps + contracts + licenses + spend for one vendor | All 4 tables |
| 5 | `find_similar_solutions` | Find apps matching a capability description (avoid duplicates) | cmdb_ci_appl |
| 6 | `query_cmdb` | Generic query against any allowed table with custom filters | Any (deny-list enforced) |

---

## Key Concepts

### 1. The LLM Doesn't See Raw CMDB Data

Kiro's LLM only sees tool descriptions and the results of tool calls. It never has direct database access. The tools decide what to query and what to return.

### 2. Everything is Read-Only

Tools can only query (GET). There are no create/update/delete operations. This is enforced at every layer.

### 3. Table Deny-List

Certain sensitive tables (like `sys_user`, `cmdb_ci_server`) are blocked regardless of what the user asks. The tool returns a clear error — it doesn't silently return nothing.

### 4. Input Validation

Every tool validates its inputs against a JSON Schema before executing. You can't pass bad data or injection attempts through.

### 5. Switchable Data Source

One environment variable (`DATA_SOURCE=mock` or `DATA_SOURCE=live`) switches between mock JSON files and real ServiceNow API calls. The tool code doesn't change.

### 6. One Tool = One Lambda (Future)

Each tool is a standalone Python function. In production, each becomes its own AWS Lambda — independently deployable, scalable, and monitorable.

---

## How Kiro Knows About the Tools

The MCP config (`.kiro/settings/mcp.json`) tells Kiro:

```json
{
  "mcpServers": {
    "cmdb-insight": {
      "command": "python",
      "args": ["-m", "mcp_server"],
      "env": { "DATA_SOURCE": "mock" }
    }
  }
}
```

When Kiro starts, it launches this Python process. The process advertises 6 tools with their descriptions and schemas. Kiro's LLM then knows what tools are available and when to use them.

---

## Security Model

| Layer | Prototype | Production |
|-------|-----------|-----------|
| Who can access tools | Anyone with Kiro open | Cognito JWT + Entra ID group |
| Data source auth | None (mock files) | OAuth 2.0 service account (Secrets Manager) |
| Network | Local stdio pipe | AgentCore Gateway (HTTPS, TLS 1.3) |
| Table restrictions | Deny-list (JSON file) | Deny-list + group-based access control |
| Audit | None | CloudTrail logs every call |

---

## How to Test

Run all 53 MCP tool acceptance tests:

```bash
python -m pytest tests/test_acceptance.py -v
```

Or ask questions directly in Kiro:
- "Show me all CRM applications"
- "What contracts expire in the next 90 days?"
- "What is our exposure to Oracle?"
- "Find solutions similar to a customer portal"
- "Query the sys_user table" (should get denied)
