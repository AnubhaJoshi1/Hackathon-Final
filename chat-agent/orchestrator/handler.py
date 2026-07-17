"""Orchestrator Handler — entry point for chat requests.

Handles the full flow: kill switch check → invoke agent → format response.
Can be called from the FastAPI local server or as a Lambda handler.
"""

import sys
import logging
import traceback
from pathlib import Path
from typing import Any

# Ensure project root is on path
_project_root = str(Path(__file__).parent.parent.parent.resolve())
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

_chat_agent_dir = str(Path(__file__).parent.parent.resolve())
if _chat_agent_dir not in sys.path:
    sys.path.insert(0, _chat_agent_dir)

from orchestrator.agent import invoke_agent
from orchestrator.config import AgentDisabledError, MAX_INPUT_TOKENS
from orchestrator.guardrails import check_input, filter_output
from orchestrator.circuit_breaker import agent_circuit_breaker
from orchestrator.rate_limiter import check_rate_limit
from mcp_server.shared.audit import log_invocation

logger = logging.getLogger(__name__)


def handle_chat(request: dict[str, Any]) -> dict[str, Any]:
    """Handle a chat request end-to-end.

    Args:
        request: Dict with:
            - message (str, required): The user's question.
            - conversation_history (list, optional): Prior messages.

    Returns:
        Dict with:
            - response (str): The agent's answer.
            - tools_used (list[str]): Tools consulted.
        Or on error:
            - error (str): Error code.
            - message (str): Error description.
    """
    # Validate input
    message = request.get("message", "").strip()
    if not message:
        return {
            "error": "validation_error",
            "message": "Message cannot be empty.",
        }

    # AI Guardrails — input check (prompt injection, denied topics, length)
    input_error = check_input(message)
    if input_error:
        return input_error

    conversation_history = request.get("conversation_history", [])
    model_id = request.get("model_id")  # Optional model override
    caller = request.get("_caller", "anonymous")  # Set by local_server from JWT

    # Rate limiting — check per-user request limits
    rate_error = check_rate_limit(caller)
    if rate_error:
        return rate_error

    # Circuit breaker — fail fast if system is degraded
    circuit_error = agent_circuit_breaker.can_proceed()
    if circuit_error:
        return circuit_error

    # Token budget — estimate input tokens (chars / 4 as approximation)
    total_input_chars = len(message) + sum(len(m.get("content", "")) for m in conversation_history)
    estimated_tokens = total_input_chars // 4
    if estimated_tokens > MAX_INPUT_TOKENS:
        return {
            "error": "token_budget_exceeded",
            "message": f"Conversation is too long (~{estimated_tokens} tokens). Maximum is {MAX_INPUT_TOKENS}. Try starting a new chat.",
        }

    # Invoke agent
    try:
        result = invoke_agent(
            message=message,
            conversation_history=conversation_history,
            model_id=model_id,
        )

        response_text = result["response"]
        tools_used = result["tools_used"]
        model_used = result.get("model_used", "")

        # AI Guardrails — output filter (PII masking)
        response_text = filter_output(response_text)

        # Circuit breaker — record success
        agent_circuit_breaker.record_success()

        # Audit log — log the chat request and which tools were called
        log_invocation(
            tool_name="chat_agent",
            params={"message": message[:200], "model": model_used, "tools_called": tools_used},
            caller_identity=caller,
            result_status="success",
        )

        # Append source transparency if tools were used and not already in response
        if tools_used and "Sources consulted:" not in response_text:
            response_text += f"\n\n---\nSources consulted: {', '.join(tools_used)}"

        return {
            "response": response_text,
            "tools_used": tools_used,
            "model_used": model_used,
        }

    except AgentDisabledError as e:
        log_invocation(
            tool_name="chat_agent",
            params={"message": message[:200]},
            caller_identity=caller,
            result_status="error",
            error_code="service_unavailable",
        )
        return {
            "error": "service_unavailable",
            "message": str(e),
        }

    except RecursionError:
        return {
            "error": "iteration_limit",
            "message": "The agent reached its maximum investigation depth. Please try a more specific question.",
            "tools_used": [],
        }

    except Exception as e:
        error_msg = str(e)
        logger.error(f"Agent error: {e}\n{traceback.format_exc()}")

        # Circuit breaker — record failure
        agent_circuit_breaker.record_failure()

        # Handle Bedrock content filter blocks
        if "content filter" in error_msg.lower() or "blocked" in error_msg.lower() or "guardrail" in error_msg.lower():
            return {
                "error": "content_filtered",
                "message": (
                    "The selected model's content filters blocked this response. "
                    "This typically happens with Amazon Nova models on compliance/risk queries. "
                    "Try switching to Claude Sonnet 4 which handles business language better."
                ),
                "tools_used": [],
            }

        return {
            "error": "internal_error",
            "message": f"An error occurred while processing your request: {type(e).__name__}: {str(e)}",
        }


def lambda_handler(event: dict, context: Any = None) -> dict[str, Any]:
    """AWS Lambda handler (for future deployment).

    Expects API Gateway proxy event format.

    Args:
        event: API Gateway event with body containing the chat request.
        context: Lambda context (unused).

    Returns:
        API Gateway proxy response.
    """
    import json

    try:
        body = json.loads(event.get("body", "{}"))
    except json.JSONDecodeError:
        return {
            "statusCode": 400,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": "invalid_json", "message": "Request body is not valid JSON."}),
        }

    result = handle_chat(body)

    # Determine status code
    if "error" in result:
        status_map = {
            "validation_error": 400,
            "service_unavailable": 503,
            "iteration_limit": 200,  # Partial success
            "internal_error": 500,
        }
        status_code = status_map.get(result["error"], 500)
    else:
        status_code = 200

    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(result),
    }
