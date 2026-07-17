"""Configuration for the Chat Agent orchestrator.

All configuration is read from environment variables with sensible defaults.
"""

import os


# Kill switch — set to "false" to disable the agent immediately
AGENT_ENABLED: bool = os.environ.get("AGENT_ENABLED", "true").lower() == "true"

# Bedrock model ID — Claude Sonnet 4 via cross-region inference profile
BEDROCK_MODEL_ID: str = os.environ.get(
    "BEDROCK_MODEL_ID",
    "us.anthropic.claude-sonnet-4-20250514-v1:0"
)

# AWS region for Bedrock
AWS_REGION: str = os.environ.get("AWS_REGION", "us-east-1")

# Maximum tool invocations per user message (loop protection)
MAX_ITERATIONS: int = int(os.environ.get("MAX_ITERATIONS", "10"))

# Session timeout in minutes (frontend enforces this)
SESSION_TIMEOUT_MINUTES: int = int(os.environ.get("SESSION_TIMEOUT_MINUTES", "30"))

# Maximum conversation history messages to send to the model
MAX_HISTORY_MESSAGES: int = int(os.environ.get("MAX_HISTORY_MESSAGES", "20"))

# Token budget per invocation (approximate — based on character count / 4)
MAX_INPUT_TOKENS: int = int(os.environ.get("MAX_INPUT_TOKENS", "4000"))
MAX_OUTPUT_TOKENS: int = int(os.environ.get("MAX_OUTPUT_TOKENS", "4096"))

# Timeout per tool call (seconds)
TOOL_TIMEOUT_SECONDS: int = int(os.environ.get("TOOL_TIMEOUT_SECONDS", "30"))

# Available models for selection (model_id → display name)
AVAILABLE_MODELS: dict[str, str] = {
    "us.anthropic.claude-sonnet-4-20250514-v1:0": "Claude Sonnet 4",
    "us.amazon.nova-pro-v1:0": "Amazon Nova Pro",
    "us.amazon.nova-lite-v1:0": "Amazon Nova Lite",
}


class AgentDisabledError(Exception):
    """Raised when the kill switch is active."""
    pass


def check_kill_switch() -> None:
    """Check if the agent is enabled. Raises AgentDisabledError if disabled.

    Reads the AGENT_ENABLED env var fresh each time (supports runtime changes
    when using SSM Parameter Store in production).
    """
    enabled = os.environ.get("AGENT_ENABLED", "true").lower() == "true"
    if not enabled:
        raise AgentDisabledError(
            "The CMDB Insight agent is temporarily unavailable. Please try again later."
        )
