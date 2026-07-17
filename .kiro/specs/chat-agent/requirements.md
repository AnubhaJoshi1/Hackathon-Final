# Requirements — Chat Agent (Phase 1A Prototype)

**Scope:** Build a working chat UI with agentic Bedrock orchestration against the existing MCP tool layer.  
**North-star reference:** #[[file:docs/REQUIREMENTS-CHAT-AGENT.md]]

---

## Goal

Demonstrate that an OCIO Technologies staff member can authenticate via the web UI, ask a natural-language question about CMDB data (especially cost/licensing), and receive a grounded, multi-step answer — powered by Bedrock calling the existing 7 tools.

---

## Functional Requirements (Prototype Scope)

### CR-01: React Chat Interface
- Single-page chat UI with message input, send button, conversation history
- Enter-to-send and button-to-send
- Scrollable message list with user/bot message distinction
- Loading indicator while agent is reasoning
- Error states displayed inline
- AI disclosure banner: "You are interacting with an AI system. Responses are generated from CMDB data and may contain errors."

### CR-02: Agentic Orchestration (Bedrock)
- Chat Orchestrator Lambda receives user message + conversation history
- Calls Bedrock Converse API with tool definitions matching the 7 MCP tools
- Bedrock selects tool(s) → orchestrator invokes tool handler → returns results to Bedrock
- Bedrock synthesises final answer from tool results
- Multi-step: Bedrock can call multiple tools in sequence before answering
- Conversation history maintained for follow-up questions (session-scoped)

### CR-03: Cost Optimisation Focus
- System prompt orients the agent toward cost/licensing analysis
- Agent identifies: license compliance gaps, contract renewal risks, vendor concentration, technology duplication
- Responses include supporting data (numbers, counts, values)

### CR-04: Source Transparency
- Responses indicate which tools were consulted
- Format: "Based on data from: search_contracts, get_license_summary"

### CR-05: Conversational Context
- Session maintains message history (user + assistant messages)
- Follow-up questions use prior context ("What about Oracle?" after a vendor query)
- Session expires after 30 minutes of inactivity (frontend clears history)

### CR-06: Read-Only Enforcement
- Agent system prompt explicitly prohibits write operations
- Agent refuses requests to create/update/delete with clear explanation
- No write-capable tools exposed

### CR-07: Authentication (Simplified for Prototype)
- Cognito User Pool with hosted UI for login
- JWT token attached to API requests
- Logout clears tokens and session
- For prototype: Cognito native users (Entra ID federation deferred to production)

### CR-08: Kill Switch
- SSM Parameter checked before each orchestrator invocation
- If enabled: return "Service temporarily unavailable" immediately
- Configurable via Terraform variable

### CR-09: Loop Protection
- Maximum 10 tool invocations per user message (prevent infinite loops)
- Maximum 30-second timeout per orchestrator invocation
- If limit hit: return partial results with explanation

### CR-10: Model Configuration
- Foundation model: Claude Sonnet (`anthropic.claude-3-5-sonnet-20241022-v2:0`) via Amazon Bedrock
- Model ID stored in environment variable for version updates
- LangGraph ReAct agent pattern handles all orchestration logic

---

## Non-Functional Requirements (Prototype Scope)

### CNR-01: Response Time
- Single-tool queries: < 10 seconds end-to-end
- Multi-tool queries: < 15 seconds end-to-end

### CNR-02: Local Development
- Chat UI runnable locally (`npm run dev`)
- Orchestrator Lambda testable locally (invoke with mock event)
- Can use existing local MCP tools (mock data) as backend during development

### CNR-03: Deployment
- Terraform for backend (Orchestrator Lambda, API Gateway, Cognito)
- React build → S3 + CloudFront for frontend
- Single `terraform apply` for backend
- `npm run build` + S3 sync for frontend

### CNR-04: Region
- All components in eu-west-2 (London)

---

## Out of Scope (Prototype)

- Entra ID federation (use Cognito native users for now)
- Streaming responses (return full response; streaming is Phase 1B)
- Persistent conversation history
- Bedrock Guardrails configuration (add in production)
- Rate limiting (add in production)
- Cost anomaly alerting
- Mobile-responsive UI
- WCAG 2.1 AA compliance (best-effort for prototype)

---

## Acceptance Criteria (Prototype Demo)

| # | Criterion |
|---|-----------|
| AC-CH-01 | User can log in via Cognito hosted UI and access the chat |
| AC-CH-02 | User asks "What licenses do we have for Oracle?" → gets grounded answer from tool data |
| AC-CH-03 | Agent performs multi-step: "What is our exposure to Microsoft and are there compliance issues?" → calls vendor_exposure + license_summary |
| AC-CH-04 | Follow-up question "What about SAP?" uses conversation context |
| AC-CH-05 | Agent refuses "Update the Oracle contract" with appropriate message |
| AC-CH-06 | Response shows source transparency (which tools were used) |
| AC-CH-07 | Session timeout after 30 minutes clears conversation |
| AC-CH-08 | Kill switch (env var for prototype) stops the agent immediately |
| AC-CH-09 | Agent stops after 10 tool invocations with partial answer |
| AC-CH-10 | AI disclosure visible on the chat page |
| AC-CH-11 | Model can be switched via environment variable |
