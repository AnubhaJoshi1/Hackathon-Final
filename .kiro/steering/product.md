# Product Definition — CMDB Natural Language Access Layer

## Product Name
CMDB Insight (working title)

## Purpose
Provide enterprise architects with natural-language, read-only access to ServiceNow CMDB data — eliminating the need to manually navigate ServiceNow for technology landscape questions about solutions, licenses, contracts, and vendor exposure.

## Stakeholders & Target Users

| Role | Interest |
|------|----------|
| Solution Architects | Primary consumers — query CMDB via natural language (MCP tools) |
| OCIO Technologies Staff | Primary consumers — cost optimisation queries via Chat Agent |
| Security Architect | Auth model, threat model, data classification, AI guardrails |
| ServiceNow Admin | Service account, CMDB data quality |
| DevOps / Platform | Infrastructure, secrets, CI/CD |
| Technical Director | Strategic alignment, budget approval, cost visibility |
| Cloud Platform Team (Future) | AWS/Azure read-only tool integration (Phase 2) |
| Future Bedrock Agents | Programmatic CMDB access via IAM |

**Primary users** (who interact with the tools directly):
- Solution Architects (via Kiro MCP tools)
- OCIO Technologies Staff (via Chat Agent Web UI — cost optimisation focus)
- Technology Portfolio Managers
- IT Leadership needing quick visibility into the technology estate
- Future Bedrock Agents (programmatic access)

## Interfaces
This product exposes **two interfaces**, both read-only, both backed by the same Lambda tool layer:

1. **MCP Tools** — Callable from Kiro (or any MCP-compatible client). Architects ask natural-language questions; the LLM selects and invokes the appropriate tool.
2. **Chat Agent Web UI** — A standalone React-based chat interface for architects who are not using Kiro. Same capabilities, browser-based.

## Core Capabilities
- Search and retrieve business applications (solutions) by name, category, vendor, status
- Look up license details — counts, utilization, compliance status
- Query contracts — by vendor, expiry date range, value, status
- Assess vendor exposure — aggregate spend, contract count, solution count per vendor
- Explore technology stack usage across the organization

## Explicit Scope Boundaries

### In Scope
- Read-only queries against CMDB data
- Natural-language intent parsing via Amazon Bedrock (Claude)
- Mock data for prototype phase (no live ServiceNow connection yet)
- Cognito-based authentication with group claims for access control
- Table deny-list to restrict queryable tables
- Structured JSON responses suitable for both human display and programmatic use

### Out of Scope — Do NOT build these
- Any write/create/update/delete operations against ServiceNow
- ServiceNow administration or configuration
- Data warehousing or ETL pipelines
- Real-time event streaming from ServiceNow
- Approval workflows or change management
- Reporting dashboards (this is a query tool, not a BI tool)
- Direct database access (always go through ServiceNow REST API patterns, even with mocks)

## Key Terminology
| Term | Meaning |
|------|---------|
| CMDB | Configuration Management Database — ServiceNow's record of IT assets |
| Solution / Application | A business application registered in `cmdb_ci_appl` |
| License | A software license record in `alm_license` |
| Contract | A vendor/service contract in `ast_contract` |
| Vendor | A company entity in `core_company` |
| MCP | Model Context Protocol — standard for exposing tools to AI agents |
| Tool | A discrete Lambda function that performs one type of CMDB query |
| Deny-list | Configurable list of CMDB tables that cannot be queried |

## Prototype Phase Goals
- Demonstrate end-to-end natural-language query flow with mock data
- Validate MCP tool integration in Kiro
- Validate chat UI usability for architects
- Prove access control model (Cognito groups → allowed tables/queries)
- Establish patterns for adding new tools/tables later
