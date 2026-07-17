# Tech Stack & Constraints — CMDB Insight

## Runtime & Languages

| Layer | Technology | Version |
|-------|-----------|---------|
| Lambda Functions | Python | 3.12+ |
| Infrastructure as Code | Terraform | 1.5+ |
| Web UI | React | 18+ (with TypeScript) |
| LLM / NL Parsing | Amazon Bedrock | Claude Sonnet (anthropic.claude-3-5-sonnet-20241022-v2:0) |
| Agent Framework | LangGraph (React pattern) | Latest stable |
| Auth | Amazon Cognito | User Pools with JWT + group claims |

## AWS Services Used

| Service | Purpose |
|---------|---------|
| AWS Lambda | Tool functions — each tool is one Lambda |
| API Gateway (REST) | HTTP endpoint for the Chat Web UI |
| Amazon Bedrock | LLM for natural-language intent parsing and response generation |
| Amazon Cognito | User authentication, JWT issuance, group-based access control |
| AWS Secrets Manager | Stores ServiceNow service account credentials (for future live integration) |
| S3 + CloudFront | Hosts the React chat UI (static site) |
| CloudWatch | Logging and monitoring for all Lambdas |

## Authentication & Authorization

- **User auth**: Cognito User Pool issues JWT tokens
- **Group claims**: JWT contains `cognito:groups` claim used for access control
- **Access control model**: Group membership determines which CMDB tables/tools a user can invoke
- **ServiceNow credentials**: Stored in AWS Secrets Manager, accessed by Lambdas at runtime (OAuth client credentials flow for future live connection)
- **Prototype phase**: Mock data — no actual ServiceNow connection, but auth flow is real

## Security Guardrails

- **Table deny-list**: A configurable JSON list of CMDB tables that CANNOT be queried regardless of user permissions. Stored as a Lambda environment variable or SSM parameter.
- **Read-only enforcement**: Lambdas only perform GET requests against ServiceNow API patterns. No POST/PUT/PATCH/DELETE.
- **Input validation**: All tool inputs validated against JSON Schema before execution.
- **No raw query pass-through**: Users cannot pass arbitrary ServiceNow queries. All queries are constructed by the tool logic from validated parameters.

## ServiceNow Integration (Future — Mocked for Prototype)

- **API**: ServiceNow Table API (`/api/now/table/{table_name}`)
- **Auth method**: OAuth 2.0 client credentials
- **Rate limiting**: Respect ServiceNow API rate limits (future concern)
- **Tables in scope**: `cmdb_ci_appl`, `alm_license`, `ast_contract`, `core_company`

## Mock Data Strategy (Prototype)

- Mock data lives in `lambdas/mock_data/` as JSON files
- Each file mirrors the structure of ServiceNow Table API responses
- Mock data includes realistic field names and relationships between records
- Switching from mock to live is a configuration change (environment variable `DATA_SOURCE=mock|live`)

## Tool Input Schemas

- Every tool defines a JSON Schema for its input parameters
- Schemas live alongside the tool code in `lambdas/tools/{tool_name}/schema.json`
- Bedrock uses these schemas to understand what parameters each tool accepts
- Schemas are validated at runtime before query execution

## Project Structure Conventions

```
cmdb-insight/
├── .kiro/
│   └── steering/           # Steering files (this file, product.md, architecture.md)
├── terraform/              # All Terraform IaC
│   ├── main.tf
│   ├── variables.tf
│   ├── outputs.tf
│   └── modules/
├── lambdas/                # Python Lambda functions
│   ├── shared/             # Shared utilities (auth, validation, ServiceNow client)
│   ├── tools/              # One folder per tool
│   │   ├── search_applications/
│   │   ├── get_application_details/
│   │   ├── search_contracts/
│   │   ├── get_license_summary/
│   │   └── get_vendor_exposure/
│   └── mock_data/          # Mock JSON data files
├── mcp-server/             # MCP server wrapper (exposes tools via MCP protocol)
├── mock_servicenow_api/    # FastAPI mock of ServiceNow REST Table API (port 8001)
├── chat-agent/             # LangGraph ReAct agent + FastAPI + chat UI
├── web-ui/                 # React chat UI
│   ├── src/
│   ├── public/
│   └── package.json
└── README.md
```

## Coding Standards

### Python (Lambdas)
- Type hints on all function signatures
- Docstrings on all public functions
- Use `boto3` for AWS service calls
- Use `pydantic` for input validation against JSON schemas
- Handler pattern: validate → authorize → execute → respond
- No third-party HTTP libraries beyond `httpx` for ServiceNow API calls (cloud-agnostic, async-capable)
- Structured JSON logging via `aws_lambda_powertools` (or plain `json.dumps`)

### TypeScript/React (Web UI)
- Functional components with hooks
- No class components
- Use `fetch` or `axios` for API calls
- Tailwind CSS for styling (or plain CSS modules — keep it simple for prototype)
- Environment variables for API endpoint configuration

### Terraform
- Use modules for logical grouping (lambdas, api_gateway, cognito, s3_cloudfront)
- Variables for all environment-specific values
- Outputs for resource ARNs and endpoints needed by other layers
- State stored in S3 backend with DynamoDB locking (or local for prototype)

## Chat Agent — Additional Tech Patterns

### Agentic Orchestration (LangGraph React)
- **Framework**: LangGraph with the React (ReAct) agent pattern
- **Model**: Claude Sonnet via Amazon Bedrock (`anthropic.claude-3-5-sonnet-20241022-v2:0`)
- **Why LangGraph**: Built-in tool call loops, state management, streaming, checkpointing, and cycle detection — eliminates manual orchestration code
- **Pattern**: ReAct (Reason + Act) — model reasons about what tool to call, executes it, observes result, repeats until answer is complete
- **Multi-turn**: LangGraph state holds conversation history within session
- **Multi-step reasoning**: Agent autonomously chains tool calls until it has enough data to answer
- **Streaming**: LangGraph natively supports streaming tokens to the UI
- **Grounding**: All factual claims must come from tool results — no hallucination
- **Tools**: Existing 7 tool handlers wrapped as LangGraph tools

### Chat Agent Guardrails (Bedrock Guardrails)
- Input filters: prompt injection detection, token limit enforcement
- Output filters: PII detection, toxicity filtering, denied topics
- Maximum iteration limit per invocation (prevent runaway loops)
- Maximum token budget per invocation
- Circuit breaker: stop after N consecutive tool failures

### Kill Switch
- SSM Parameter Store boolean flag checked before each agent invocation
- Activatable from AWS Console in < 30 seconds
- When active: returns "Service temporarily unavailable" to all users

### Session Management
- Sessions expire after 30 minutes of inactivity
- No persistent conversation history beyond the session
- Token refresh handled transparently

### Auth — Chat UI (Entra ID Federation)
- Azure Entra ID → Cognito OIDC federation
- Access restricted to Entra ID security group (`SG-OCIO-Technologies-Chat`)
- SSO experience — corporate credentials, MFA inherited from Entra ID conditional access

### Chat UI Hosting
- React SPA on S3 + CloudFront (static site)
- API Gateway (REST or WebSocket) for `/chat` endpoint
- CORS restricted to CloudFront domain
- AI disclosure banner on every page

### Cost Controls
- Rate limiting per user per session
- Cost anomaly alerts via CloudWatch
- Monthly budget target: < £100/month (including Bedrock invocations)

## Constraints & Non-Negotiables

1. **Read-only** — No tool may modify ServiceNow data. Ever.
2. **Table deny-list respected** — If a table is on the deny-list, queries against it return a clear error, not empty results.
3. **Auth required** — No anonymous access to any tool or API endpoint.
4. **No arbitrary query execution** — All queries are parameterized and constructed by tool logic.
5. **Mock-to-live switchable** — Architecture must support swapping mock data for live ServiceNow calls without code changes to the tool logic layer.
6. **Kill switch** — Agent must be disableable in < 30 seconds without deployment.
7. **AI disclosure** — Chat UI must clearly state users are interacting with AI.
8. **Model switchable** — Foundation model changeable via config, not code.
9. **No persistent history** — Conversations not stored beyond session lifetime.
10. **eu-west-2 only** — All components deployed in London region. No data leaves UK.
