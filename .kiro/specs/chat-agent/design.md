# Design — Chat Agent (Phase 1A Prototype)

## Overview

A React chat UI backed by a Bedrock-powered orchestrator Lambda that uses the existing 7 CMDB tools to answer natural-language questions about the technology landscape, with focus on cost optimisation.

---

## Architecture

```
┌─────────────────────────────────────────┐
│         React Chat UI (S3+CloudFront)   │
│   - Login via Cognito Hosted UI         │
│   - Chat input + message history        │
│   - AI disclosure banner                │
│   - Bearer token on all API calls       │
└──────────────────┬──────────────────────┘
                   │ POST /chat (HTTPS)
                   │ Authorization: Bearer <JWT>
                   ▼
┌─────────────────────────────────────────┐
│   API Gateway (REST)                    │
│   - Cognito Authorizer (JWT validation) │
│   - CORS (CloudFront domain only)       │
│   - /chat endpoint → Orchestrator       │
└──────────────────┬──────────────────────┘
                   │ Lambda Proxy
                   ▼
┌─────────────────────────────────────────┐
│   Chat Orchestrator Lambda (Python)     │
│                                         │
│   1. Check kill switch (env var/SSM)    │
│   2. Receive message + history          │
│   3. Build LangGraph ReAct agent with:  │
│      - Claude Sonnet (Bedrock)          │
│      - 7 tools bound as LangGraph tools │
│      - System prompt (cost focus)       │
│      - Conversation history as state    │
│   4. Agent reasons → selects tool →     │
│      executes → observes → repeats      │
│   5. LangGraph enforces max iterations  │
│   6. Append source transparency         │
│   7. Return final response to UI        │
│                                         │
│   Guardrails:                           │
│   - Max 10 tool calls per message       │
│   - 30s timeout                         │
│   - Circuit breaker on tool failures    │
└──────────────────┬──────────────────────┘
                   │ direct function call
                   ▼
┌─────────────────────────────────────────┐
│   Existing Tool Handlers                │
│   (same code from Phase 0 spike)        │
│   - search_applications                 │
│   - get_license_summary                 │
│   - search_contracts                    │
│   - get_vendor_exposure                 │
│   - find_similar_solutions              │
│   - query_cmdb                          │
└──────────────────┬──────────────────────┘
                   │
                   ▼
┌─────────────────────────────────────────┐
│   Mock Data (prototype) / ServiceNow    │
└─────────────────────────────────────────┘
```

---

## Key Design Decisions

### D-CH-01: Orchestrator Calls Tools Directly (Not via Gateway)
For the prototype, the orchestrator Lambda imports and calls tool handlers directly (same process). This avoids deploying the AgentCore Gateway for the spike. In production, it will call tools via IAM-authenticated Gateway requests.

### D-CH-02: LangGraph React (ReAct) Agent
Use LangGraph with the ReAct agent pattern because:
- Built-in tool call loops (no manual orchestration code)
- State management for conversation history
- Native streaming support
- Cycle detection and max-iteration enforcement built in
- Model-agnostic tool binding (tools defined once, work with any LLM)
- Claude Sonnet via Bedrock as the foundation model

### D-CH-02b: Claude Sonnet (Fixed Model)
- Model: `anthropic.claude-3-5-sonnet-20241022-v2:0` via Amazon Bedrock
- Best balance of reasoning quality, tool use reliability, and cost for agentic workloads
- Model ID stored in environment variable for deployment flexibility (same model, different regions/versions)

### D-CH-03: Conversation History on Client
- Frontend stores message history in React state (not persisted)
- Each API call sends the full history (capped at last 20 messages)
- Backend is stateless — no session store needed
- 30-minute inactivity timeout handled by frontend (clears state)

### D-CH-04: Tool Definitions from Schemas
- Tool definitions for Bedrock generated from the existing JSON Schema files
- Single source of truth: `mcp_server/schemas/*.json`
- Orchestrator loads schemas at startup and converts to Bedrock tool format

### D-CH-05: System Prompt — Cost Optimisation Focus
```
You are a CMDB Insight assistant for the OCIO Technologies team. Your primary
focus is helping staff understand and optimise technology costs:
- License compliance and over/under-deployment
- Contract renewal timelines and spend by vendor
- Technology duplication and consolidation opportunities
- Vendor concentration risk and total exposure

Rules:
- All answers must be grounded in data from your tools. Never fabricate data.
- You are read-only. Refuse any requests to create, update, or delete records.
- After answering, state which tools you consulted.
- If you cannot find the data, say so clearly rather than guessing.
```

### D-CH-06: Kill Switch (Simplified for Prototype)
- Environment variable `AGENT_ENABLED=true|false`
- Checked at the start of each orchestrator invocation
- In production: SSM Parameter Store with < 30s propagation

### D-CH-07: Source Transparency
- Orchestrator tracks which tools were called during the conversation turn
- Appends to the final response: "\n\n---\nSources consulted: search_contracts, get_license_summary"

### D-CH-08: Simulated Cognito Authentication
- `auth.py` mimics Cognito: JWT generation with group claims, token validation
- `/auth/login` endpoint issues JWT with `cognito:groups` claim
- `/chat` endpoint validates Bearer token before processing
- Group-based access: only members of ALLOWED_GROUPS can access
- Mock user database with different group memberships (architect, analyst, admin, unauthorized)
- Same claim format as production Cognito — code path identical

### D-CH-09: Export (CSV + Markdown)
- Every bot response has download buttons (↓ MD, ↓ CSV)
- Markdown export: includes header, date, tools consulted, full response
- CSV export: intelligently extracts tables, key-value pairs, bullet points
- Special characters and markdown formatting stripped from CSV values
- Client-side only — no server call needed for export

### D-CH-10: Citations
- System prompt instructs model to include `[record_name | sys_id]` inline citations
- UI renders citations as styled badges with record ID
- Enables users to trace claims back to specific CMDB records

### D-CH-11: Model Selection
- 3 models available: Claude Sonnet 4, Amazon Nova Pro, Amazon Nova Lite
- Dropdown in chat UI header
- Model ID sent per request; agent built (or cached) for that model
- `/models` API endpoint lists available models
- Content filter error handling for Nova models (graceful fallback message)

### D-CH-12: Content Filter Handling
- Bedrock Nova models have stricter content filters that block compliance/risk language
- Handler catches content filter exceptions and returns helpful message
- Suggests switching to Claude Sonnet for business-language queries

### D-CH-13: AI Guardrails (Local Implementation)
- Input guardrails (`guardrails.py`):
  - Prompt injection detection (12 patterns: "ignore instructions", "pretend you are", "jailbreak", etc.)
  - Message length limit (max 2000 characters — prevents token exhaustion)
  - Denied topic blocking (malware, hacking, personal data requests)
- Output guardrails:
  - PII masking: email, UK phone, National Insurance Number, credit card, IP address → replaced with `[REDACTED]`
  - Applied after agent responds, before returning to user
- In production: augmented by AWS Bedrock Guardrails (ML-based detection, more patterns)

### D-CH-14: Token Budget
- Estimates input tokens from conversation length (characters / 4 approximation)
- Max 4000 input tokens per invocation (configurable via `MAX_INPUT_TOKENS` env var)
- If exceeded: returns clear error "Conversation is too long. Try starting a new chat."
- Prevents token exhaustion and runaway Bedrock costs

### D-CH-15: Circuit Breaker
- `circuit_breaker.py` — three states: closed (normal), open (blocking), half-open (testing)
- Opens after 3 consecutive tool/agent failures
- When open: requests fail fast with "Service temporarily unavailable" (no Bedrock cost)
- Auto-recovers after 60 seconds (half-open: allows one test request)
- Prevents cascading failures when ServiceNow or Bedrock is degraded

### D-CH-16: Rate Limiting
- `rate_limiter.py` — per-user request tracking
- Limits: 10 requests/minute, 60 requests/hour per user
- Uses caller identity from JWT (email)
- When exceeded: returns "Too many requests. Please wait."
- Prevents denial-of-wallet attacks (unlimited Bedrock invocations)
- In production: would use Redis/DynamoDB for distributed state

### D-CH-17: Token Refresh
- `POST /auth/refresh` endpoint accepts expired tokens
- If token expired within last hour and signature valid → re-issues new token
- If expired > 1 hour ago or signature invalid → forces re-login
- Simulates Cognito's refresh_token flow
- Frontend can call this transparently to maintain session

---

## Project Structure (Additions)

```
cmdb-insight/
├── ... (existing mcp_server/ structure)
├── chat-agent/
│   └── orchestrator/
│       ├── __init__.py
│       ├── agent.py            # LangGraph ReAct agent (dynamic model selection)
│       ├── tools.py            # 7 LangGraph @tool wrappers
│       ├── handler.py          # Request handler (validation, kill switch, transparency)
│       ├── auth.py             # Simulated Cognito auth (JWT generation + validation + refresh)
│       ├── guardrails.py       # AI guardrails (prompt injection, PII masking, denied topics)
│       ├── circuit_breaker.py  # Circuit breaker (3 failures → open → auto-recover)
│       ├── rate_limiter.py     # Per-user rate limiting (10/min, 60/hr)
│       ├── config.py           # Kill switch, model ID, limits, token budget, timeout
│       ├── local_server.py     # FastAPI server (POST /chat, /auth/login, /auth/refresh, /models)
│       ├── requirements.txt    # Python dependencies
│       └── static/
│           └── index.html      # Self-contained chat UI (HTML/CSS/JS, no build step)
├── web-ui/                     # React + TypeScript app (production version, needs Node.js)
│   ├── src/
│   │   ├── App.tsx
│   │   ├── components/         # ChatWindow, MessageBubble, LoginPage, AIDisclosure, etc.
│   │   ├── hooks/              # useAuth, useChat
│   │   ├── services/           # API client
│   │   └── config.ts
│   ├── package.json
│   ├── tsconfig.json
│   └── tailwind.config.js
│   └── tailwind.config.js
└── terraform/
    ├── modules/
    │   ├── cognito/
    │   ├── api_gateway/
    │   ├── orchestrator_lambda/
    │   └── s3_cloudfront/
    ├── main.tf
    ├── variables.tf
    └── outputs.tf
```

---

## API Contract

### POST /chat

**Request:**
```json
{
  "message": "What licenses do we have for Oracle?",
  "conversation_history": [
    {"role": "user", "content": "Show me vendor exposure"},
    {"role": "assistant", "content": "Here are the top vendors..."}
  ]
}
```

**Response (success):**
```json
{
  "response": "Oracle has 2 licenses: Oracle Database Enterprise Edition (85/100 seats, Compliant) and Oracle E-Business Suite (50/200 seats, Compliant). Total license cost is £690,000.\n\n---\nSources consulted: get_license_summary",
  "tools_used": ["get_license_summary"],
  "conversation_id": "session-uuid"
}
```

**Response (kill switch active):**
```json
{
  "error": "service_unavailable",
  "message": "The CMDB Insight agent is temporarily unavailable. Please try again later."
}
```

**Response (loop protection triggered):**
```json
{
  "response": "I was able to gather partial information before reaching my investigation limit...",
  "tools_used": ["search_contracts", "get_license_summary", "..."],
  "metadata": {"iterations": 10, "limit_reached": true}
}
```

---

## Bedrock Tool Definition Format

Converted from JSON Schema at startup:
```json
{
  "toolSpec": {
    "name": "search_applications_tool",
    "description": "Search CMDB for business applications by name, category, vendor, or status",
    "inputSchema": {
      "json": { ... contents of search_applications.json ... }
    }
  }
}
```

---

## Dependencies (Chat Agent additions)

### Orchestrator Lambda (Python)
```
boto3 (bundled with Lambda)
langgraph >= 0.2
langchain-aws >= 0.2 (Bedrock ChatModel integration)
langchain-core >= 0.3
mcp_server (existing package — imported directly)
```

### Web UI (React/TypeScript)
```
react, react-dom
amazon-cognito-identity-js (or @aws-amplify/auth)
tailwindcss
```

---

## Future Migration Path (Prototype → Production)

| Prototype | Production |
|-----------|-----------|
| Cognito native users | Entra ID federated via Cognito OIDC |
| Env var kill switch | SSM Parameter Store |
| Full response return | Streaming via LangGraph streaming + WebSocket |
| No Bedrock Guardrails | Bedrock Guardrails (input/output filters) |
| No rate limiting | Per-user rate limiting |
| Audit logging (file-based JSONL) | CloudTrail + CloudWatch |
| Tools called directly in-process | Tools called via AgentCore Gateway (IAM auth) |
| Mock data | Live ServiceNow |
| Claude Sonnet | Claude Sonnet (same — proven for agentic workloads) |
