# Requirements — OCIO Technologies Chat Agent

**Version:** 1.0  
**Date:** 10 May 2026  
**Status:** Draft  
**Classification:** Commercially Sensitive  
**Extends:** REQUIREMENTS.md v1.0 (ServiceNow CMDB MCP Tool)

---

## 1. Purpose

Provide OCIO Technologies department staff with a simple, authenticated chat interface to interrogate ServiceNow CMDB data — particularly licenses, contracts, and technology usage — to support cost optimisation decisions. The agent uses the same underlying MCP tools defined in REQUIREMENTS.md but presents them through an agentic reasoning layer that evaluates requests, selects appropriate tools, investigates the data, and produces summarised results.

---

## 2. Relationship to Existing Design

This document extends the existing ServiceNow CMDB MCP Tool. The architecture is additive:

```
Existing (REQUIREMENTS.md):
  Kiro CLI / Claude Desktop → AgentCore Gateway → Lambda → ServiceNow

This extension:
  Chat UI → Bedrock Agent (agentic layer) → AgentCore Gateway → Lambda → ServiceNow
```

The MCP tools, Lambda functions, gateway, and ServiceNow integration remain unchanged. This extension adds a web-based chat frontend and an agentic orchestration layer that consumes the existing tools.

---

## 3. Stakeholders

| Role | Interest |
|------|----------|
| OCIO Technologies Staff | Primary consumers — cost optimisation queries via chat |
| Solution Architects | Continue using Kiro/Claude (existing path unaffected) |
| Security Architect | Auth model for web UI, data exposure |
| Technical Director | Strategic alignment, cost visibility |
| Future: Cloud Platform Team | AWS/Azure read-only tool integration (Phase 2) |

---

## 4. Functional Requirements

### FR-CH-01: Chat Interface
Users must be able to interact with the system through a simple web-based chat interface. The interface accepts natural-language questions and returns summarised answers.
- **Priority:** Must Have

### FR-CH-02: Agentic Behaviour
The system must employ an agentic approach to answering queries:
1. **Evaluate the request** — understand what the user is asking and what data would answer it
2. **Evaluate available tools** — determine which MCP tools are relevant to the request
3. **Investigate the data** — invoke one or more tools, inspect the results, and determine if further queries are needed
4. **Produce a summarised result** — synthesise findings into a clear, concise answer with supporting data

The agent must be capable of multi-step reasoning (e.g., querying contracts for a vendor, then cross-referencing license positions to identify cost optimisation opportunities).
- **Priority:** Must Have

### FR-CH-03: Cost Optimisation Focus
The agent should be oriented towards helping users understand:
- License compliance and over/under-deployment
- Contract renewal timelines and spend by vendor
- Technology duplication and consolidation opportunities
- Vendor concentration risk and total exposure
- **Priority:** Must Have

### FR-CH-04: Conversational Context
The agent must maintain context within a session so users can ask follow-up questions (e.g., "What about Oracle?" after a general vendor query).
- **Priority:** Must Have

### FR-CH-05: Source Transparency
Responses must indicate which data sources/tools were consulted so users can assess completeness and accuracy.
- **Priority:** Should Have

### FR-CH-06: Read-Only Operations
The chat agent must only perform read operations. No write operations to any system.
- **Priority:** Must Have

---

## 5. Non-Functional Requirements

### NFR-CH-01: Authentication — Entra ID Federation
Users authenticate via Azure Entra ID. The chat application federates authentication using the same Entra ID tenant as the existing MCP tool (via Cognito OIDC federation or direct Entra ID integration).
- Access restricted to an Entra ID security group (e.g., `SG-OCIO-Technologies-Chat`)
- SSO experience — users authenticate once via corporate credentials
- MFA enforced (inherited from Entra ID conditional access policies)
- **Standard:** OAuth 2.0 / OIDC

### NFR-CH-02: Simple UI
The interface must be minimal and focused:
- Single-page chat interface (no complex navigation)
- Text input and response display
- No training required — intuitive for non-technical users
- Responsive (works on desktop browsers; mobile not required for Phase 1)
- **Standard:** Accessibility (WCAG 2.1 AA)

### NFR-CH-03: Region & Data Sovereignty
All components deployed in eu-west-2 (London). No data leaves UK region.
- **Standard:** technology-placement-steering-standards.md

### NFR-CH-04: Serverless Architecture
Chat agent infrastructure must be serverless-first — no servers to manage.
- **Standard:** technology-placement-steering-standards.md

### NFR-CH-05: Session Management
- Sessions expire after 30 minutes of inactivity
- No persistent conversation history stored beyond the session
- Session tokens refreshed transparently
- **Priority:** Must Have

### NFR-CH-06: Performance
- Agent response time target: < 15 seconds for typical queries (agent may invoke multiple tools)
- Streaming responses preferred (show progress as agent reasons)
- **Priority:** Should Have

### NFR-CH-07: Audit Logging
All chat interactions logged with user identity for audit purposes.
- **Standard:** security-governance-standards.md

### NFR-CH-08: Cost
- Monthly recurring: < £100/month (includes Bedrock model invocations)
- Below £4,000/month threshold — no detailed estimate required per steering
- **Priority:** Must Have

### NFR-CH-09: AI Content Guardrails
AWS Bedrock Guardrails must be configured for all model invocations:
- Input filters: reject prompt injection attempts, enforce token limits
- Output filters: PII detection, toxicity filtering, denied topics
- No raw model responses returned to users without filtering
- **Standard:** ai-ml-security-standards.md

### NFR-CH-10: Kill Switch
The agentic system must have a kill switch (SSM Parameter Store) that:
- Immediately disables the agent when activated
- Is activatable from the AWS console in < 30 seconds
- Is checked before each agent invocation
- **Standard:** ai-ml-security-standards.md, project-rules.md

### NFR-CH-11: Loop & Cost Protection
- Maximum iteration limit per agent invocation (prevent runaway reasoning loops)
- Maximum token budget per invocation
- Maximum cost budget per session (alert at 80%, hard stop at 100%)
- Circuit breaker: stop agent after N consecutive tool failures
- **Standard:** ai-ml-security-standards.md

### NFR-CH-12: Rate Limiting
- Rate limiting per user per session to prevent denial-of-wallet
- Cost anomaly alerts via CloudWatch
- **Standard:** ai-ml-security-standards.md, technical-steering-standards.md

### NFR-CH-13: AI Disclosure
The chat interface must clearly disclose to users that they are interacting with an AI system. Responses are generated by a model and may contain errors — users should verify critical data.
- **Standard:** ai-ml-security-standards.md (Responsible AI Principles)

### NFR-CH-14: Model Change Governance
Switching the foundation model (e.g., from Claude to Nova Pro) requires:
- An Architecture Decision Record (ADR) documenting the change
- Security Architect review of guardrail compatibility
- A/B testing or pilot evaluation before full rollout
- **Standard:** ai-ml-security-standards.md (AI Change Management)

---

## 6. Agentic Architecture Requirements

### AR-01: Orchestration Model
The agent must use a foundation model via Amazon Bedrock to:
- Parse user intent from natural language
- Plan which tools to invoke and in what order
- Interpret tool results and decide if further investigation is needed
- Synthesise a final answer

**Model Selection:** The foundation model must be configurable (not hardcoded) so that different models can be evaluated for cost, quality, and latency trade-offs. The system must support switching between models (e.g., Claude Sonnet, Nova Pro, Nova Lite) without code changes — configuration only. This enables:
- Cost optimisation by evaluating cheaper models for routine queries
- Quality comparison across models for complex multi-step reasoning
- Fallback options if a model is unavailable in-region

### AR-02: Tool Access
The agent accesses the same 7 MCP tools defined in SPECIFICATION.md via the AgentCore Gateway. The agent authenticates to the gateway using IAM (machine consumer path — FR-09 in REQUIREMENTS.md).

### AR-03: Guardrails
- The agent must not hallucinate data — all factual claims must be grounded in tool results
- The agent must not attempt to bypass tool guardrails (deny-list, row limits)
- The agent must gracefully handle tool errors and communicate them to the user
- The agent must refuse requests outside its scope (e.g., "update this contract")

### AR-04: Extensibility
The agentic layer must be designed to accommodate additional tool sources in future phases without architectural change. The tool registry should be additive.

---

## 7. Future Extensibility (Phase 2 — Documented, Not Built)

### Phase 2 Tools: Cloud Platform Read-Only Access

In a subsequent phase, the agent will be extended with read-only tools for:

**AWS (read-only):**
- EC2 instance inventory and utilisation
- RDS instance inventory
- S3 bucket inventory
- Cost Explorer data (spend by service, account, tag)
- Reserved Instance / Savings Plan coverage

**Azure (read-only):**
- Virtual Machine inventory
- Azure SQL inventory
- Storage account inventory
- Cost Management data (spend by resource group, subscription)
- Reserved Instance coverage

**Purpose:** Enable the agent to cross-reference ServiceNow CMDB data (what we think we have) against actual cloud platform data (what we actually have), identifying:
- Orphaned resources (in cloud but not in CMDB)
- Stale CMDB records (in CMDB but not in cloud)
- Cost optimisation opportunities (underutilised resources)
- License compliance (installed software vs entitlements vs actual usage)

**Authentication for Phase 2 tools:**
- AWS: IAM role assumption (read-only policies)
- Azure: Managed Identity or Service Principal (Reader role)

---

## 8. Constraints

| Constraint | Detail |
|-----------|--------|
| Cloud Provider | AWS (primary) |
| Region | eu-west-2 (London) |
| Auth Provider | Azure Entra ID (federated) |
| Foundation Model | Amazon Bedrock (model selectable — e.g., Claude, Nova Pro, Nova Lite) |
| Existing Tools | Reuses MCP tools from REQUIREMENTS.md — no duplication |
| Read-Only | No write operations to any system |
| Data Classification | Commercially Sensitive |

---

## 9. Assumptions

1. Entra ID tenant is the same one used for the existing MCP tool authentication.
2. OCIO Technologies staff have corporate Entra ID accounts with MFA enabled.
3. Amazon Bedrock is available in eu-west-2 with at least one supported model (Claude or Nova family).
4. The existing AgentCore Gateway and MCP tools are deployed and functional before this extension is built.
5. A static web hosting solution (e.g., CloudFront + S3 or Amplify) is acceptable for the chat UI.

---

## 10. Out of Scope

- Write operations to any system
- Persistent conversation history (beyond session)
- Mobile-optimised interface (Phase 1)
- Custom dashboards or data visualisation
- Automated alerting or scheduled reports
- Phase 2 cloud platform tools (documented for future, not built)
- Training or fine-tuning of the foundation model

---

## 11. Phasing

### Phase 1A: Chat Agent MVP (2-3 weeks, after existing MCP tools are deployed)
- Bedrock Agent configuration with existing MCP tools
- Simple web UI (static site)
- Entra ID authentication (federated via Cognito)
- Group-based access control (`SG-OCIO-Technologies-Chat`)
- Streaming responses
- **Deliverable:** Working chat interface for OCIO Technologies

### Phase 1B: Refinement (1 week)
- Prompt engineering for cost optimisation focus
- Response quality tuning
- User feedback incorporation

### Phase 2: Cloud Platform Tools (future — separate requirements)
- AWS read-only tools
- Azure read-only tools
- Cross-referencing logic (CMDB vs actual cloud state)

---

## 12. Acceptance Criteria

| # | Criterion | Verification |
|---|-----------|-------------|
| AC-CH-01 | User can authenticate via Entra ID SSO and access the chat | End-to-end auth test |
| AC-CH-02 | User not in `SG-OCIO-Technologies-Chat` is denied access | Negative auth test |
| AC-CH-03 | Agent correctly answers "What licenses do we have for Oracle?" using tool data | Functional test |
| AC-CH-04 | Agent performs multi-step reasoning (e.g., vendor exposure + contract renewal) | Functional test |
| AC-CH-05 | Agent refuses write requests with appropriate message | Negative test |
| AC-CH-06 | Follow-up questions maintain conversational context | Session test |
| AC-CH-07 | All responses are grounded in tool results (no hallucinated data) | Quality review |
| AC-CH-08 | Response time < 15 seconds for typical single-tool queries | Performance test |
| AC-CH-09 | Session expires after 30 minutes of inactivity | Session timeout test |
| AC-CH-10 | All interactions logged with user identity | Audit log review |
| AC-CH-11 | Solution runs entirely in eu-west-2 | Infrastructure audit |
| AC-CH-12 | Kill switch disables agent within 30 seconds of activation | Kill switch test |
| AC-CH-13 | Bedrock Guardrails block prompt injection and filter PII in outputs | Guardrail test |
| AC-CH-14 | Agent stops after maximum iteration limit (no infinite loops) | Loop protection test |
| AC-CH-15 | UI clearly discloses AI involvement | UI review |
| AC-CH-16 | Model can be switched via configuration without code change | Config change test |

---

## 13. Dependencies

| Dependency | Provider | Status | Risk if Delayed |
|-----------|----------|--------|-----------------|
| Existing MCP tools deployed | This project (Phase 1) | In progress | Blocks chat agent |
| Entra ID security group created | Identity Team | Pending | Blocks auth |
| Bedrock model access (eu-west-2) | AWS | Available (multiple models) | None |
| AgentCore Gateway operational | This project (Phase 1) | In progress | Blocks agent tool access |

---

## 14. Risks

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|-----------|
| Agent hallucination (fabricated data) | Medium | High | Strict grounding prompts; source transparency in responses |
| Response latency (multi-tool queries) | Medium | Medium | Streaming responses; timeout limits; tool parallelisation |
| Model cost overrun | Low | Low | Token limits per session; monitoring; budget alerts |
| User expectation mismatch | Medium | Medium | Clear scope messaging in UI; guided examples |
| Bedrock model availability in eu-west-2 | Low | Medium | Multiple models supported; switch to alternative model via config |

---

## Document History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 10 May 2026 | Architecture Team | Initial requirements for chat agent extension |
