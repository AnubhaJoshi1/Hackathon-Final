# Requirements — ServiceNow CMDB MCP Tool

**Version:** 1.0  
**Date:** 9 May 2026  
**Status:** Draft  
**Classification:** Commercially Sensitive  
**Source:** ServiceNow-CMDB-MCP-Tool-Proposal.md (v3.0)

---

## 1. Purpose

Provide architects with natural-language access to the company's ServiceNow CMDB — covering solutions, licenses, and contracts — via a centralised MCP service. No software installation required on architect workstations beyond their existing AI client (Kiro, Claude Desktop, etc.).

---

## 2. Stakeholders

| Role | Interest |
|------|----------|
| Solution Architects | Primary consumers — query CMDB via natural language |
| Security Architect | Auth model, threat model, data classification |
| ServiceNow Admin | Service account, CMDB data quality |
| DevOps / Platform | Infrastructure, secrets, CI/CD |
| Technical Director | Strategic alignment, budget approval |
| Future Bedrock Agents | Programmatic CMDB access via IAM |

---

## 3. Functional Requirements

### FR-01: Solution Landscape Query
Architects must be able to query applications, infrastructure, relationships, and owners for a given service.
- **Tables:** `cmdb_ci_appl`, `cmdb_ci_service`, `cmdb_rel_ci`, `cmdb_ci_server`
- **Priority:** Must Have

### FR-02: License Position Query
Architects must be able to view entitlements owned vs installations found, identifying compliance gaps.
- **Tables:** `alm_license`, `cmdb_software_product_model`, `samp_license_metric_result`
- **Priority:** Must Have

### FR-03: Contract Query
Architects must be able to view active contracts, values, renewal dates, and linked CIs.
- **Tables:** `ast_contract`, `ast_contract_instance`, `clm_m2m_contract_and_terms`
- **Priority:** Must Have

### FR-04: Technology Usage Query
Architects must be able to view products in use, versions, and counts by technology type.
- **Tables:** `cmdb_ci_appl`, `cmdb_software_product_model`, `cmdb_sam_sw_install`
- **Priority:** Must Have

### FR-05: Vendor Exposure Query
Architects must be able to view all contracts, licenses, CIs, and total spend for a given vendor.
- **Tables:** `ast_contract`, `alm_license`, `cmdb_ci`, `core_company`
- **Priority:** Must Have

### FR-06: Similar Solutions Finder
Given a capability description, find existing solutions that already provide similar functionality — avoids duplication and identifies reuse opportunities.
- **Tables:** `cmdb_ci_appl`, `cmdb_ci_service`, `cmdb_software_product_model`, `cmdb_ci_cloud_service`
- **Priority:** Must Have

### FR-07: Generic CMDB Query
Architects must be able to perform generic CMDB queries (table, filter, fields) with guardrails (deny-list, row limits).
- **Tables:** Any allowed table (deny-list enforced)
- **Priority:** Must Have

### FR-08: Zero-Install Client Experience
Architects connect by adding a single MCP URL to their AI client configuration. No Python, no local dependencies, no ServiceNow credentials on workstations.
- **Priority:** Must Have

### FR-09: Dual-Consumer Support
The same tools must be accessible to both human architects (via JWT) and future Bedrock agents (via IAM) from the same gateway endpoint.
- **Priority:** Must Have

### FR-10: Read-Only Operations
All exposed tools must be read-only. No write operations to ServiceNow.
- **Priority:** Must Have

### FR-11: Group-Based Access Control
Access to the MCP tool must be restricted to a defined Entra ID security group (e.g., `SG-Architecture-CMDB-Access`). Only members of this group can authenticate and receive a valid JWT. Pointing at the gateway URL without group membership must result in access denied.
- **Enforcement:** Entra ID group claim passed through Cognito; gateway or Lambda validates group membership
- **Priority:** Must Have

---

## 4. Non-Functional Requirements

### NFR-01: Authentication — Human Consumers
Architects authenticate via corporate IdP (OIDC/JWT). Gateway validates CUSTOM_JWT tokens. No ServiceNow credentials on workstations.
- **Standard:** OAuth 2.0 / OIDC (per technical-steering-standards.md)

### NFR-02: Authentication — Machine Consumers
Future Bedrock agents authenticate via AWS IAM. Same gateway, same tools.
- **Standard:** AWS IAM SigV4

### NFR-03: Secrets Management
ServiceNow service account credentials stored in AWS Secrets Manager with 90-day automatic rotation. Credentials never transit to clients or LLM context.
- **Standard:** technical-steering-standards.md — no secrets on workstations

### NFR-04: Audit Logging
Every gateway invocation logged via CloudTrail with caller identity. Full traceability of who queried what and when.
- **Standard:** security-governance-standards.md

### NFR-05: Data Classification
All data flowing through the solution is Commercially Sensitive (architecture, licenses, contracts). No Customer Sensitive or Secret data exposed.
- **Standard:** data-protection-standards.md

### NFR-06: Region & Data Sovereignty
All infrastructure deployed in eu-west-2 (London). Data does not leave UK region.
- **Standard:** technology-placement-steering-standards.md — UK strategic location

### NFR-07: Serverless Architecture
Solution must be serverless-first — Lambda functions behind a managed gateway. No servers to manage.
- **Standard:** technology-placement-steering-standards.md — serverless-first mandate

### NFR-08: Performance
- Lambda timeout: 30 seconds
- Row limit per query: 100 records
- Response time target: < 5 seconds for typical queries

### NFR-09: Availability
- Dependent on ServiceNow SaaS availability and AWS regional availability
- No custom HA required (serverless inherently multi-AZ)

### NFR-10: Cost
- Monthly recurring: < £30/month (pay-per-invocation)
- One-off development: ~£11,000 (4-5 weeks)
- Below £4,000/month threshold — no detailed estimate required per steering

### NFR-11: Portability & Exit Strategy
- Lambda functions are standard Python calling ServiceNow REST APIs
- Abstracted secrets access layer (AWS Secrets Manager or Azure Key Vault)
- HTTP client is cloud-agnostic (`httpx`, not boto3 for ServiceNow calls)
- Azure alternative documented (API Management + Azure Functions)
- **Standard:** technology-placement-steering-standards.md — dual cloud strategy, exit strategy

### NFR-12: Input Validation & Guardrails
- All tools have explicit JSON Schema input definitions
- Table deny-list enforced in Lambda (prevent access to sensitive tables)
- Row limits enforced (max 100)
- Field filtering (no raw table dumps)
- Timeout handling (30s max)

### NFR-13: Observability
- CloudWatch metrics for Lambda invocations, errors, duration
- CloudTrail for gateway audit trail
- CloudWatch Logs for Lambda execution logs
- Cost alerts via CloudWatch

### NFR-14: Security — Network
- Lambda in VPC with Secrets Manager VPC endpoint
- TLS 1.3 end-to-end (Gateway → Lambda → ServiceNow)
- No public internet egress for secrets retrieval

---

## 5. Constraints

| Constraint | Detail |
|-----------|--------|
| Cloud Provider | AWS (primary), Azure (documented alternative) |
| Region | eu-west-2 (London) |
| Language | Python 3.12 |
| ServiceNow Access | Read-only service account, REST API only |
| Auth Provider | Corporate IdP (OIDC) for humans, IAM for agents |
| Gateway | AWS Bedrock AgentCore Gateway (managed MCP endpoint) |
| No Desktop Install | Architects add URL only — no local tooling |

---

## 6. Assumptions

1. Corporate IdP supports OIDC and can issue JWTs compatible with AgentCore Gateway CUSTOM_JWT validation.
2. ServiceNow instance exposes REST Table API with appropriate access for a read-only service account.
3. Architects already have Kiro CLI or Claude Desktop configured.
4. AWS lab account available for architectural spike (no approval needed).
5. ServiceNow Admin will create a dedicated read-only service account.
6. CMDB data quality is sufficient for meaningful query results (acknowledged risk).

---

## 7. Out of Scope

- Write operations to ServiceNow (create, update, delete CIs)
- Real-time CMDB change notifications / event streaming
- CMDB data quality improvement or remediation
- Custom dashboards or reporting UI
- Multi-tenancy (single organisation use only)
- ServiceNow instance administration or configuration
- Azure deployment (documented as alternative, not built in Phase 1)

---

## 8. Phasing

### Phase 0: Architectural Spike (3-4 days)
- ServiceNow PDI (free developer instance)
- 3-4 tools in Lambda
- AgentCore Gateway (no auth for spike)
- Kiro CLI integration demo
- **Deliverable:** Live demo for management

### Phase 1: Infrastructure (Weeks 1-2)
- Production ServiceNow service account
- Secrets Manager setup
- AgentCore Gateway with CUSTOM_JWT auth
- Cognito/IdP integration
- First tool deployed (`query_cmdb`)

### Phase 2: Tools (Weeks 3-4)
- All 7 tools implemented
- Input validation, deny-list, row limits
- Unit tests
- Security review

### Phase 3: Rollout (Week 5)
- Pilot with 2-3 architects
- Documentation (MCP client config)
- Wider rollout
- Risk register issues created

---

## 9. Acceptance Criteria

| # | Criterion | Verification |
|---|-----------|-------------|
| AC-01 | Architect can query CMDB via Kiro using only a gateway URL | End-to-end test with Kiro CLI |
| AC-02 | No ServiceNow credentials exist on architect workstations | Configuration audit |
| AC-03 | All 7 tools return correct, filtered results | Automated test suite |
| AC-04 | Table deny-list prevents access to restricted tables | Negative test cases |
| AC-05 | Row limit (100) enforced on all queries | Load test |
| AC-06 | CloudTrail logs every invocation with caller identity | Log audit |
| AC-07 | JWT auth rejects invalid/expired tokens | Auth test suite |
| AC-08 | Future Bedrock agent can invoke same tools via IAM | IAM integration test |
| AC-09 | Lambda timeout (30s) prevents runaway queries | Timeout test |
| AC-10 | Solution runs entirely in eu-west-2 | Infrastructure audit |

---

## 10. Dependencies

| Dependency | Provider | Status | Risk if Delayed |
|-----------|----------|--------|-----------------|
| ServiceNow read-only service account | ServiceNow Admin | Pending | Blocks Phase 1 |
| Corporate IdP OIDC configuration | Identity Team | Pending | Blocks production auth |
| AWS lab account access | DevOps | Available | None (spike can proceed) |
| AgentCore Gateway GA in eu-west-2 | AWS | Available | None |
| Kiro CLI MCP remote support | Kiro Team | Available | None |

---

## 11. Risks

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|-----------|
| AgentCore Gateway regional availability | Low | High | Azure APIM as documented second source |
| ServiceNow API rate limiting | Medium | Low | Row limits, Lambda concurrency cap |
| JWT token expiry during long sessions | Medium | Low | Client auto-refreshes; short-lived tokens (1hr) |
| CMDB data quality | High | Medium | Tools surface what's there — drives improvement |
| AWS concentration risk | Low | Medium | Azure alternative designed in; portable code |

---

## Document History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 9 May 2026 | Architecture Team | Initial requirements from proposal v3.0 |
