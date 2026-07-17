"""Local FastAPI server for the Chat Agent.

Exposes POST /chat endpoint that the React UI can call during development.
Run with: python -m uvicorn orchestrator.local_server:app --reload --port 8000
Or directly: python chat-agent/orchestrator/local_server.py
"""

import sys
import logging
from pathlib import Path

# Ensure paths are set up
_project_root = str(Path(__file__).parent.parent.parent.resolve())
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

_chat_agent_dir = str(Path(__file__).parent.parent.resolve())
if _chat_agent_dir not in sys.path:
    sys.path.insert(0, _chat_agent_dir)

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from orchestrator.handler import handle_chat
from orchestrator.auth import authenticate, validate_token, refresh_token
from orchestrator.config import AVAILABLE_MODELS, BEDROCK_MODEL_ID

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# FastAPI app
app = FastAPI(
    title="CMDB Insight Chat Agent",
    description="Local development server for the CMDB Insight chat agent",
    version="0.1.0",
)

# CORS — allow React dev server (Vite default port)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request/Response models
class ChatMessage(BaseModel):
    role: str = Field(description="Message role: 'user' or 'assistant'")
    content: str = Field(description="Message content")


class ChatRequest(BaseModel):
    message: str = Field(description="The user's question", min_length=1)
    conversation_history: list[ChatMessage] = Field(
        default=[],
        description="Prior conversation messages for context",
    )
    model_id: str | None = Field(
        default=None,
        description="Override model ID (e.g., us.anthropic.claude-sonnet-4-20250514-v1:0)",
    )


class ChatResponse(BaseModel):
    response: str | None = Field(default=None, description="The agent's answer")
    tools_used: list[str] = Field(default=[], description="Tools consulted")
    error: str | None = Field(default=None, description="Error code if failed")
    message: str | None = Field(default=None, description="Error message if failed")


class LoginRequest(BaseModel):
    username: str = Field(description="Username to authenticate")
    password: str = Field(default="", description="Password (any value accepted for prototype)")


@app.post("/auth/login")
async def login(request: LoginRequest):
    """Authenticate and receive a JWT token.

    Simulates Cognito InitiateAuth / hosted UI token exchange.
    Returns JWT with cognito:groups claim for access control.
    """
    result = authenticate(request.username, request.password)
    if "error" in result:
        raise HTTPException(
            status_code=401 if result["error"] == "auth_failed" else 403,
            detail=result["message"],
        )
    return result


@app.post("/auth/refresh")
async def refresh(authorization: str | None = Header(default=None)):
    """Refresh an expired token.

    Simulates Cognito token refresh endpoint.
    Accepts an expired (but valid signature) token and issues a new one.
    """
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization header.")

    result = refresh_token(authorization)
    if not result:
        raise HTTPException(status_code=401, detail="Token cannot be refreshed. Please log in again.")

    return result


@app.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    authorization: str | None = Header(default=None),
) -> ChatResponse:
    """Handle a chat message and return the agent's response.

    Requires a valid Bearer token from /auth/login.
    """
    # Validate token
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization header. Please log in first.")

    claims = validate_token(authorization)
    if not claims:
        raise HTTPException(status_code=401, detail="Invalid or expired token. Please log in again.")

    caller = claims.get("email", claims.get("sub", "unknown"))
    logger.info(f"Chat request from {caller}: {request.message[:100]}...")

    # Convert to dict for handler
    history = [{"role": m.role, "content": m.content} for m in request.conversation_history]

    result = handle_chat({
        "message": request.message,
        "conversation_history": history,
        "model_id": request.model_id,
        "_caller": caller,
    })

    logger.info(f"Chat response: tools_used={result.get('tools_used', [])}")

    return ChatResponse(**result)


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy", "agent": "cmdb-insight"}


@app.get("/models")
async def list_models():
    """List available models for selection."""
    return {
        "models": [
            {"id": model_id, "name": name, "default": model_id == BEDROCK_MODEL_ID}
            for model_id, name in AVAILABLE_MODELS.items()
        ],
        "current_default": BEDROCK_MODEL_ID,
    }


@app.get("/")
async def serve_ui():
    """Serve the chat UI."""
    static_dir = Path(__file__).parent / "static"
    return FileResponse(static_dir / "index.html")


@app.get("/static/{filename}")
async def serve_static(filename: str):
    """Serve static files (logo, etc.)."""
    static_dir = Path(__file__).parent / "static"
    file_path = static_dir / filename
    if file_path.exists() and file_path.is_file():
        return FileResponse(file_path)
    return {"error": "not_found"}


if __name__ == "__main__":
    import uvicorn
    logger.info("Starting CMDB Insight Chat Agent on http://localhost:8000")
    uvicorn.run(app, host="0.0.0.0", port=8000)
