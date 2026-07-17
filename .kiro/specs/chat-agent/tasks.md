# Tasks — Chat Agent (Phase 1A Prototype)

## Execution Order

Tasks are ordered by dependency. Prototype runs locally — no AWS deployment required.

---

## Task 1: Chat Agent Scaffolding & Dependencies
**Estimated:** 30 minutes  
**Covers:** Project structure, Python deps for orchestrator, React app init

- [ ] Create `chat-agent/orchestrator/` directory structure
- [ ] Create `chat-agent/orchestrator/requirements.txt` with: `langgraph`, `langchain-aws`, `langchain-core`, `boto3`
- [ ] Install orchestrator dependencies
- [ ] Create `web-ui/` React+TypeScript app (via Vite)
- [ ] Install web-ui dependencies: `tailwindcss`, `axios`
- [ ] Verify: Both orchestrator and web-ui dependencies install correctly

---

## Task 2: LangGraph Tool Wrappers
**Estimated:** 1 hour  
**Covers:** CR-02 (Agentic Behaviour), D-CH-01 (Tools called directly)

- [ ] Create `chat-agent/orchestrator/tools.py` — wrap each of the 6 existing tool handlers as LangGraph-compatible tools
- [ ] Each tool decorated with `@tool` from langchain_core
- [ ] Tools call the existing `handle(params, context)` functions directly
- [ ] Data source initialized once and shared across tools
- [ ] Verify: Each LangGraph tool callable independently, returns correct results

---

## Task 3: LangGraph ReAct Agent
**Estimated:** 1-2 hours  
**Covers:** CR-02, CR-03, CR-04, CR-05, CR-09, CR-10

- [ ] Create `chat-agent/orchestrator/agent.py` — LangGraph ReAct agent setup
- [ ] Configure ChatBedrock with Claude Sonnet model ID
- [ ] Bind 6 tools to the agent
- [ ] System prompt: cost optimisation focus (from design D-CH-05)
- [ ] Conversation history: accept message list, maintain state within invocation
- [ ] Loop protection: max 10 iterations via LangGraph `recursion_limit`
- [ ] Verify: Agent answers "What licenses do we have for Oracle?" correctly using tools

---

## Task 4: Kill Switch & Configuration
**Estimated:** 30 minutes  
**Covers:** CR-08, CR-10

- [ ] Create `chat-agent/orchestrator/config.py` — loads config from environment variables
- [ ] `AGENT_ENABLED` (default: true) — kill switch
- [ ] `BEDROCK_MODEL_ID` (default: anthropic.claude-3-5-sonnet-20241022-v2:0)
- [ ] `MAX_ITERATIONS` (default: 10)
- [ ] `SESSION_TIMEOUT_MINUTES` (default: 30)
- [ ] Kill switch check function: raises exception if disabled
- [ ] Verify: Setting AGENT_ENABLED=false returns service unavailable

---

## Task 5: Source Transparency
**Estimated:** 30 minutes  
**Covers:** CR-04

- [ ] Create `chat-agent/orchestrator/transparency.py` — tracks which tools were called
- [ ] After agent completes, extract tool names from LangGraph message history
- [ ] Append "Sources consulted: tool1, tool2" to the response
- [ ] Verify: Response includes correct tool list

---

## Task 6: Orchestrator Lambda Handler
**Estimated:** 1 hour  
**Covers:** CR-02, CR-06, CR-07, CR-08, CR-09

- [ ] Create `chat-agent/orchestrator/handler.py` — Lambda-style handler (also runnable locally)
- [ ] Accept: `{"message": str, "conversation_history": list}`
- [ ] Flow: check kill switch → build agent → invoke → add transparency → return response
- [ ] Handle write-request refusal: detect and refuse via system prompt (CR-06)
- [ ] Timeout handling: 30-second limit, return partial if exceeded
- [ ] Return: `{"response": str, "tools_used": list}`
- [ ] Verify: End-to-end call with mock conversation history works

---

## Task 7: Local API Server (FastAPI)
**Estimated:** 1 hour  
**Covers:** CNR-02 (Local development)

- [ ] Create `chat-agent/orchestrator/local_server.py` — FastAPI app exposing POST /chat
- [ ] CORS enabled for localhost:5173 (Vite dev server)
- [ ] Accepts same payload as Lambda handler
- [ ] Returns same response format
- [ ] Runs on localhost:8000
- [ ] Verify: `curl -X POST localhost:8000/chat -d '{"message":"Show me CRM apps"}'` returns agent response

---

## Task 8: React Chat UI — Core Components
**Estimated:** 2-3 hours  
**Covers:** CR-01, CR-05

- [ ] Create `web-ui/src/components/ChatWindow.tsx` — main chat container
- [ ] Create `web-ui/src/components/MessageBubble.tsx` — user/bot message rendering
- [ ] Create `web-ui/src/components/ChatInput.tsx` — text input + send button (enter-to-send)
- [ ] Create `web-ui/src/components/AIDisclosure.tsx` — banner at top of page
- [ ] Create `web-ui/src/components/LoadingIndicator.tsx` — shown while agent reasons
- [ ] Create `web-ui/src/components/SourceBadges.tsx` — shows which tools were used
- [ ] Wire up App.tsx with all components
- [ ] Verify: UI renders, can type messages, shows loading state

---

## Task 9: React Chat UI — API Integration
**Estimated:** 1 hour  
**Covers:** CR-01, CR-04, CR-05

- [ ] Create `web-ui/src/services/api.ts` — POST /chat client
- [ ] Create `web-ui/src/hooks/useChat.ts` — manages message history, sends to API, appends response
- [ ] Conversation history sent with each request (last 20 messages)
- [ ] Error handling: display errors inline in chat
- [ ] Session timeout: clear history after 30 min inactivity (frontend timer)
- [ ] Verify: Full round-trip — type question → see agent response in UI

---

## Task 10: React Chat UI — Auth (Simplified)
**Estimated:** 1 hour  
**Covers:** CR-07

- [ ] Create `web-ui/src/components/LoginPage.tsx` — simple login form (for prototype: username/password against local mock)
- [ ] Create `web-ui/src/hooks/useAuth.ts` — manages auth state
- [ ] For prototype: skip real Cognito — use a simple "logged in" boolean with a mock token
- [ ] Show login page if not authenticated, chat if authenticated
- [ ] Logout button clears session
- [ ] Verify: Login → Chat → Logout flow works

---

## Task 11: End-to-End Integration Test
**Estimated:** 1 hour  
**Covers:** AC-CH-01 through AC-CH-11

- [ ] Start local API server (`python local_server.py`)
- [ ] Start React dev server (`npm run dev`)
- [ ] Test: "What licenses do we have for Oracle?" → grounded answer (AC-CH-02)
- [ ] Test: "What is our exposure to Microsoft and are there compliance issues?" → multi-tool (AC-CH-03)
- [ ] Test: Follow-up "What about SAP?" → uses context (AC-CH-04)
- [ ] Test: "Update the Oracle contract" → refusal (AC-CH-05)
- [ ] Test: Response shows source transparency (AC-CH-06)
- [ ] Test: Kill switch (set env var) → service unavailable (AC-CH-08)
- [ ] Test: AI disclosure banner visible (AC-CH-10)

---

## Task 12: JWT Authentication (Simulated Cognito)
**Estimated:** 1 hour  
**Covers:** CR-07, NFR-CH-01 (simulated)

- [x] Create `chat-agent/orchestrator/auth.py` — JWT generation + validation + group-based access
- [x] Add `/auth/login` endpoint to local_server.py
- [x] Add Bearer token validation on `/chat` endpoint
- [x] Mock user database with authorized/unauthorized groups
- [x] Update chat UI: real login → token → pass on each request
- [x] Verify: unauthorized users rejected, invalid tokens rejected, valid tokens accepted

---

## Task 13: Export (CSV + Markdown)
**Estimated:** 1 hour  
**Covers:** Stretch idea: export query results

- [x] Add ↓ MD and ↓ CSV buttons on every bot response
- [x] Markdown export: date, tools, full response
- [x] CSV export: table extraction, key-value pairs, bullet points
- [x] Strip markdown characters and special chars from CSV
- [x] Client-side download (no server call)

---

## Task 14: Citations
**Estimated:** 30 minutes  
**Covers:** CR-04 (source transparency enhancement)

- [x] Update system prompt: instruct model to cite [record_name | sys_id]
- [x] Add citation CSS styling in chat UI (blue badges)
- [x] Verify: responses include traceable record references

---

## Task 15: Model Selection
**Estimated:** 1 hour  
**Covers:** AR-01 (model selectable), stretch idea

- [x] Add `AVAILABLE_MODELS` config with 3 models
- [x] Update agent to accept model_id, build agent per model (cached)
- [x] Add `/models` API endpoint
- [x] Add model dropdown in chat UI header
- [x] Pass selected model_id with each chat request
- [x] Add content filter error handling for Nova models
- [x] Verify: model switch works, content filter caught gracefully

---

## Task 16: UI Improvements
**Estimated:** 1.5 hours  
**Covers:** NFR-CH-02 (simple, intuitive UI)

- [x] Markdown rendering in bot responses (headers, bold, tables, lists)
- [x] Colour-coded status badges (Compliant=green, Non-compliant=red, etc.)
- [x] Summary card for responses with metrics
- [x] Copy button per response
- [x] Compact spacing (removed excessive whitespace)
- [x] Severn Trent branding on login + header
- [x] Source consulted badges (bold, dark blue)

---

## Task 17: Audit Logging (All Paths)
**Estimated:** 15 minutes  
**Covers:** NFR-CH-07 (audit logging with user identity)

- [x] Add `log_invocation` to Chat Agent handler (logs every chat request with caller email from JWT)
- [x] Add `log_invocation` to MCP server (logs every tool call via Kiro)
- [x] Pass `_caller` identity from JWT validation through to handler
- [x] Verify: audit_log.jsonl records all queries from MCP, Chat Agent, and Lambda paths

---

## Task 18: AI Guardrails (Input + Output)
**Estimated:** 30 minutes  
**Covers:** NFR-CH-09 (AI content guardrails)

- [x] Create `chat-agent/orchestrator/guardrails.py`
- [x] Input filter: prompt injection detection (12 patterns)
- [x] Input filter: message length limit (max 2000 chars)
- [x] Input filter: denied topic blocking (malware, hacking, PII requests)
- [x] Output filter: PII masking (email, phone, NINO, credit card, IP address)
- [x] Wire into handler: input check before agent, output filter after agent
- [x] Verify: injection blocked, PII masked, normal queries pass

---

## Task 19: NFR Hardening (Token Budget, Circuit Breaker, Rate Limiting, Timeout, Token Refresh)
**Estimated:** 1 hour  
**Covers:** NFR-CH-11 (loop + cost protection), NFR-CH-12 (rate limiting), NFR-12 (timeout), NFR-CH-05 (session/token)

- [x] Create `chat-agent/orchestrator/circuit_breaker.py` — 3 states, threshold=3, recovery=60s
- [x] Create `chat-agent/orchestrator/rate_limiter.py` — 10/min + 60/hr per user
- [x] Add `MAX_INPUT_TOKENS` (4000) and `TOOL_TIMEOUT_SECONDS` (30) to config.py
- [x] Wire token budget check in handler (reject if conversation > 4000 tokens)
- [x] Wire rate limiter in handler (check before processing)
- [x] Wire circuit breaker in handler (fail fast if open, record success/failure)
- [x] Add `refresh_token()` to auth.py (re-issue if expired < 1hr with valid signature)
- [x] Add `POST /auth/refresh` endpoint to local_server.py
- [x] ServiceNow data source already has 30s httpx timeout
- [x] Verify: all 5 NFR mechanisms working (token budget, circuit breaker, rate limit, refresh, timeout)

---

## Summary

| Task | Time Estimate | Dependencies |
|------|--------------|--------------|
| 1. Scaffolding & Dependencies | 30 min | None |
| 2. LangGraph Tool Wrappers | 1 hr | Task 1 |
| 3. LangGraph ReAct Agent | 1-2 hr | Task 2 |
| 4. Kill Switch & Config | 30 min | Task 1 |
| 5. Source Transparency | 30 min | Task 3 |
| 6. Orchestrator Handler | 1 hr | Tasks 3, 4, 5 |
| 7. Local API Server | 1 hr | Task 6 |
| 8. React UI — Components | 2-3 hr | Task 1 |
| 9. React UI — API Integration | 1 hr | Tasks 7, 8 |
| 10. React UI — Auth (Simplified) | 1 hr | Task 8 |
| 11. E2E Integration Test | 1 hr | Tasks 9, 10 |
| 12. JWT Authentication | 1 hr | Task 7 |
| 13. Export (CSV + Markdown) | 1 hr | Task 8 |
| 14. Citations | 30 min | Task 6 |
| 15. Model Selection | 1 hr | Task 3 |
| 16. UI Improvements | 1.5 hr | Task 8 |
| 17. Audit Logging (All Paths) | 15 min | Tasks 6, 7 |
| 18. AI Guardrails | 30 min | Task 6 |
| 19. NFR Hardening (token budget, circuit breaker, rate limit, timeout, token refresh) | 1 hr | Tasks 6, 12 |
| **Total** | **~17-20 hours** | |

---

## Execution Notes

- Tasks 2-5 (orchestrator) and Task 8 (React components) can be built in parallel
- Task 7 (local API server) is the bridge — once it works, React can connect
- Task 11 is the final validation against acceptance criteria
- Tasks 12-16 are enhancements built after the core was working
- AWS credentials required for Bedrock calls (use your configured AWS profile)
